import SwiftUI

/// Voice Library view for managing system and custom voices
struct VoiceLibraryView: View {
    @EnvironmentObject var appState: AppState
    @EnvironmentObject var backendService: BackendService
    
    @State private var showAddVoiceSheet = false
    @State private var searchText = ""
    @State private var selectedFilter: VoiceFilter = .all
    
    enum VoiceFilter: String, CaseIterable {
        case all = "All"
        case system = "System"
        case custom = "Custom"
    }
    
    var filteredVoices: [VoiceProfile] {
        appState.voices.filter { voice in
            let matchesSearch = searchText.isEmpty || 
                voice.name.localizedCaseInsensitiveContains(searchText)
            
            let matchesFilter: Bool
            switch selectedFilter {
            case .all:
                matchesFilter = true
            case .system:
                matchesFilter = voice.type == .system
            case .custom:
                matchesFilter = voice.type == .custom
            }
            
            return matchesSearch && matchesFilter
        }
    }
    
    var body: some View {
        VStack(spacing: 0) {
            // Header
            header
            
            Divider()
                .background(StarsilkTheme.border)
            
            // Content
            if appState.voices.isEmpty {
                emptyState
            } else {
                voiceGrid
            }
        }
        .background(StarsilkTheme.background)
        .sheet(isPresented: $showAddVoiceSheet) {
            AddVoiceSheet()
                .environmentObject(appState)
                .environmentObject(backendService)
        }
        .task {
            await loadVoices()
        }
    }
    
    private var header: some View {
        HStack(spacing: StarsilkTheme.spacingMD) {
            Text("Voice Library")
                .font(StarsilkTheme.fontHeading)
                .foregroundColor(StarsilkTheme.textPrimary)
            
            Spacer()
            
            // Filter picker
            Picker("Filter", selection: $selectedFilter) {
                ForEach(VoiceFilter.allCases, id: \.self) { filter in
                    Text(filter.rawValue).tag(filter)
                }
            }
            .pickerStyle(.segmented)
            .frame(width: 200)
            
            // Search
            HStack {
                Image(systemName: "magnifyingglass")
                    .foregroundColor(StarsilkTheme.textTertiary)
                
                TextField("Search voices...", text: $searchText)
                    .textFieldStyle(.plain)
                    .foregroundColor(StarsilkTheme.textPrimary)
            }
            .padding(StarsilkTheme.spacingSM)
            .background(StarsilkTheme.surface)
            .cornerRadius(StarsilkTheme.radiusSM)
            .frame(width: 200)
            
            // Add button
            Button {
                showAddVoiceSheet = true
            } label: {
                Label("Add Voice", systemImage: "plus")
            }
            .buttonStyle(StarsilkPrimaryButtonStyle())
        }
        .padding(StarsilkTheme.spacingMD)
    }
    
