import SwiftUI

/// Main application window with three-panel layout
struct MainWindow: View {
    @EnvironmentObject var appState: AppState
    @EnvironmentObject var backendService: BackendService
    
    @State private var sidebarWidth: CGFloat = 220
    @State private var inspectorWidth: CGFloat = 280
    
    var body: some View {
        ZStack {
            // Ambient background
            AmbientBackground()
            
            // Main layout
            HStack(spacing: 0) {
                // Left sidebar
                SidebarView()
                    .frame(width: sidebarWidth)
                
                // Divider
                Rectangle()
                    .fill(StarsilkTheme.border)
                    .frame(width: 1)
                
                // Main content area
                VStack(spacing: 0) {
                    // Studio or content based on selection
                    mainContent
                    
                    // Console (collapsible)
                    if appState.showConsole {
                        Rectangle()
                            .fill(StarsilkTheme.border)
                            .frame(height: 1)
                        
                        ConsoleView()
                            .frame(height: 200)
                    }
                }
                
                // Divider
                Rectangle()
                    .fill(StarsilkTheme.border)
                    .frame(width: 1)
                
                // Right inspector
                InspectorView()
                    .frame(width: inspectorWidth)
            }
            
            // Backend status overlay
            if !backendService.isConnected {
                BackendStatusOverlay()
            }
        }
        .onAppear {
            backendService.start()
        }
        .onDisappear {
            backendService.stop()
        }
    }
    
    @ViewBuilder
    private var mainContent: some View {
        switch appState.selectedSidebarItem {
        case .voices:
            VoiceLibraryView()
        case .projects:
            if appState.currentProject != nil {
                StudioView()
            } else {
                ProjectListView()
            }
        case .queue:
            QueueView()
        case .settings:
            SettingsView()
        }
    }
}


// MARK: - Sidebar

struct SidebarView: View {
    @EnvironmentObject var appState: AppState
    
    var body: some View {
        VStack(spacing: 0) {
            // App header
            HStack {
                Text("DexSpeak")
                    .font(StarsilkTheme.fontHeading)
                    .foregroundColor(StarsilkTheme.textPrimary)
                
                Spacer()
                
                // Connection indicator
                Circle()
                    .fill(StarsilkTheme.success)
                    .frame(width: 8, height: 8)
                    .starsilkGlow(StarsilkTheme.success, radius: 4)
            }
            .padding(StarsilkTheme.spacingMD)
            
            Divider()
                .background(StarsilkTheme.border)
            
            // Navigation items
            ScrollView {
                VStack(spacing: StarsilkTheme.spacingXS) {
                    ForEach(AppState.SidebarItem.allCases) { item in
                        SidebarButton(
                            item: item,
                            isSelected: appState.selectedSidebarItem == item
                        ) {
                            appState.selectedSidebarItem = item
                        }
                    }
                }
                .padding(StarsilkTheme.spacingSM)
            }
            
            Spacer()
            
            // Quick actions
            VStack(spacing: StarsilkTheme.spacingSM) {
                Button {
                    appState.createNewProject()
                    appState.selectedSidebarItem = .projects
                } label: {
                    Label("New Project", systemImage: "plus")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(StarsilkPrimaryButtonStyle())
            }
            .padding(StarsilkTheme.spacingMD)
        }
        .background(StarsilkTheme.surface.opacity(0.5))
    }
}


struct SidebarButton: View {
    let item: AppState.SidebarItem
    let isSelected: Bool
    let action: () -> Void
    
    var body: some View {
        Button(action: action) {
            HStack(spacing: StarsilkTheme.spacingSM) {
                Image(systemName: item.icon)
                    .font(.system(size: 16, weight: .medium))
                    .frame(width: 24)
                
                Text(item.rawValue)
                    .font(StarsilkTheme.fontBody)
                
                Spacer()
                
                // Badge for queue
                if item == .queue {
                    Text("3")
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.background)
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(StarsilkTheme.primary)
                        .cornerRadius(10)
                }
            }
            .foregroundColor(isSelected ? StarsilkTheme.primary : StarsilkTheme.textSecondary)
            .padding(.horizontal, StarsilkTheme.spacingSM)
            .padding(.vertical, StarsilkTheme.spacingSM)
            .background(
                isSelected ? StarsilkTheme.primary.opacity(0.1) : Color.clear
            )
            .cornerRadius(StarsilkTheme.radiusSM)
        }
        .buttonStyle(.plain)
    }
}


