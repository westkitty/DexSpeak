import SwiftUI

/// Settings view for app configuration
struct SettingsView: View {
    @EnvironmentObject var appState: AppState
    @EnvironmentObject var backendService: BackendService
    
    @State private var settings = AppSettings()
    @State private var isDownloadingModel = false
    @State private var modelDownloadProgress: Double = 0
    @State private var showingModelInfo = false
    
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: StarsilkTheme.spacingLG) {
                // Privacy & Mode
                settingsSection("Privacy & Mode") {
                    privacySettings
                }
                
                // Model Management
                settingsSection("Voice Cloning Model") {
                    modelSettings
                }
                
                // Performance
                settingsSection("Performance") {
                    performanceSettings
                }
                
                // Audio
                settingsSection("Audio") {
                    audioSettings
                }
                
                // Storage
                settingsSection("Storage") {
                    storageSettings
                }
                
                // About
                settingsSection("About") {
                    aboutSection
                }
            }
            .padding(StarsilkTheme.spacingLG)
        }
        .background(StarsilkTheme.background)
    }
    
    // MARK: - Section Builder
    
    @ViewBuilder
    private func settingsSection<Content: View>(_ title: String, @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: StarsilkTheme.spacingMD) {
            Text(title)
                .font(StarsilkTheme.fontHeading)
                .foregroundColor(StarsilkTheme.textPrimary)
            
            content()
                .starsilkCard()
        }
    }
    
    // MARK: - Privacy Settings
    
    private var privacySettings: some View {
        VStack(alignment: .leading, spacing: StarsilkTheme.spacingMD) {
            Toggle(isOn: $settings.localOnlyMode) {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Local-Only Mode")
                        .font(StarsilkTheme.fontBody)
                        .foregroundColor(StarsilkTheme.textPrimary)
                    
                    Text("All processing happens on your device. No data leaves your Mac.")
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.textSecondary)
                }
            }
            .toggleStyle(SwitchToggleStyle(tint: StarsilkTheme.primary))
            
            if !settings.localOnlyMode {
                Divider()
                    .background(StarsilkTheme.border)
                
                Toggle(isOn: $settings.enableCloudProviders) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Enable Cloud Providers")
                            .font(StarsilkTheme.fontBody)
                            .foregroundColor(StarsilkTheme.textPrimary)
                        
                        Text("Allow optional cloud services like ElevenLabs (requires account)")
                            .font(StarsilkTheme.fontCaption)
                            .foregroundColor(StarsilkTheme.textSecondary)
                    }
                }
                .toggleStyle(SwitchToggleStyle(tint: StarsilkTheme.warning))
                
                // Warning
                HStack(spacing: StarsilkTheme.spacingSM) {
                    Image(systemName: "exclamationmark.triangle.fill")
                        .foregroundColor(StarsilkTheme.warning)
                    
                    Text("Cloud providers will send audio and text to external servers. Review their privacy policies before enabling.")
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.warning)
                }
                .padding(StarsilkTheme.spacingSM)
                .background(StarsilkTheme.warning.opacity(0.1))
                .cornerRadius(StarsilkTheme.radiusSM)
            }
        }
    }
    
    // MARK: - Model Settings
    
    private var modelSettings: some View {
        VStack(alignment: .leading, spacing: StarsilkTheme.spacingMD) {
            // Model status
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("XTTS v2")
                        .font(StarsilkTheme.fontSubheading)
                        .foregroundColor(StarsilkTheme.textPrimary)
                    
                    Text("Local voice cloning model from Coqui")
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.textSecondary)
                }
                
                Spacer()
                
                if backendService.serverStatus?.models.xtts_loaded == true {
                    HStack(spacing: 4) {
                        Image(systemName: "checkmark.circle.fill")
                        Text("Ready")
                    }
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.success)
                } else {
                    HStack(spacing: 4) {
                        Image(systemName: "xmark.circle")
                        Text("Not Downloaded")
                    }
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textTertiary)
                }
            }
            
            // Download progress
            if isDownloadingModel {
                VStack(spacing: StarsilkTheme.spacingSM) {
                    StarsilkProgressBar(progress: modelDownloadProgress)
                    
                    HStack {
                        Text("Downloading model files...")
                            .font(StarsilkTheme.fontCaption)
                            .foregroundColor(StarsilkTheme.textSecondary)
                        
                        Spacer()
                        
                        Text("\(Int(modelDownloadProgress * 100))%")
                            .font(StarsilkTheme.fontMono)
                            .foregroundColor(StarsilkTheme.primary)
                    }
                }
            }
            
            // Actions
            HStack {
                if backendService.serverStatus?.models.xtts_loaded != true {
                    Button {
                        downloadModel()
                    } label: {
                        Label("Download Model (1.8 GB)", systemImage: "arrow.down.circle")
                    }
                    .buttonStyle(StarsilkPrimaryButtonStyle())
                    .disabled(isDownloadingModel)
                }
                
                Button {
                    showingModelInfo = true
                } label: {
                    Label("Model Info", systemImage: "info.circle")
                }
                .buttonStyle(StarsilkGhostButtonStyle())
            }
            
            // Storage info
            Text("Model stored in: ~/Library/Application Support/DexSpeak/Models")
                .font(StarsilkTheme.fontCaption)
                .foregroundColor(StarsilkTheme.textTertiary)
        }
        .sheet(isPresented: $showingModelInfo) {
            modelInfoSheet
        }
    }
    
    private var modelInfoSheet: some View {
        VStack(alignment: .leading, spacing: StarsilkTheme.spacingMD) {
            HStack {
                Text("XTTS v2 Model Info")
                    .font(StarsilkTheme.fontHeading)
                    .foregroundColor(StarsilkTheme.textPrimary)
                
                Spacer()
                
                Button {
                    showingModelInfo = false
                } label: {
                    Image(systemName: "xmark")
                }
                .buttonStyle(.plain)
            }
            
            Divider()
            
            VStack(alignment: .leading, spacing: StarsilkTheme.spacingSM) {
                infoRow("Model", "Coqui XTTS v2")
                infoRow("Size", "~1.8 GB")
                infoRow("License", "Coqui Public Model License")
                infoRow("Source", "huggingface.co/coqui/XTTS-v2")
                infoRow("Capabilities", "Voice cloning from 6-60 second samples")
                infoRow("Languages", "17+ including English, Spanish, French, German")
            }
            
            Divider()
            
            Text("This model runs locally on your Mac. No audio is sent to external servers.")
                .font(StarsilkTheme.fontCaption)
                .foregroundColor(StarsilkTheme.textSecondary)
            
            Spacer()
        }
        .padding(StarsilkTheme.spacingMD)
        .frame(width: 450, height: 400)
        .background(StarsilkTheme.surfaceElevated)
    }
    
    @ViewBuilder
    private func infoRow(_ label: String, _ value: String) -> some View {
        HStack {
            Text(label)
                .font(StarsilkTheme.fontCaption)
                .foregroundColor(StarsilkTheme.textTertiary)
                .frame(width: 100, alignment: .leading)
            
            Text(value)
                .font(StarsilkTheme.fontBody)
                .foregroundColor(StarsilkTheme.textPrimary)
        }
    }
    
    // MARK: - Performance Settings
    
    private var performanceSettings: some View {
        VStack(alignment: .leading, spacing: StarsilkTheme.spacingMD) {
            Toggle(isOn: $settings.useMPS) {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Use Metal Performance Shaders (MPS)")
                        .font(StarsilkTheme.fontBody)
                        .foregroundColor(StarsilkTheme.textPrimary)
                    
                    Text("GPU acceleration for faster inference. May use more memory.")
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.textSecondary)
                }
            }
            .toggleStyle(SwitchToggleStyle(tint: StarsilkTheme.primary))
            
            Divider()
                .background(StarsilkTheme.border)
            
            VStack(alignment: .leading, spacing: StarsilkTheme.spacingXS) {
                HStack {
                    Text("CPU Threads")
                        .font(StarsilkTheme.fontBody)
                        .foregroundColor(StarsilkTheme.textPrimary)
                    
                    Spacer()
                    
                    Text("\(settings.cpuThreads)")
                        .font(StarsilkTheme.fontMono)
                        .foregroundColor(StarsilkTheme.primary)
                }
                
                Slider(value: Binding(
                    get: { Double(settings.cpuThreads) },
                    set: { settings.cpuThreads = Int($0) }
                ), in: 1...8, step: 1)
                .tint(StarsilkTheme.primary)
                
                Text("Higher values may improve speed but increase CPU usage")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textTertiary)
            }
            
            Divider()
                .background(StarsilkTheme.border)
            
            VStack(alignment: .leading, spacing: StarsilkTheme.spacingXS) {
                HStack {
                    Text("Text Chunk Size")
                        .font(StarsilkTheme.fontBody)
                        .foregroundColor(StarsilkTheme.textPrimary)
                    
                    Spacer()
                    
                    Text("\(settings.chunkMaxChars) chars")
                        .font(StarsilkTheme.fontMono)
                        .foregroundColor(StarsilkTheme.primary)
                }
                
                Slider(value: Binding(
                    get: { Double(settings.chunkMaxChars) },
                    set: { settings.chunkMaxChars = Int($0) }
                ), in: 100...400, step: 50)
                .tint(StarsilkTheme.primary)
                
                Text("Smaller chunks use less memory but may have more stitching artifacts")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textTertiary)
            }
        }
    }
    
    // MARK: - Audio Settings
    
    private var audioSettings: some View {
        VStack(alignment: .leading, spacing: StarsilkTheme.spacingMD) {
            VStack(alignment: .leading, spacing: StarsilkTheme.spacingXS) {
                Text("Default Sample Rate")
                    .font(StarsilkTheme.fontBody)
                    .foregroundColor(StarsilkTheme.textPrimary)
                
                Picker("Sample Rate", selection: $settings.defaultSampleRate) {
                    Text("22,050 Hz").tag(22050)
                    Text("24,000 Hz").tag(24000)
                    Text("44,100 Hz").tag(44100)
                    Text("48,000 Hz").tag(48000)
                }
                .pickerStyle(.segmented)
            }
            
            Divider()
                .background(StarsilkTheme.border)
            
            Toggle(isOn: $settings.defaultWatermarkEnabled) {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Enable Audio Watermark by Default")
                        .font(StarsilkTheme.fontBody)
                        .foregroundColor(StarsilkTheme.textPrimary)
                    
                    Text("Adds an inaudible marker to exported audio for traceability")
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.textSecondary)
                }
            }
            .toggleStyle(SwitchToggleStyle(tint: StarsilkTheme.primary))
        }
    }
    
    // MARK: - Storage Settings
    
    private var storageSettings: some View {
        VStack(alignment: .leading, spacing: StarsilkTheme.spacingMD) {
            // Storage locations
            VStack(alignment: .leading, spacing: StarsilkTheme.spacingSM) {
                storageRow("Application Support", "~/Library/Application Support/DexSpeak")
                storageRow("Voice Samples", "~/Library/Application Support/DexSpeak/Voices")
                storageRow("Models", "~/Library/Application Support/DexSpeak/Models")
                storageRow("Cache", "~/Library/Application Support/DexSpeak/Cache")
            }
            
            Divider()
                .background(StarsilkTheme.border)
            
            // Cache management
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Cache Size")
                        .font(StarsilkTheme.fontBody)
                        .foregroundColor(StarsilkTheme.textPrimary)
                    
                    Text("Temporary audio files and embeddings")
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.textSecondary)
                }
                
                Spacer()
                
                Text("~150 MB")
                    .font(StarsilkTheme.fontMono)
                    .foregroundColor(StarsilkTheme.textPrimary)
                
                Button {
                    // Clear cache
                } label: {
                    Text("Clear")
                }
                .buttonStyle(StarsilkSecondaryButtonStyle())
            }
        }
    }
    
    @ViewBuilder
    private func storageRow(_ label: String, _ path: String) -> some View {
        HStack {
            Text(label)
                .font(StarsilkTheme.fontCaption)
                .foregroundColor(StarsilkTheme.textTertiary)
                .frame(width: 150, alignment: .leading)
            
            Text(path)
                .font(StarsilkTheme.fontMono)
                .foregroundColor(StarsilkTheme.textSecondary)
                .lineLimit(1)
            
            Spacer()
            
            Button {
                // Open in Finder
                if let url = URL(string: path.replacingOccurrences(of: "~", with: NSHomeDirectory())) {
                    NSWorkspace.shared.selectFile(nil, inFileViewerRootedAtPath: url.path)
                }
            } label: {
                Image(systemName: "folder")
            }
            .buttonStyle(.plain)
            .foregroundColor(StarsilkTheme.textTertiary)
        }
    }
    
    // MARK: - About Section
    
    private var aboutSection: some View {
        VStack(alignment: .leading, spacing: StarsilkTheme.spacingMD) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("DexSpeak")
                        .font(StarsilkTheme.fontHeading)
                        .foregroundColor(StarsilkTheme.textPrimary)
                    
                    Text("Version 1.0.0")
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.textSecondary)
                }
                
                Spacer()
                
                // Logo placeholder
                RoundedRectangle(cornerRadius: 12)
                    .fill(StarsilkTheme.primaryGradient)
                    .frame(width: 48, height: 48)
                    .overlay {
                        Image(systemName: "waveform")
                            .font(.system(size: 24))
                            .foregroundColor(StarsilkTheme.background)
                    }
            }
            
            Text("macOS Text-to-Speech with local voice cloning. Built with SwiftUI and Coqui TTS.")
                .font(StarsilkTheme.fontBody)
                .foregroundColor(StarsilkTheme.textSecondary)
            
            Divider()
                .background(StarsilkTheme.border)
            
            HStack {
                Button {
                    // Open GitHub
                } label: {
                    Label("GitHub", systemImage: "link")
                }
                .buttonStyle(StarsilkGhostButtonStyle())
                
                Button {
                    // Open docs
                } label: {
                    Label("Documentation", systemImage: "book")
                }
                .buttonStyle(StarsilkGhostButtonStyle())
                
                Button {
                    // Open ethics doc
                } label: {
                    Label("Ethics & Usage Policy", systemImage: "hand.raised")
                }
                .buttonStyle(StarsilkGhostButtonStyle())
            }
        }
    }
    
    // MARK: - Actions
    
    private func downloadModel() {
        isDownloadingModel = true
        
        // Simulate download progress
        Timer.scheduledTimer(withTimeInterval: 0.1, repeats: true) { timer in
            modelDownloadProgress += 0.01
            if modelDownloadProgress >= 1.0 {
                timer.invalidate()
                isDownloadingModel = false
                modelDownloadProgress = 0
            }
        }
    }
}


#Preview {
    SettingsView()
        .environmentObject(AppState())
        .environmentObject(BackendService())
        .frame(width: 800, height: 900)
}
