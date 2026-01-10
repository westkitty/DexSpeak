import Foundation
import Combine

/// Manages the backend Python service lifecycle and API communication
class BackendService: ObservableObject {
    @Published var isConnected: Bool = false
    @Published var isStarting: Bool = false
    @Published var lastError: String?
    @Published var serverStatus: ServerStatus?
    @Published var modelStatus: ModelStatusResponse?
    
    private var process: Process?
    private var healthCheckTimer: Timer?
    private var cancellables = Set<AnyCancellable>()
    
    private let host = "127.0.0.1"
    private let fallbackPorts = [8765, 8766, 8767]
    private var portIndex = 0
    private var port = 8765
    private var isStopping = false

    private func log(_ message: String) {
        let logsDir = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support/DexSpeak/Logs")
        let logPath = logsDir.appendingPathComponent("app.log")
        let timestamp = ISO8601DateFormatter().string(from: Date())
        let line = "\(timestamp) | BackendService | \(message)\n"

        do {
            try FileManager.default.createDirectory(at: logsDir, withIntermediateDirectories: true)
            if !FileManager.default.fileExists(atPath: logPath.path) {
                FileManager.default.createFile(atPath: logPath.path, contents: nil)
            }
            let handle = try FileHandle(forWritingTo: logPath)
            handle.seekToEndOfFile()
            if let data = line.data(using: .utf8) {
                handle.write(data)
            }
            try handle.close()
        } catch {
            // Best-effort only.
        }
    }
    
    var baseURL: URL {
        URL(string: "http://\(host):\(port)")!
    }
    
    private var decoder: JSONDecoder {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        decoder.dateDecodingStrategy = .iso8601
        return decoder
    }

    private struct APIError: LocalizedError {
        let message: String

        var errorDescription: String? {
            message
        }
    }

    private func errorMessage(from data: Data) -> String? {
        guard !data.isEmpty else { return nil }

        guard let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let detail = json["detail"] else {
            return nil
        }

        if let message = detail as? String {
            return message
        }

        if let items = detail as? [[String: Any]] {
            let messages = items.compactMap { $0["msg"] as? String }
            if !messages.isEmpty {
                return messages.joined(separator: " ")
            }
        }

        return nil
    }
    
    struct ServerStatus: Codable {
        let status: String
        let version: String
        let models: ModelStatus
        let queue: QueueStatus
        
        struct ModelStatus: Codable {
            let xttsLoaded: Bool
        }
        
        struct QueueStatus: Codable {
            let pending: Int
            let processing: Int
        }
    }
    
    // MARK: - Lifecycle
    
    func start() {
        guard !isStarting && !isConnected else { return }
        
        isStarting = true
        lastError = nil
        isStopping = false
        portIndex = 0
        port = fallbackPorts[portIndex]
        log("start requested (port \(port))")
        
        // First check if backend is already running
        checkHealth { [weak self] success in
            DispatchQueue.main.async {
                if success {
                    self?.isConnected = true
                    self?.isStarting = false
                    self?.log("backend already healthy")
                    self?.startHealthCheckTimer()
                    self?.refreshModelStatus()
                } else {
                    self?.startBackendProcess()
                }
            }
        }
    }
    
    func stop() {
        isStopping = true
        healthCheckTimer?.invalidate()
        healthCheckTimer = nil
        
        if let process = process, process.isRunning {
            process.terminate()
        }
        process = nil
        isConnected = false
    }
    
    // MARK: - Process Management
    