    private var emptyState: some View {
        VStack(spacing: StarsilkTheme.spacingLG) {
            Image(systemName: "waveform.circle")
                .font(.system(size: 64))
                .foregroundColor(StarsilkTheme.textTertiary)
            
            VStack(spacing: StarsilkTheme.spacingSM) {
                Text("No Voices Yet")
                    .font(StarsilkTheme.fontHeading)
                    .foregroundColor(StarsilkTheme.textPrimary)
                
                Text("Add system voices or create custom voices from audio samples")
                    .font(StarsilkTheme.fontBody)
                    .foregroundColor(StarsilkTheme.textSecondary)
                    .multilineTextAlignment(.center)
            }
            
            Button {
                showAddVoiceSheet = true
            } label: {
                Label("Add Your First Voice", systemImage: "plus")
            }
            .buttonStyle(StarsilkPrimaryButtonStyle())
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
    
    private var voiceGrid: some View {
        ScrollView {
            LazyVGrid(
                columns: [
                    GridItem(.adaptive(minimum: 280, maximum: 360), spacing: StarsilkTheme.spacingMD)
                ],
                spacing: StarsilkTheme.spacingMD
            ) {
                ForEach(filteredVoices, id: \.id) { voice in
                    VoiceCard(voice: voice)
                }
            }
            .padding(StarsilkTheme.spacingMD)
        }
    }
    
    private func loadVoices() async {
        do {
            let voices = try await backendService.listVoices()
            await MainActor.run {
                appState.voices = voices
            }
        } catch {
            print("Failed to load voices: \(error)")
            // Add some default system voices for demo
            await MainActor.run {
                appState.voices = [
                    VoiceProfile(
                        id: "system-samantha",
                        name: "Samantha",
                        type: .system,
                        provider: "system",
                        createdAt: Date(),
                        description: "Default macOS voice",
                        consentConfirmed: true
                    ),
                    VoiceProfile(
                        id: "system-alex",
                        name: "Alex",
                        type: .system,
                        provider: "system",
                        createdAt: Date(),
                        description: "Enhanced macOS voice",
                        consentConfirmed: true
                    )
                ]
            }
        }
    }
}


// MARK: - Voice Card

struct VoiceCard: View {
    let voice: VoiceProfile
    @State private var isHovered = false
    @State private var isPlaying = false
    
    var body: some View {
        VStack(alignment: .leading, spacing: StarsilkTheme.spacingSM) {
            // Header
            HStack {
                // Voice type icon
                ZStack {
                    Circle()
                        .fill(voiceTypeColor.opacity(0.2))
                        .frame(width: 40, height: 40)
                    
                    Image(systemName: voiceTypeIcon)
                        .font(.system(size: 18))
                        .foregroundColor(voiceTypeColor)
                }
                
                VStack(alignment: .leading, spacing: 2) {
                    Text(voice.name)
                        .font(StarsilkTheme.fontSubheading)
                        .foregroundColor(StarsilkTheme.textPrimary)
                    
                    Text(voice.type.rawValue.capitalized)
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.textTertiary)
                }
                
                Spacer()
                
                // Quality score (for custom voices)
                if let score = voice.qualityScore {
                    QualityBadge(score: score)
                }
            }
            
            // Description
            if let description = voice.description {
                Text(description)
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textSecondary)
                    .lineLimit(2)
            }
            
            // Sample info (for custom voices)
            if let duration = voice.sampleDurationSeconds {
                HStack(spacing: StarsilkTheme.spacingXS) {
                    Image(systemName: "clock")
                        .font(.caption2)
                    Text("\(Int(duration))s sample")
                }
                .font(StarsilkTheme.fontCaption)
                .foregroundColor(StarsilkTheme.textTertiary)
            }
            
            Divider()
                .background(StarsilkTheme.border)
            
            // Actions
            HStack(spacing: StarsilkTheme.spacingSM) {
                Button {
                    isPlaying.toggle()
                } label: {
                    Image(systemName: isPlaying ? "stop.fill" : "play.fill")
                        .foregroundColor(StarsilkTheme.primary)
                }
                .buttonStyle(.plain)
                
                Text("Preview")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textSecondary)
                
                Spacer()
                
                if voice.type == .custom {
                    Button {
                        // Delete voice
                    } label: {
                        Image(systemName: "trash")
                            .foregroundColor(StarsilkTheme.error)
                    }
                    .buttonStyle(.plain)
                }
                
                Button {
                    // Select voice
                } label: {
                    Text("Select")
                        .font(StarsilkTheme.fontCaption)
                }
                .buttonStyle(StarsilkGhostButtonStyle())
            }
        }
        .padding(StarsilkTheme.spacingMD)
        .background(StarsilkTheme.surface)
        .cornerRadius(StarsilkTheme.radiusMD)
        .overlay(
            RoundedRectangle(cornerRadius: StarsilkTheme.radiusMD)
                .stroke(
                    isHovered ? StarsilkTheme.borderFocused : StarsilkTheme.border,
                    lineWidth: 1
                )
        )
        .shadow(
            color: isHovered ? StarsilkTheme.glowPrimary.opacity(0.3) : .clear,
            radius: 10
        )
        .onHover { hovering in
            withAnimation(.easeInOut(duration: 0.2)) {
                isHovered = hovering
            }
        }
    }
    
    private var voiceTypeIcon: String {
        switch voice.type {
        case .system: return "desktopcomputer"
        case .custom: return "person.wave.2"
        case .cloud: return "cloud"
        }
    }
    
    private var voiceTypeColor: Color {
        switch voice.type {
        case .system: return StarsilkTheme.primary
        case .custom: return StarsilkTheme.secondary
        case .cloud: return StarsilkTheme.warning
        }
    }
}


struct QualityBadge: View {
    let score: Double
    
