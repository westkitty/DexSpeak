import Foundation
import AVFoundation

/// Manages audio playback for previewing and playing rendered TTS
@MainActor
class AudioPlayer: NSObject, ObservableObject {
    @Published var isPlaying: Bool = false
    @Published var currentTime: Double = 0
    @Published var duration: Double = 0
    @Published var isLoading: Bool = false
    
    private var player: AVAudioPlayer?
    private var displayLink: Timer?
    
    override init() {
        super.init()
    }
    
    // MARK: - Playback Control
    
    func load(url: URL) async throws {
        await MainActor.run {
            isLoading = true
        }
        
        print("[AudioPlayer] Loading URL: \(url)")
        
        do {
            
            let newPlayer = try AVAudioPlayer(contentsOf: url)
            newPlayer.delegate = self
            newPlayer.prepareToPlay()
            
            await MainActor.run {
                self.player = newPlayer
                self.duration = newPlayer.duration
                self.currentTime = 0
                self.isLoading = false
            }
        } catch {
            await MainActor.run {
                self.isLoading = false
            }
            throw error
        }
    }
    
    func load(data: Data) throws {
        let newPlayer = try AVAudioPlayer(data: data)
        newPlayer.delegate = self
        newPlayer.prepareToPlay()
        
        self.player = newPlayer
        self.duration = newPlayer.duration
        self.currentTime = 0
    }
    
    func play() {
        guard let player = player else { 
            print("[AudioPlayer] Error: No player to play")
            return 
        }
        
        print("[AudioPlayer] Starting playback")
        player.play()
        isPlaying = true
        startDisplayLink()
    }
    
    func pause() {
        player?.pause()
        isPlaying = false
        stopDisplayLink()
    }
    
    func stop() {
        player?.stop()
        player?.currentTime = 0
        isPlaying = false
        currentTime = 0
        stopDisplayLink()
    }
    
    func toggle() {
        if isPlaying {
            pause()
        } else {
            play()
        }
    }
    
    func seek(to time: Double) {
        player?.currentTime = time
        currentTime = time
    }
    
    func seekForward(seconds: Double = 5) {
        let newTime = min(currentTime + seconds, duration)
        seek(to: newTime)
    }
    
    func seekBackward(seconds: Double = 5) {
        let newTime = max(currentTime - seconds, 0)
        seek(to: newTime)
    }
    
    // MARK: - Display Link
    
    private func startDisplayLink() {
        displayLink?.invalidate()
        displayLink = Timer.scheduledTimer(withTimeInterval: 1/30, repeats: true) { [weak self] _ in
            Task { @MainActor in
                guard let self = self, let player = self.player else { return }
                self.currentTime = player.currentTime
            }
        }
    }
    
    private func stopDisplayLink() {
        displayLink?.invalidate()
        displayLink = nil
    }
    
    // MARK: - Utilities
    
    var formattedCurrentTime: String {
        formatTime(currentTime)
    }
    
    var formattedDuration: String {
        formatTime(duration)
    }
    
    var progress: Double {
        guard duration > 0 else { return 0 }
        return currentTime / duration
    }
    
    private func formatTime(_ time: Double) -> String {
        let minutes = Int(time) / 60
        let seconds = Int(time) % 60
        return String(format: "%d:%02d", minutes, seconds)
    }
}


// MARK: - AVAudioPlayerDelegate

extension AudioPlayer: AVAudioPlayerDelegate {
    nonisolated func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
        Task { @MainActor in
            self.isPlaying = false
            self.currentTime = 0
            self.stopDisplayLink()
        }
    }
    
    nonisolated func audioPlayerDecodeErrorDidOccur(_ player: AVAudioPlayer, error: Error?) {
        Task { @MainActor in
            self.isPlaying = false
            self.stopDisplayLink()
        }
        
        if let error = error {
            print("[AudioPlayer] Decode error: \(error.localizedDescription)")
        }
    }
}