    private func startBackendProcess() {
        let appSupportURL = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first?
            .appendingPathComponent("DexSpeak")
        guard let appSupportURL else {
            DispatchQueue.main.async {
                self.lastError = "Could not resolve Application Support path."
                self.isStarting = false
            }
            log("failed to resolve Application Support")
            return
        }

        if let devPath = resolveDevBackendPath() {
            startDevBackend(devPath: devPath, appSupportURL: appSupportURL)
            return
        }

        guard let backendExecutable = resolveBundledBackend(appSupportURL: appSupportURL) else {
            DispatchQueue.main.async {
                self.lastError = "Backend not found in app bundle. Rebuild the app or reinstall."
                self.isStarting = false
            }
            log("bundled backend missing")
            return
        }
        
        print("[BackendService] Starting backend binary at \(backendExecutable.path)...")
        log("starting backend binary at \(backendExecutable.path)")

        clearBackendStartupError()
        
        let logsDir = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support/DexSpeak/Logs")
        let logPath = logsDir.appendingPathComponent("backend-process.log").path
        
        // Launch backend binary with log redirection
        let process = Process()
        process.executableURL = backendExecutable
        process.arguments = [
            "--host", host,
            "--port", "\(port)",
            "--app-support-dir", appSupportURL.path
        ]
        
        // Environment variables
        var env = ProcessInfo.processInfo.environment
        env["PYTHONUNBUFFERED"] = "1"
        env["DEXSPEAK_HOST"] = host
        env["DEXSPEAK_PORT"] = "\(port)"
        process.environment = env

        if let logHandle = backendLogFileHandle() {
            process.standardOutput = logHandle
            process.standardError = logHandle
        }

        process.terminationHandler = { [weak self] terminatedProcess in
            guard let self = self else { return }
            DispatchQueue.main.async {
                self.isConnected = false
                self.isStarting = false

                if !self.isStopping {
                    let status = terminatedProcess.terminationStatus
                    if let startupError = self.readBackendStartupError() {
                        self.lastError = startupError
                        self.log("backend exited: \(startupError)")
                    } else {
                        self.lastError = "Backend exited (status \(status)). See backend-process.log for details."
                        self.log("backend exited with status \(status)")
                    }
                }
            }

            if !self.isStopping && self.portIndex + 1 < self.fallbackPorts.count {
                self.portIndex += 1
                self.port = self.fallbackPorts[self.portIndex]
                self.startBackendProcess()
            }
        }
        
        do {
            try process.run()
            self.process = process
            print("[BackendService] Backend started with PID: \(process.processIdentifier) on port \(port)")
            log("backend started pid \(process.processIdentifier) on port \(port)")
            
            // Try to connect with significantly increased retries for model loading/startup
            // 120 attempts * 2 seconds = 4 minutes total wait time
            retryHealthCheck(attempts: 120, delay: 2.0)
        } catch {
            print("[BackendService] Failed to launch backend: \(error)")
            DispatchQueue.main.async {
                self.lastError = "Failed to launch backend: \(error.localizedDescription)"
                self.isStarting = false
            }
            log("failed to launch backend: \(error.localizedDescription)")
        }
    }

    private func resolveDevBackendPath() -> URL? {
        guard let devPath = ProcessInfo.processInfo.environment["DEXSPEAK_DEV_BACKEND_PATH"] else {
            return nil
        }
        let url = URL(fileURLWithPath: devPath)
        return FileManager.default.fileExists(atPath: url.path) ? url : nil
    }

    private func resolveBundledBackend(appSupportURL: URL) -> URL? {
        let fm = FileManager.default
        var candidates: [URL] = []

        if let bundled = Bundle.main.url(
            forResource: "dexspeak-backend",
            withExtension: nil,
            subdirectory: "backend"
        ) {
            candidates.append(bundled)
        }

        if let resourceURL = Bundle.main.resourceURL {
            let legacyBackend = resourceURL.appendingPathComponent("Backend/backend-macos-arm64")
            let legacyBackendLower = resourceURL.appendingPathComponent("backend/backend-macos-arm64")
            let legacyNamed = resourceURL.appendingPathComponent("Backend/dexspeak-backend")

            for url in [legacyBackend, legacyBackendLower, legacyNamed] where fm.fileExists(atPath: url.path) {
                candidates.append(url)
            }
        }

        guard let bundled = candidates.first else {
            return nil
        }

        if bundled.lastPathComponent != "dexspeak-backend" || bundled.path.contains("/Backend/") {
            log("using legacy backend bundle path: \(bundled.path)")
        }

        let installDir = appSupportURL.appendingPathComponent("backend", isDirectory: true)
        let installed = installDir.appendingPathComponent("dexspeak-backend")

        do {
            try fm.createDirectory(at: installDir, withIntermediateDirectories: true)
            let shouldCopy = try needsBackendUpdate(bundled: bundled, installed: installed)
            if shouldCopy {
                if fm.fileExists(atPath: installed.path) {
                    try fm.removeItem(at: installed)
                }
                try fm.copyItem(at: bundled, to: installed)
                try fm.setAttributes([.posixPermissions: 0o755], ofItemAtPath: installed.path)
            }
        } catch {
            log("failed to install backend: \(error.localizedDescription)")
            return nil
        }

        return installed
    }

    private func needsBackendUpdate(bundled: URL, installed: URL) throws -> Bool {
        let fm = FileManager.default
        if !fm.fileExists(atPath: installed.path) {
            return true
        }

        let bundledAttrs = try fm.attributesOfItem(atPath: bundled.path)
        let installedAttrs = try fm.attributesOfItem(atPath: installed.path)

        let bundledSize = bundledAttrs[.size] as? NSNumber
        let installedSize = installedAttrs[.size] as? NSNumber
        let bundledMtime = bundledAttrs[.modificationDate] as? Date
        let installedMtime = installedAttrs[.modificationDate] as? Date

        if bundledSize != installedSize {
            return true
        }
        if let bundledMtime, let installedMtime, bundledMtime > installedMtime {
            return true
        }
        return false
    }