    var body: some View {
        HStack(spacing: 4) {
            Image(systemName: qualityIcon)
                .font(.caption2)
            Text(qualityLabel)
                .font(StarsilkTheme.fontCaption)
        }
        .foregroundColor(qualityColor)
        .padding(.horizontal, 8)
        .padding(.vertical, 4)
        .background(qualityColor.opacity(0.15))
        .cornerRadius(StarsilkTheme.radiusSM)
    }
    
    private var qualityIcon: String {
        if score >= 0.8 { return "star.fill" }
        if score >= 0.6 { return "star.leadinghalf.filled" }
        return "star"
    }
    
    private var qualityLabel: String {
        if score >= 0.8 { return "Excellent" }
        if score >= 0.6 { return "Good" }
        if score >= 0.4 { return "Fair" }
        return "Low"
    }
    
    private var qualityColor: Color {
        if score >= 0.8 { return StarsilkTheme.success }
        if score >= 0.6 { return StarsilkTheme.primary }
        if score >= 0.4 { return StarsilkTheme.warning }
        return StarsilkTheme.error
    }
}


// MARK: - Add Voice Sheet

struct AddVoiceSheet: View {
    @Environment(\.dismiss) private var dismiss
    @EnvironmentObject var appState: AppState
    @EnvironmentObject var backendService: BackendService
    
    @State private var selectedTab = 0
    @State private var voiceName = ""
    @State private var selectedSystemVoice: String?
    @State private var consentConfirmed = false
    @State private var showConsentWarning = false
    
    @StateObject private var recorder = AudioRecorder()
    
    var body: some View {
        VStack(spacing: 0) {
            // Header
            HStack {
                Text("Add Voice")
                    .font(StarsilkTheme.fontHeading)
                    .foregroundColor(StarsilkTheme.textPrimary)
                
                Spacer()
                
                Button {
                    dismiss()
                } label: {
                    Image(systemName: "xmark")
                        .foregroundColor(StarsilkTheme.textSecondary)
                }
                .buttonStyle(.plain)
            }
            .padding(StarsilkTheme.spacingMD)
            
            Divider()
                .background(StarsilkTheme.border)
            
            // Tabs
            Picker("Voice Type", selection: $selectedTab) {
                Text("System Voice").tag(0)
                Text("Custom Voice").tag(1)
            }
            .pickerStyle(.segmented)
            .padding(StarsilkTheme.spacingMD)
            
            // Content
            Group {
                if selectedTab == 0 {
                    systemVoiceContent
                } else {
                    customVoiceContent
                }
            }
            .frame(maxHeight: .infinity)
            
            Divider()
                .background(StarsilkTheme.border)
            
            // Footer
            HStack {
                Button("Cancel") {
                    dismiss()
                }
                .buttonStyle(StarsilkSecondaryButtonStyle())
                
                Spacer()
                
                Button("Add Voice") {
                    addVoice()
                }
                .buttonStyle(StarsilkPrimaryButtonStyle())
                .disabled(!canAddVoice)
            }
            .padding(StarsilkTheme.spacingMD)
        }
        .frame(width: 500, height: 600)
        .background(StarsilkTheme.surfaceElevated)
    }
    