// MARK: - Inspector

struct InspectorView: View {
    @EnvironmentObject var appState: AppState
    
    var body: some View {
        VStack(spacing: 0) {
            // Header
            HStack {
                Text("Inspector")
                    .font(StarsilkTheme.fontSubheading)
                    .foregroundColor(StarsilkTheme.textSecondary)
                
                Spacer()
            }
            .padding(StarsilkTheme.spacingMD)
            
            Divider()
                .background(StarsilkTheme.border)
            
            ScrollView {
                VStack(alignment: .leading, spacing: StarsilkTheme.spacingMD) {
                    // Voice selection
                    VStack(alignment: .leading, spacing: StarsilkTheme.spacingSM) {
                        Text("Voice")
                            .font(StarsilkTheme.fontCaption)
                            .foregroundColor(StarsilkTheme.textTertiary)
                        
                        VoiceSelector()
                    }
                    
                    Divider()
                        .background(StarsilkTheme.border)
                    
                    // Speech parameters
                    VStack(alignment: .leading, spacing: StarsilkTheme.spacingSM) {
                        Text("Parameters")
                            .font(StarsilkTheme.fontCaption)
                            .foregroundColor(StarsilkTheme.textTertiary)
                        
                        ParameterSlider(label: "Speed", value: .constant(1.0), range: 0.5...2.0)
                        ParameterSlider(label: "Pitch", value: .constant(0), range: -12...12)
                    }
                    
                    Divider()
                        .background(StarsilkTheme.border)
                    
                    // Export settings
                    VStack(alignment: .leading, spacing: StarsilkTheme.spacingSM) {
                        Text("Export")
                            .font(StarsilkTheme.fontCaption)
                            .foregroundColor(StarsilkTheme.textTertiary)
                        
                        ExportPresetPicker()
                    }
                }
                .padding(StarsilkTheme.spacingMD)
            }
            
            Spacer()
            
            // Export button
            VStack {
                Button {
                    appState.showExportSheet = true
                } label: {
                    Label("Export Audio", systemImage: "square.and.arrow.up")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(StarsilkSecondaryButtonStyle())
                .disabled(appState.currentProject == nil)
            }
            .padding(StarsilkTheme.spacingMD)
        }
        .background(StarsilkTheme.surface.opacity(0.5))
    }
}


struct VoiceSelector: View {
    @EnvironmentObject var appState: AppState
    
    var body: some View {
        Menu {
            ForEach(appState.voices, id: \.id) { voice in
                Button {
                    appState.selectedVoice = voice
                } label: {
                    HStack {
                        Text(voice.name)
                        if voice.id == appState.selectedVoice?.id {
                            Image(systemName: "checkmark")
                        }
                    }
                }
            }
            
            if appState.voices.isEmpty {
                Text("No voices available")
                    .foregroundColor(StarsilkTheme.textTertiary)
            }
        } label: {
            HStack {
                Image(systemName: "waveform")
                    .foregroundColor(StarsilkTheme.primary)
                
                Text(appState.selectedVoice?.name ?? "Select Voice")
                    .foregroundColor(StarsilkTheme.textPrimary)
                
                Spacer()
                
                Image(systemName: "chevron.down")
                    .font(.caption)
                    .foregroundColor(StarsilkTheme.textTertiary)
            }
            .padding(StarsilkTheme.spacingSM)
            .background(StarsilkTheme.surfaceElevated)
            .cornerRadius(StarsilkTheme.radiusSM)
            .overlay(
                RoundedRectangle(cornerRadius: StarsilkTheme.radiusSM)
                    .stroke(StarsilkTheme.border, lineWidth: 1)
            )
        }
    }
}


struct ParameterSlider: View {
    let label: String
    @Binding var value: Double
    let range: ClosedRange<Double>
    
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(label)
                    .font(StarsilkTheme.fontBody)
                    .foregroundColor(StarsilkTheme.textSecondary)
                
                Spacer()
                
                Text(String(format: "%.1f", value))
                    .font(StarsilkTheme.fontMono)
                    .foregroundColor(StarsilkTheme.primary)
            }
            
            Slider(value: $value, in: range)
                .tint(StarsilkTheme.primary)
        }
    }
}


struct ExportPresetPicker: View {
    @State private var selectedPreset = "Narration"
    
    let presets = ["Narration", "Terminal Whisper", "Broadcast", "Ritual"]
    