    private func startDevBackend(devPath: URL, appSupportURL: URL) {
        let pythonPath = devPath.appendingPathComponent("venv/bin/python")
        let scriptPath = devPath.appendingPathComponent("main.py")

        if !FileManager.default.fileExists(atPath: pythonPath.path) {
            DispatchQueue.main.async {
                self.lastError = "Backend Python not found at \(pythonPath.path)."
                self.isStarting = false
            }
            log("python missing at \(pythonPath.path)")
            return
        }

        print("[BackendService] Starting backend dev server at \(devPath.path)...")
        log("starting backend dev at \(devPath.path)")

        clearBackendStartupError()

        let process = Process()
        process.executableURL = pythonPath
        process.arguments = [
            scriptPath.path,
            "--host", host,
            "--port", "\(port)",
            "--app-support-dir", appSupportURL.path
        ]

        var env = ProcessInfo.processInfo.environment
        env["PYTHONUNBUFFERED"] = "1"
        env["DEXSPEAK_HOST"] = host
        env["DEXSPEAK_PORT"] = "\(port)"
        process.environment = env

        if let logHandle = backendLogFileHandle() {
            process.standardOutput = logHandle
            process.standardError = logHandle
        }

        process.terminationHandler = { [weak self] terminatedProcess in
            guard let self = self else { return }
            DispatchQueue.main.async {
                self.isConnected = false
                self.isStarting = false

                if !self.isStopping {
                    let status = terminatedProcess.terminationStatus
                    if let startupError = self.readBackendStartupError() {
                        self.lastError = startupError
                        self.log("backend exited: \(startupError)")
                    } else {
                        self.lastError = "Backend exited (status \(status)). See backend-process.log for details."
                        self.log("backend exited with status \(status)")
                    }
                }
            }

            if !self.isStopping && self.portIndex + 1 < self.fallbackPorts.count {
                self.portIndex += 1
                self.port = self.fallbackPorts[self.portIndex]
                self.startDevBackend(devPath: devPath, appSupportURL: appSupportURL)
            }
        }

        do {
            try process.run()
            self.process = process
            log("backend started pid \(process.processIdentifier) on port \(port)")
            retryHealthCheck(attempts: 120, delay: 2.0)
        } catch {
            DispatchQueue.main.async {
                self.lastError = "Failed to launch backend: \(error.localizedDescription)"
                self.isStarting = false
            }
            log("failed to launch backend: \(error.localizedDescription)")
        }
    }

    private func readBackendStartupError() -> String? {
        let logsDir = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support/DexSpeak/Logs")
        let errorPath = logsDir.appendingPathComponent("backend-startup-error.txt")
        guard FileManager.default.fileExists(atPath: errorPath.path) else {
            return nil
        }
        do {
            let contents = try String(contentsOf: errorPath)
            return contents.split(separator: "\n").last.map(String.init)
        } catch {
            return nil
        }
    }

    private func clearBackendStartupError() {
        let logsDir = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support/DexSpeak/Logs")
        let errorPath = logsDir.appendingPathComponent("backend-startup-error.txt")
        try? FileManager.default.removeItem(at: errorPath)
    }

    private func backendLogFileHandle() -> FileHandle? {
        let logsDir = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Application Support/DexSpeak/Logs")
        let logPath = logsDir.appendingPathComponent("backend-process.log")

        do {
            try FileManager.default.createDirectory(at: logsDir, withIntermediateDirectories: true)
            if !FileManager.default.fileExists(atPath: logPath.path) {
                FileManager.default.createFile(atPath: logPath.path, contents: nil)
            }

            let handle = try FileHandle(forWritingTo: logPath)
            handle.seekToEndOfFile()
            return handle
        } catch {
            return nil
        }
    }
    
    private func retryHealthCheck(attempts: Int, delay: TimeInterval) {
        guard attempts > 0 else {
            DispatchQueue.main.async { [weak self] in
                self?.isStarting = false
                if let startupError = self?.readBackendStartupError() {
                    self?.lastError = startupError
                } else {
                    self?.lastError = "Could not connect to backend service. Please ensure it's running on port \(self?.port ?? 8765). This can happen if another instance is stuck or if startup took longer than 4 minutes."
                }
            }
            return
        }
        
        checkHealth { [weak self] success in
            if success {
                DispatchQueue.main.async {
                    self?.isConnected = true
                    self?.isStarting = false
                    self?.startHealthCheckTimer()
                }
            } else {
                DispatchQueue.global().asyncAfter(deadline: .now() + delay) {
                    self?.retryHealthCheck(attempts: attempts - 1, delay: delay)
                }
            }
        }
    }
    