    private var systemVoiceContent: some View {
        VStack(alignment: .leading, spacing: StarsilkTheme.spacingMD) {
            Text("Select a macOS system voice")
                .font(StarsilkTheme.fontBody)
                .foregroundColor(StarsilkTheme.textSecondary)
            
            // List of system voices
            ScrollView {
                VStack(spacing: StarsilkTheme.spacingSM) {
                    ForEach(["Samantha", "Alex", "Victoria", "Daniel", "Karen", "Moira"], id: \.self) { voice in
                        Button {
                            selectedSystemVoice = voice
                        } label: {
                            HStack {
                                Image(systemName: selectedSystemVoice == voice ? "checkmark.circle.fill" : "circle")
                                    .foregroundColor(selectedSystemVoice == voice ? StarsilkTheme.primary : StarsilkTheme.textTertiary)
                                
                                Text(voice)
                                    .foregroundColor(StarsilkTheme.textPrimary)
                                
                                Spacer()
                                
                                Button {
                                    // Preview voice
                                } label: {
                                    Image(systemName: "play.circle")
                                        .foregroundColor(StarsilkTheme.primary)
                                }
                                .buttonStyle(.plain)
                            }
                            .padding(StarsilkTheme.spacingSM)
                            .background(
                                selectedSystemVoice == voice ? StarsilkTheme.primary.opacity(0.1) : Color.clear
                            )
                            .cornerRadius(StarsilkTheme.radiusSM)
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
            
            Spacer()
        }
        .padding(StarsilkTheme.spacingMD)
    }
    
    private var customVoiceContent: some View {
        VStack(alignment: .leading, spacing: StarsilkTheme.spacingMD) {
            // Name input
            VStack(alignment: .leading, spacing: StarsilkTheme.spacingXS) {
                Text("Voice Name")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textTertiary)
                
                TextField("Enter a name for this voice", text: $voiceName)
                    .textFieldStyle(StarsilkTextFieldStyle())
            }
            
            // Recording section
            VStack(alignment: .leading, spacing: StarsilkTheme.spacingSM) {
                Text("Voice Sample")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textTertiary)
                
                Text("Record or import an audio sample (6-60 seconds recommended)")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textSecondary)
                
                // Recorder
                VStack(spacing: StarsilkTheme.spacingMD) {
                    // Level meter
                    GeometryReader { geometry in
                        ZStack(alignment: .leading) {
                            RoundedRectangle(cornerRadius: 2)
                                .fill(StarsilkTheme.surface)
                            
                            RoundedRectangle(cornerRadius: 2)
                                .fill(recorder.isRecording ? StarsilkTheme.error : StarsilkTheme.primary)
                                .frame(width: geometry.size.width * CGFloat(recorder.audioLevel))
                        }
                    }
                    .frame(height: 8)
                    
                    // Time and controls
                    HStack {
                        Text(recorder.formattedTime)
                            .font(StarsilkTheme.fontMono)
                            .foregroundColor(StarsilkTheme.textPrimary)
                        
                        Spacer()
                        
                        if recorder.isRecording {
                            Button {
                                _ = recorder.stopRecording()
                            } label: {
                                Label("Stop", systemImage: "stop.fill")
                            }
                            .buttonStyle(StarsilkSecondaryButtonStyle())
                        } else {
                            Button {
                                try? recorder.startRecording()
                            } label: {
                                Label("Record", systemImage: "mic.fill")
                            }
                            .buttonStyle(StarsilkPrimaryButtonStyle())
                            
                            Button {
                                // Import file
                            } label: {
                                Label("Import", systemImage: "folder")
                            }
                            .buttonStyle(StarsilkSecondaryButtonStyle())
                        }
                    }
                }
                .starsilkCard()
            }
            
            Spacer()
            
            // Consent checkbox
            VStack(alignment: .leading, spacing: StarsilkTheme.spacingSM) {
                Toggle(isOn: $consentConfirmed) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("I confirm that I own or have permission to use this voice sample")
                            .font(StarsilkTheme.fontBody)
                            .foregroundColor(StarsilkTheme.textPrimary)
                        
                        Text("Voice cloning without consent is unethical and may be illegal")
                            .font(StarsilkTheme.fontCaption)
                            .foregroundColor(StarsilkTheme.textTertiary)
                    }
                }
                .toggleStyle(SwitchToggleStyle(tint: StarsilkTheme.primary))
            }
            .padding()
            .background(StarsilkTheme.surface)
            .cornerRadius(StarsilkTheme.radiusSM)
            .overlay(
                RoundedRectangle(cornerRadius: StarsilkTheme.radiusSM)
                    .stroke(consentConfirmed ? StarsilkTheme.success : StarsilkTheme.warning, lineWidth: 1)
            )
        }
        .padding(StarsilkTheme.spacingMD)
    }
    
    private var canAddVoice: Bool {
        if selectedTab == 0 {
            return selectedSystemVoice != nil
        } else {
            return !voiceName.isEmpty && consentConfirmed && recorder.recordingURL != nil
        }
    }
    
    private func addVoice() {
        if selectedTab == 0, let systemVoice = selectedSystemVoice {
            // Add system voice
            let voice = VoiceProfile(
                id: "system-\(systemVoice.lowercased())",
                name: systemVoice,
                type: .system,
                provider: "system",
                createdAt: Date(),
                description: "macOS system voice",
                consentConfirmed: true
            )
            appState.voices.append(voice)
            dismiss()
        } else if selectedTab == 1 {
            // Add custom voice via backend
            Task {
                // TODO: Upload to backend
                dismiss()
            }
        }
    }
}


#Preview {
    VoiceLibraryView()
        .environmentObject(AppState())
        .environmentObject(BackendService())
        .frame(width: 900, height: 600)
        .background(StarsilkTheme.background)
}