    var body: some View {
        VStack(spacing: StarsilkTheme.spacingSM) {
            ForEach(presets, id: \.self) { preset in
                Button {
                    selectedPreset = preset
                } label: {
                    HStack {
                        Image(systemName: selectedPreset == preset ? "checkmark.circle.fill" : "circle")
                            .foregroundColor(selectedPreset == preset ? StarsilkTheme.primary : StarsilkTheme.textTertiary)
                        
                        Text(preset)
                            .font(StarsilkTheme.fontBody)
                            .foregroundColor(StarsilkTheme.textPrimary)
                        
                        Spacer()
                    }
                    .padding(.vertical, 4)
                }
                .buttonStyle(.plain)
            }
        }
    }
}


// MARK: - Backend Status Overlay

struct BackendStatusOverlay: View {
    @EnvironmentObject var backendService: BackendService
    
    var body: some View {
        ZStack {
            Color.black.opacity(0.8)
                .ignoresSafeArea()
            
            VStack(spacing: StarsilkTheme.spacingLG) {
                StarsilkLoadingIndicator(size: 48)
                
                Text("Starting backend service...")
                    .font(StarsilkTheme.fontSubheading)
                    .foregroundColor(StarsilkTheme.textPrimary)
                
                if let error = backendService.lastError {
                    Text(error)
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.error)
                        .multilineTextAlignment(.center)
                        .padding(.horizontal, 40)
                    
                    Button("Retry") {
                        backendService.start()
                    }
                    .buttonStyle(StarsilkPrimaryButtonStyle())
                }
            }
            .starsilkPanel(glow: true)
            .frame(maxWidth: 400)
        }
    }
}


// MARK: - Placeholder Views

struct VoiceLibraryView: View {
    var body: some View {
        VStack {
            Text("Voice Library")
                .font(StarsilkTheme.fontTitle)
                .foregroundColor(StarsilkTheme.textPrimary)
            
            Text("Manage your system and custom voices")
                .font(StarsilkTheme.fontBody)
                .foregroundColor(StarsilkTheme.textSecondary)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}


struct ProjectListView: View {
    var body: some View {
        VStack {
            Text("Projects")
                .font(StarsilkTheme.fontTitle)
                .foregroundColor(StarsilkTheme.textPrimary)
            
            Text("Select or create a project to begin")
                .font(StarsilkTheme.fontBody)
                .foregroundColor(StarsilkTheme.textSecondary)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}


struct StudioView: View {
    var body: some View {
        VStack {
            Text("TTS Studio")
                .font(StarsilkTheme.fontTitle)
                .foregroundColor(StarsilkTheme.textPrimary)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}


struct QueueView: View {
    var body: some View {
        VStack {
            Text("Queue")
                .font(StarsilkTheme.fontTitle)
                .foregroundColor(StarsilkTheme.textPrimary)
            
            Text("Manage your rendering queue")
                .font(StarsilkTheme.fontBody)
                .foregroundColor(StarsilkTheme.textSecondary)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}


struct SettingsView: View {
    var body: some View {
        VStack {
            Text("Settings")
                .font(StarsilkTheme.fontTitle)
                .foregroundColor(StarsilkTheme.textPrimary)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}


struct ConsoleView: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                Text("Console")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textTertiary)
                
                Spacer()
                
                Button {
                    // Clear console
                } label: {
                    Image(systemName: "trash")
                        .foregroundColor(StarsilkTheme.textTertiary)
                }
                .buttonStyle(.plain)
            }
            .padding(.horizontal, StarsilkTheme.spacingMD)
            .padding(.vertical, StarsilkTheme.spacingSM)
            
            Divider()
                .background(StarsilkTheme.border)
            
            ScrollView {
                VStack(alignment: .leading, spacing: 2) {
                    Text("[INFO] Backend connected on port 8765")
                        .font(StarsilkTheme.fontMono)
                        .foregroundColor(StarsilkTheme.textSecondary)
                    
                    Text("[INFO] Loaded 2 system voices")
                        .font(StarsilkTheme.fontMono)
                        .foregroundColor(StarsilkTheme.textSecondary)
                }
                .padding(StarsilkTheme.spacingMD)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .background(StarsilkTheme.background)
        }
        .background(StarsilkTheme.surface)
    }
}


#Preview {
    MainWindow()
        .environmentObject(AppState())
        .environmentObject(BackendService())
        .frame(width: 1200, height: 800)
}
