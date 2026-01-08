import Foundation
import Combine

/// Manages the backend Python service lifecycle and API communication
class BackendService: ObservableObject {
    @Published var isConnected: Bool = false
    @Published var isStarting: Bool = false
    @Published var lastError: String?
    @Published var serverStatus: ServerStatus?
    
    private var process: Process?
    private var healthCheckTimer: Timer?
    private var cancellables = Set<AnyCancellable>()
    
    private let host = "127.0.0.1"
    private let port = 8765
    
    private var baseURL: URL {
        URL(string: "http://\(host):\(port)")!
    }
    
    struct ServerStatus: Codable {
        let status: String
        let version: String
        let models: ModelStatus
        let queue: QueueStatus
        
        struct ModelStatus: Codable {
            let xtts_loaded: Bool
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
        
        // First check if backend is already running
        checkHealth { [weak self] success in
            if success {
                self?.isConnected = true
                self?.isStarting = false
                self?.startHealthCheckTimer()
            } else {
                self?.startBackendProcess()
            }
        }
    }
    
    func stop() {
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
        // Look for backend in different locations
        let possiblePaths = [
            // Development: run from source
            Bundle.main.resourcePath.map { URL(fileURLWithPath: $0).appendingPathComponent("Backend/backend-macos-arm64") },
            // Packaged: binary in Resources
            Bundle.main.url(forResource: "backend-macos-arm64", withExtension: nil),
            // Development fallback: run Python directly
            nil
        ].compactMap { $0 }
        
        // For now, assume we're running in development mode
        // and the backend should be started separately
        print("[BackendService] Waiting for backend to be started externally...")
        
        // Try to connect with retries
        retryHealthCheck(attempts: 10, delay: 1.0)
    }
    
    private func retryHealthCheck(attempts: Int, delay: TimeInterval) {
        guard attempts > 0 else {
            DispatchQueue.main.async { [weak self] in
                self?.isStarting = false
                self?.lastError = "Could not connect to backend service. Please ensure it's running on port \(self?.port ?? 8765)."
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
                let status = try JSONDecoder().decode(ServerStatus.self, from: data)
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
        
        let response = try JSONDecoder().decode(Response.self, from: data)
        return response.voices
    }
    
    /// Get queue status
    func getQueueStatus() async throws -> QueueStatusResponse {
        let url = baseURL.appendingPathComponent("queue/status")
        let (data, _) = try await URLSession.shared.data(from: url)
        return try JSONDecoder().decode(QueueStatusResponse.self, from: data)
    }
    
    /// Enqueue a TTS job
    func enqueueTTS(text: String, voiceId: String, parameters: SpeechParameters) async throws -> EnqueueResponse {
        let url = baseURL.appendingPathComponent("queue/enqueue")
        
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        
        let body: [String: Any] = [
            "text": text,
            "voice_id": voiceId,
            "speed": parameters.speed,
            "pitch": parameters.pitch
        ]
        
        request.httpBody = try JSONSerialization.data(withJSONObject: body)
        
        let (data, _) = try await URLSession.shared.data(for: request)
        return try JSONDecoder().decode(EnqueueResponse.self, from: data)
    }
    
    /// Create a custom voice from audio sample
    func createVoice(name: String, audioData: Data, filename: String, consentConfirmed: Bool) async throws -> VoiceProfile {
        let url = baseURL.appendingPathComponent("voices/clone")
        
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        
        let boundary = UUID().uuidString
        request.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        
        var body = Data()
        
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
        
        let (data, _) = try await URLSession.shared.data(for: request)
        return try JSONDecoder().decode(VoiceProfile.self, from: data)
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
            let job_id: String
            let status: String
            let audio_url: String?
        }
        
        let response = try JSONDecoder().decode(Response.self, from: data)
        
        guard let audioPath = response.audio_url else {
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
    let job_id: String
    let position: Int
    let estimated_seconds: Double?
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