    private func startHealthCheckTimer() {
        healthCheckTimer?.invalidate()
        healthCheckTimer = Timer.scheduledTimer(withTimeInterval: 5.0, repeats: true) { [weak self] _ in
            self?.checkHealth { success in
                DispatchQueue.main.async {
                    self?.isConnected = success
                }
                if success {
                    self?.refreshModelStatus()
                }
            }
        }
    }
    
    // MARK: - Health Check
    
    private func checkHealth(completion: @escaping (Bool) -> Void) {
        let url = baseURL.appendingPathComponent("health")
        
        var request = URLRequest(url: url)
        request.timeoutInterval = 5.0
        
        URLSession.shared.dataTask(with: request) { [weak self] data, response, error in
            if let error = error {
                print("[BackendService] Health check failed: \(error.localizedDescription)")
                DispatchQueue.main.async {
                    self?.lastError = "Connection failed: \(error.localizedDescription)"
                }
                completion(false)
                return
            }
            
            guard let httpResponse = response as? HTTPURLResponse,
                  httpResponse.statusCode == 200,
                  let data = data else {
                completion(false)
                return
            }
            
            do {
                let status = try self?.decoder.decode(ServerStatus.self, from: data)
                DispatchQueue.main.async {
                    self?.serverStatus = status
                }
                completion(true)
            } catch {
                print("[BackendService] Failed to parse health response: \(error)")
                completion(false)
            }
        }.resume()
    }
    
    // MARK: - API Methods
    
    /// List all voices
    func listVoices() async throws -> [VoiceProfile] {
        let url = baseURL.appendingPathComponent("voices/list")
        let (data, _) = try await URLSession.shared.data(from: url)
        
        struct Response: Codable {
            let voices: [VoiceProfile]
        }
        
        let response = try decoder.decode(Response.self, from: data)
        return response.voices
    }
    
    /// Get queue status
    func getQueueStatus() async throws -> QueueStatusResponse {
        let url = baseURL.appendingPathComponent("queue/status")
        let (data, _) = try await URLSession.shared.data(from: url)
        return try decoder.decode(QueueStatusResponse.self, from: data)
    }
    
    /// Enqueue a TTS job using the unified render endpoint
    func enqueueTTS(text: String, voiceId: String, parameters: SpeechParameters, mode: String = "final") async throws -> EnqueueResponse {
        let url = baseURL.appendingPathComponent("tts/render")
        
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        
        let body: [String: Any] = [
            "text": text,
            "voice_id": voiceId,
            "speed": parameters.speed,
            "pitch": parameters.pitch,
            "mode": mode
        ]
        
        request.httpBody = try JSONSerialization.data(withJSONObject: body)
        
        let (data, response) = try await URLSession.shared.data(for: request)
        
        if let httpResponse = response as? HTTPURLResponse,
           !(200...299).contains(httpResponse.statusCode) {
            let message = errorMessage(from: data)
                ?? "Backend request failed with status \(httpResponse.statusCode)."
            throw APIError(message: message)
        }
        
        // The EnqueueResponse might need to match TTSResponse schema which has job_id
        struct InternalResponse: Codable {
            let jobId: String
            let status: String
        }
        
        let res = try decoder.decode(InternalResponse.self, from: data)
        return EnqueueResponse(jobId: res.jobId, position: 0, estimatedSeconds: nil)
    }
    
