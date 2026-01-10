import SwiftUI
import AppKit

/// DexSpeak - macOS Text-to-Speech with Voice Cloning
/// Main application entry point
@main
struct DexSpeakApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var appDelegate
    @StateObject private var appState = AppState()
    @StateObject private var backendService = BackendService()
    
    var body: some Scene {
        WindowGroup {
            MainWindow()
                .environmentObject(appState)
                .environmentObject(backendService)
                .frame(minWidth: 1100, minHeight: 700)
                .background(StarsilkTheme.background)
                .preferredColorScheme(.dark)
        }
        .windowStyle(.hiddenTitleBar)
        
        Settings {
            SettingsView()
                .environmentObject(appState)
                .environmentObject(backendService)
        }
    }
}

/// App delegate for handling app lifecycle events
class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        // App launched
    }
    
    func applicationWillTerminate(_ notification: Notification) {
        // App terminating
    }
    
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return true
    }
}


/// Global application state
class AppState: ObservableObject {
    // Navigation
    @Published var selectedSidebarItem: SidebarItem = .voices
    @Published var showConsole: Bool = false
    @Published var showExportSheet: Bool = false
    
    // Project
    @Published var currentProject: Project?
    @Published var projects: [Project] = []
    
    // Voices
    @Published var voices: [VoiceProfile] = []
    @Published var selectedVoice: VoiceProfile?
    
    // Queue
    @Published var queueJobs: [TTSJob] = []
    
    // Playback
    @Published var isPlaying: Bool = false
    @Published var currentPlaybackTime: Double = 0
    
    enum SidebarItem: String, CaseIterable, Identifiable {
        case voices = "Voices"
        case projects = "Projects"
        case queue = "Queue"
        case settings = "Settings"
        
        var id: String { rawValue }
        
        var icon: String {
            switch self {
            case .voices: return "waveform.circle"
            case .projects: return "folder"
            case .queue: return "list.bullet.rectangle"
            case .settings: return "gearshape"
            }
        }
    }
    
    func createNewProject() {
        let project = Project(
            id: UUID().uuidString,
            name: "Untitled Project",
            createdAt: Date(),
            scenes: []
        )
        projects.append(project)
        currentProject = project
    }
    
    func openProject() {
        // TODO: Show file picker
    }
    
    func togglePlayback() {
        isPlaying.toggle()
    }
    
    func stopPlayback() {
        isPlaying = false
        currentPlaybackTime = 0
    }
    
    func previewSelection() {
        // TODO: Preview selected text with current voice
    }
}
