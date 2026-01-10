import Foundation

/// Represents a TTS project containing scenes and blocks
struct Project: Codable, Identifiable {
    let id: String
    var name: String
    var createdAt: Date
    var modifiedAt: Date?
    var scenes: [ProjectScene]
    
    init(id: String, name: String, createdAt: Date, scenes: [ProjectScene] = []) {
        self.id = id
        self.name = name
        self.createdAt = createdAt
        self.scenes = scenes
    }
}


/// A scene within a project (e.g., a chapter or segment)
/// Named ProjectScene to avoid shadowing SwiftUI's Scene protocol
struct ProjectScene: Codable, Identifiable {
    let id: String
    var name: String
    var blocks: [TextBlock]
    
    init(id: String = UUID().uuidString, name: String, blocks: [TextBlock] = []) {
        self.id = id
        self.name = name
        self.blocks = blocks
    }
}


/// A block of text to be synthesized
struct TextBlock: Codable, Identifiable {
    let id: String
    var text: String
    var voiceId: String?
    var parameters: SpeechParameters
    var renderedAudioURL: URL?
    var status: RenderStatus
    
    init(
        id: String = UUID().uuidString,
        text: String,
        voiceId: String? = nil,
        parameters: SpeechParameters = SpeechParameters(),
        renderedAudioURL: URL? = nil,
        status: RenderStatus = .notRendered
    ) {
        self.id = id
        self.text = text
        self.voiceId = voiceId
        self.parameters = parameters
        self.renderedAudioURL = renderedAudioURL
        self.status = status
    }
    
    enum RenderStatus: String, Codable {
        case notRendered
        case queued
        case rendering
        case completed
        case failed
    }
}


/// Speech synthesis parameters
struct SpeechParameters: Codable {
    var speed: Double = 1.0
    var pitch: Double = 0.0
    var volume: Double = 1.0
    
    // Custom tags parsed from text
    var customTags: [String: String] = [:]
}


/// Voice profile metadata
struct VoiceProfile: Codable, Identifiable {
    let id: String
    var name: String
    var type: VoiceType
    var provider: String
    var createdAt: Date
    var sampleDurationSeconds: Double?
    var qualityScore: Double?
    var samplePath: String?
    var referenceClips: [String]?
    var preferredClipId: String?
    var embeddingPath: String?
    var description: String?
    var consentConfirmed: Bool
    var providerParams: [String: String]? // [String: Any] is tricky with Codable, using String for now
    
    enum VoiceType: String, Codable {
        case system
        case custom
        case cloud
    }
}


/// TTS job in the queue
struct TTSJob: Codable, Identifiable {
    let id: String
    var voiceId: String
    var textPreview: String
    var textLength: Int
    var chunkCount: Int
    var chunksCompleted: Int
    var status: JobStatus
    var progressPercent: Double
    var createdAt: Date
    var startedAt: Date?
    var completedAt: Date?
    var estimatedSecondsRemaining: Double?
    var error: String?
    var outputPath: String?
    
    enum JobStatus: String, Codable {
        case pending
        case processing
        case completed
        case failed
        case cancelled
    }
    
    var isActive: Bool {
        status == .pending || status == .processing
    }
}


/// Export preset configuration
struct ExportPreset: Codable, Identifiable {
    let id: String
    var name: String
    var format: AudioFormat
    var sampleRate: Int
    var bitDepth: Int?  // For WAV
    var bitrate: Int?   // For MP3/M4A
    var loudnessTargetLUFS: Double
    var addWatermark: Bool
    
    enum AudioFormat: String, Codable, CaseIterable {
        case wav
        case mp3
        case m4a
        
        var fileExtension: String { rawValue }
        
        var displayName: String {
            switch self {
            case .wav: return "WAV (Lossless)"
            case .mp3: return "MP3"
            case .m4a: return "M4A (AAC)"
            }
        }
    }
    
    static let presets: [ExportPreset] = [
        ExportPreset(
            id: "narration",
            name: "Narration",
            format: .wav,
            sampleRate: 48000,
            bitDepth: 24,
            loudnessTargetLUFS: -16.0,
            addWatermark: true
        ),
        ExportPreset(
            id: "terminal-whisper",
            name: "Terminal Whisper",
            format: .wav,
            sampleRate: 22050,
            bitDepth: 16,
            loudnessTargetLUFS: -18.0,
            addWatermark: true
        ),
        ExportPreset(
            id: "broadcast",
            name: "Broadcast",
            format: .mp3,
            sampleRate: 48000,
            bitrate: 320,
            loudnessTargetLUFS: -14.0,
            addWatermark: true
        ),
        ExportPreset(
            id: "ritual",
            name: "Ritual",
            format: .m4a,
            sampleRate: 24000,
            bitrate: 192,
            loudnessTargetLUFS: -16.0,
            addWatermark: false
        )
    ]
}


/// Application settings
struct AppSettings: Codable {
    // General
    var localOnlyMode: Bool = true
    var enableCloudProviders: Bool = false
    
    // Performance
    var useMPS: Bool = true
    var cpuThreads: Int = 4
    var chunkMaxChars: Int = 200
    
    // Audio
    var defaultSampleRate: Int = 24000
    var defaultWatermarkEnabled: Bool = true
    
    // Paths
    var modelsDirectory: String?
    var customVoicesDirectory: String?
    
    // UI
    var showConsoleOnStartup: Bool = false
    var ambientBackgroundEnabled: Bool = true
}