    /// Create a custom voice from audio sample
    func createVoice(name: String, audioData: Data, filename: String, provider: String = "sopro", paramsJson: String? = nil, consentConfirmed: Bool) async throws -> VoiceProfile {
        let url = baseURL.appendingPathComponent("voices/clone")
        
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        
        let boundary = UUID().uuidString
        request.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        
        var body = Data()
        
        // Provider field
        body.append("--\(boundary)\r\n".data(using: .utf8)!)
        body.append("Content-Disposition: form-data; name=\"provider\"\r\n\r\n".data(using: .utf8)!)
        body.append("\(provider)\r\n".data(using: .utf8)!)
        
        if let params = paramsJson {
            body.append("--\(boundary)\r\n".data(using: .utf8)!)
            body.append("Content-Disposition: form-data; name=\"params_json\"\r\n\r\n".data(using: .utf8)!)
            body.append("\(params)\r\n".data(using: .utf8)!)
        }
        
        // Name field
        body.append("--\(boundary)\r\n".data(using: .utf8)!)
        body.append("Content-Disposition: form-data; name=\"name\"\r\n\r\n".data(using: .utf8)!)
        body.append("\(name)\r\n".data(using: .utf8)!)
        
        // Consent field
        body.append("--\(boundary)\r\n".data(using: .utf8)!)
        body.append("Content-Disposition: form-data; name=\"consent_confirmed\"\r\n\r\n".data(using: .utf8)!)
        body.append("\(consentConfirmed)\r\n".data(using: .utf8)!)
        
        // Audio file
        body.append("--\(boundary)\r\n".data(using: .utf8)!)
        body.append("Content-Disposition: form-data; name=\"audio_file\"; filename=\"\(filename)\"\r\n".data(using: .utf8)!)
        body.append("Content-Type: audio/wav\r\n\r\n".data(using: .utf8)!)
        body.append(audioData)
        body.append("\r\n".data(using: .utf8)!)
        
        body.append("--\(boundary)--\r\n".data(using: .utf8)!)
        
        request.httpBody = body
        
        let (data, response) = try await URLSession.shared.data(for: request)

        if let httpResponse = response as? HTTPURLResponse,
           !(200...299).contains(httpResponse.statusCode) {
            let message = errorMessage(from: data)
                ?? "Backend request failed with status \(httpResponse.statusCode)."
            throw APIError(message: message)
        }

        guard !data.isEmpty else {
            throw APIError(message: "Backend returned an empty response.")
        }

        return try decoder.decode(VoiceProfile.self, from: data)
    }
    
    /// Synthesize with system voice (quick)
    func synthesizeSystemVoice(text: String, voiceId: String) async throws -> URL {
        let url = baseURL.appendingPathComponent("tts/system")
        
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        
        let body: [String: Any] = [
            "text": text,
            "voice_id": voiceId
        ]
        
        request.httpBody = try JSONSerialization.data(withJSONObject: body)
        
        let (data, _) = try await URLSession.shared.data(for: request)
        
        struct Response: Codable {
            let jobId: String
            let status: String
            let audioUrl: String?
        }
        
        let response = try decoder.decode(Response.self, from: data)
        
        guard let audioPath = response.audioUrl else {
            throw BackendError.synthesissFailed("No audio URL returned")
        }
        
        return baseURL.appendingPathComponent(audioPath)
    }
    
    /// Download audio file
    func downloadAudio(jobId: String) async throws -> Data {
        let url = baseURL.appendingPathComponent("queue/jobs/\(jobId)/audio")
        let (data, _) = try await URLSession.shared.data(from: url)
        return data
    }
    
    /// Cancel a job
    func cancelJob(jobId: String) async throws {
        let url = baseURL.appendingPathComponent("queue/jobs/\(jobId)/cancel")
        
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        
        let (_, _) = try await URLSession.shared.data(for: request)
    }
    
    /// Trigger model download
    func downloadXTTSModel() async throws {
        let url = baseURL.appendingPathComponent("models/download")
        
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        
        let (_, _) = try await URLSession.shared.data(for: request)
    }
    
    /// Get detailed model status
    func getModelStatus() async throws -> ModelStatusResponse {
        let url = baseURL.appendingPathComponent("models/status")
        let (data, _) = try await URLSession.shared.data(from: url)
        return try decoder.decode(ModelStatusResponse.self, from: data)
    }

    func refreshModelStatus() {
        Task {
            do {
                let status = try await getModelStatus()
                await MainActor.run {
                    self.modelStatus = status
                }
            } catch {
                // Ignore to avoid spamming UI with transient errors.
            }
        }
    }
}

struct ModelStatusResponse: Codable {
    let name: String
    let downloaded: Bool
    let loaded: Bool
    let path: String
}


// MARK: - Response Types

struct QueueStatusResponse: Codable {
    let pending: Int
    let processing: Int
    let completed: Int
    let failed: Int
    let jobs: [TTSJob]
}

struct EnqueueResponse: Codable {
    let jobId: String
    let position: Int
    let estimatedSeconds: Double?
}


// MARK: - Errors

enum BackendError: LocalizedError {
    case notConnected
    case synthesissFailed(String)
    case invalidResponse
    
    var errorDescription: String? {
        switch self {
        case .notConnected:
            return "Backend service is not connected"
        case .synthesissFailed(let message):
            return "Synthesis failed: \(message)"
        case .invalidResponse:
            return "Invalid response from server"
        }
    }
}