// MARK: - Audio Recorder

/// Records audio from the microphone for voice cloning
@MainActor
class AudioRecorder: NSObject, ObservableObject {
    @Published var isRecording: Bool = false
    @Published var recordingTime: Double = 0
    @Published var audioLevel: Float = 0
    @Published var recordingURL: URL?
    
    private var audioRecorder: AVAudioRecorder?
    private var levelTimer: Timer?
    private var startTime: Date?
    
    override init() {
        super.init()
    }
    
    var formattedTime: String {
        let minutes = Int(recordingTime) / 60
        let seconds = Int(recordingTime) % 60
        return String(format: "%d:%02d", minutes, seconds)
    }
    
    // MARK: - Recording
    
    func startRecording() throws {
        print("[AudioRecorder] startRecording() called")
        
        // Create temporary file URL
        let tempDir = FileManager.default.temporaryDirectory
        let filename = "voice_sample_\(UUID().uuidString).wav"
        let url = tempDir.appendingPathComponent(filename)
        
        // Recording settings for high quality voice
        let settings: [String: Any] = [
            AVFormatIDKey: Int(kAudioFormatLinearPCM),
            AVSampleRateKey: 44100,
            AVNumberOfChannelsKey: 1,
            AVLinearPCMBitDepthKey: 16,
            AVLinearPCMIsFloatKey: false,
            AVLinearPCMIsBigEndianKey: false
        ]
        
        audioRecorder = try AVAudioRecorder(url: url, settings: settings)
        audioRecorder?.isMeteringEnabled = true
        audioRecorder?.prepareToRecord()
        
        if audioRecorder?.record() == true {
            print("[AudioRecorder] Recording started successfully at \(url)")
            isRecording = true
            recordingURL = url
            startTime = Date()
            startLevelTimer()
        } else {
            print("[AudioRecorder] ERROR: Failed to start recording")
            throw RecorderError.failedToStart
        }
    }
    
    func stopRecording() -> URL? {
        print("[AudioRecorder] stopRecording() called. Current recordingURL: \(String(describing: recordingURL))")
        audioRecorder?.stop()
        isRecording = false
        stopLevelTimer()
        
        let url = recordingURL
        audioRecorder = nil
        startTime = nil
        // recordingTime = 0 // Keep recordingTime for UI feedback
        audioLevel = 0
        
        print("[AudioRecorder] stopRecording() finished. Returning URL: \(String(describing: url))")
        return url
    }
    
    func cancelRecording() {
        if let url = recordingURL {
            try? FileManager.default.removeItem(at: url)
        }
        
        audioRecorder?.stop()
        audioRecorder = nil
        isRecording = false
        recordingURL = nil
        startTime = nil
        recordingTime = 0
        audioLevel = 0
        stopLevelTimer()
    }
    
    // MARK: - Level Metering
    
    private func startLevelTimer() {
        levelTimer?.invalidate()
        levelTimer = Timer.scheduledTimer(withTimeInterval: 1/30, repeats: true) { [weak self] _ in
            Task { @MainActor in
                guard let self = self, let recorder = self.audioRecorder else { return }
                
                recorder.updateMeters()
                
                // Convert dB to linear scale (0-1)
                let db = recorder.averagePower(forChannel: 0)
                let linear = pow(10, db / 20)
                self.audioLevel = min(max(linear, 0), 1)
                
                // Update time
                if let start = self.startTime {
                    self.recordingTime = Date().timeIntervalSince(start)
                }
            }
        }
    }
    
    private func stopLevelTimer() {
        levelTimer?.invalidate()
        levelTimer = nil
    }
    
    enum RecorderError: LocalizedError {
        case failedToStart
        case noMicrophoneAccess
        
        var errorDescription: String? {
            switch self {
            case .failedToStart:
                return "Failed to start recording"
            case .noMicrophoneAccess:
                return "Microphone access is required for recording"
            }
        }
    }
}
