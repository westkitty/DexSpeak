import SwiftUI

/// TTS Studio view for editing text and generating speech
struct StudioView: View {
    @EnvironmentObject var appState: AppState
    @EnvironmentObject var backendService: BackendService
    
    @State private var text = ""
    @State private var selectedBlockId: String?
    @StateObject private var audioPlayer = AudioPlayer()
    
    var body: some View {
        VStack(spacing: 0) {
            // Toolbar
            toolbar
            
            Divider()
                .background(StarsilkTheme.border)
            
            // Main content
            HSplitView {
                // Text editor
                textEditorSection
                    .frame(minWidth: 400)
                
                // Timeline / preview
                timelineSection
                    .frame(minWidth: 300)
            }
            
            Divider()
                .background(StarsilkTheme.border)
            
            // Playback bar
            playbackBar
        }
        .background(StarsilkTheme.background)
    }
    
    // MARK: - Toolbar
    
    private var toolbar: some View {
        HStack(spacing: StarsilkTheme.spacingMD) {
            // Project name
            if let project = appState.currentProject {
                HStack(spacing: StarsilkTheme.spacingSM) {
                    Image(systemName: "doc.text")
                        .foregroundColor(StarsilkTheme.textTertiary)
                    
                    Text(project.name)
                        .font(StarsilkTheme.fontSubheading)
                        .foregroundColor(StarsilkTheme.textPrimary)
                }
            }
            
            Spacer()
            
            // Quick actions
            HStack(spacing: StarsilkTheme.spacingSM) {
                Button {
                    // Add scene
                } label: {
                    Label("Add Scene", systemImage: "plus.rectangle")
                }
                .buttonStyle(StarsilkGhostButtonStyle())
                
                Divider()
                    .frame(height: 20)
                
                Button {
                    // Preview
                    Task {
                        await previewText()
                    }
                } label: {
                    Label("Preview", systemImage: "play")
                }
                .buttonStyle(StarsilkGhostButtonStyle())
                .disabled(text.isEmpty || appState.selectedVoice == nil)
                
                Button {
                    // Render all
                    enqueueRender()
                } label: {
                    Label("Render", systemImage: "waveform")
                }
                .buttonStyle(StarsilkPrimaryButtonStyle())
                .disabled(text.isEmpty || appState.selectedVoice == nil)
            }
        }
        .padding(StarsilkTheme.spacingMD)
    }
    
    // MARK: - Text Editor
    
    private var textEditorSection: some View {
        VStack(alignment: .leading, spacing: 0) {
            // Section header
            HStack {
                Text("Text Editor")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textTertiary)
                
                Spacer()
                
                // Word count
                Text("\(wordCount) words")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textTertiary)
            }
            .padding(.horizontal, StarsilkTheme.spacingMD)
            .padding(.vertical, StarsilkTheme.spacingSM)
            
            // Editor
            TextEditor(text: $text)
                .font(StarsilkTheme.fontBody)
                .foregroundColor(StarsilkTheme.textPrimary)
                .scrollContentBackground(.hidden)
                .background(StarsilkTheme.surface)
                .padding(StarsilkTheme.spacingSM)
            
            // Tag help
            tagHelpBar
        }
        .background(StarsilkTheme.surface.opacity(0.5))
    }
    
    private var tagHelpBar: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: StarsilkTheme.spacingSM) {
                Text("Tags:")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textTertiary)
                
                ForEach(availableTags, id: \.0) { tag, description in
                    Button {
                        insertTag(tag)
                    } label: {
                        Text(tag)
                            .font(StarsilkTheme.fontMono)
                            .foregroundColor(StarsilkTheme.primary)
                    }
                    .buttonStyle(.plain)
                    .help(description)
                }
            }
            .padding(.horizontal, StarsilkTheme.spacingMD)
            .padding(.vertical, StarsilkTheme.spacingSM)
        }
        .background(StarsilkTheme.background)
    }
    
    private var availableTags: [(String, String)] {
        [
            ("[pause=500]", "Insert a pause (milliseconds)"),
            ("[rate=1.2]", "Adjust speech rate (0.5-2.0)"),
            ("[pitch=+2]", "Adjust pitch (semitones)"),
        ]
    }
    
    private func insertTag(_ tag: String) {
        text += " \(tag) "
    }
    
    private var wordCount: Int {
        text.split(whereSeparator: \.isWhitespace).count
    }
    
    // MARK: - Timeline
    
    private var timelineSection: some View {
        VStack(alignment: .leading, spacing: 0) {
            // Section header
            HStack {
                Text("Timeline")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textTertiary)
                
                Spacer()
            }
            .padding(.horizontal, StarsilkTheme.spacingMD)
            .padding(.vertical, StarsilkTheme.spacingSM)
            
            // Blocks
            if let project = appState.currentProject {
                ScrollView {
                    VStack(spacing: StarsilkTheme.spacingSM) {
                        ForEach(project.scenes.flatMap(\.blocks), id: \.id) { block in
                            TimelineBlockView(
                                block: block,
                                isSelected: block.id == selectedBlockId
                            ) {
                                selectedBlockId = block.id
                            }
                        }
                        
                        if project.scenes.isEmpty {
                            VStack(spacing: StarsilkTheme.spacingSM) {
                                Image(systemName: "waveform.path")
                                    .font(.system(size: 32))
                                    .foregroundColor(StarsilkTheme.textTertiary)
                                
                                Text("No blocks yet")
                                    .font(StarsilkTheme.fontCaption)
                                    .foregroundColor(StarsilkTheme.textTertiary)
                                
                                Text("Enter text and click Render")
                                    .font(StarsilkTheme.fontCaption)
                                    .foregroundColor(StarsilkTheme.textTertiary)
                            }
                            .frame(maxWidth: .infinity)
                            .padding(StarsilkTheme.spacingXL)
                        }
                    }
                    .padding(StarsilkTheme.spacingMD)
                }
            }
            
            Spacer()
        }
        .background(StarsilkTheme.background)
    }
    
    // MARK: - Playback Bar
    
    private var playbackBar: some View {
        HStack(spacing: StarsilkTheme.spacingMD) {
            // Transport controls
            HStack(spacing: StarsilkTheme.spacingSM) {
                Button {
                    audioPlayer.seekBackward()
                } label: {
                    Image(systemName: "gobackward.5")
                }
                .buttonStyle(StarsilkGhostButtonStyle())
                
                Button {
                    audioPlayer.toggle()
                } label: {
                    Image(systemName: audioPlayer.isPlaying ? "pause.fill" : "play.fill")
                        .font(.system(size: 20))
                }
                .buttonStyle(StarsilkGhostButtonStyle())
                
                Button {
                    audioPlayer.seekForward()
                } label: {
                    Image(systemName: "goforward.5")
                }
                .buttonStyle(StarsilkGhostButtonStyle())
                
                Button {
                    audioPlayer.stop()
                } label: {
                    Image(systemName: "stop.fill")
                }
                .buttonStyle(StarsilkGhostButtonStyle())
            }
            
            // Time display
            Text(audioPlayer.formattedCurrentTime)
                .font(StarsilkTheme.fontMono)
                .foregroundColor(StarsilkTheme.textPrimary)
                .frame(width: 50, alignment: .trailing)
            
            // Progress bar
            StarsilkProgressBar(progress: audioPlayer.progress)
            
            Text(audioPlayer.formattedDuration)
                .font(StarsilkTheme.fontMono)
                .foregroundColor(StarsilkTheme.textSecondary)
                .frame(width: 50, alignment: .leading)
            
            Spacer()
            
            // Volume
            HStack(spacing: StarsilkTheme.spacingXS) {
                Image(systemName: "speaker.wave.2")
                    .foregroundColor(StarsilkTheme.textTertiary)
                
                Slider(value: .constant(0.8), in: 0...1)
                    .tint(StarsilkTheme.primary)
                    .frame(width: 80)
            }
        }
        .padding(StarsilkTheme.spacingMD)
        .background(StarsilkTheme.surface)
    }
    
    // MARK: - Actions
    
    private func previewText() async {
        guard let voice = appState.selectedVoice else { return }
        
        do {
            let previewText = String(text.prefix(100))
            let audioURL = try await backendService.synthesizeSystemVoice(
                text: previewText,
                voiceId: voice.id
            )
            try await audioPlayer.load(url: audioURL)
            audioPlayer.play()
        } catch {
            print("Preview failed: \(error)")
        }
    }
    
    private func enqueueRender() {
        guard let voice = appState.selectedVoice else { return }
        
        Task {
            do {
                let response = try await backendService.enqueueTTS(
                    text: text,
                    voiceId: voice.id,
                    parameters: SpeechParameters()
                )
                print("Enqueued job: \(response.job_id)")
            } catch {
                print("Enqueue failed: \(error)")
            }
        }
    }
}


// MARK: - Timeline Block

struct TimelineBlockView: View {
    let block: TextBlock
    let isSelected: Bool
    let onSelect: () -> Void
    
    var body: some View {
        Button(action: onSelect) {
            HStack(spacing: StarsilkTheme.spacingSM) {
                // Status indicator
                Circle()
                    .fill(statusColor)
                    .frame(width: 8, height: 8)
                
                // Waveform placeholder
                RoundedRectangle(cornerRadius: 2)
                    .fill(StarsilkTheme.primary.opacity(0.3))
                    .frame(width: 60, height: 24)
                    .overlay {
                        // Fake waveform
                        HStack(spacing: 1) {
                            ForEach(0..<12, id: \.self) { i in
                                RoundedRectangle(cornerRadius: 1)
                                    .fill(StarsilkTheme.primary)
                                    .frame(width: 3, height: CGFloat.random(in: 4...20))
                            }
                        }
                    }
                
                // Text preview
                VStack(alignment: .leading, spacing: 2) {
                    Text(block.text.prefix(50) + (block.text.count > 50 ? "..." : ""))
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.textPrimary)
                        .lineLimit(1)
                    
                    Text(block.status.rawValue)
                        .font(.system(size: 10))
                        .foregroundColor(StarsilkTheme.textTertiary)
                }
                
                Spacer()
                
                // Duration
                if block.renderedAudioURL != nil {
                    Text("0:12")
                        .font(StarsilkTheme.fontMono)
                        .foregroundColor(StarsilkTheme.textTertiary)
                }
            }
            .padding(StarsilkTheme.spacingSM)
            .background(isSelected ? StarsilkTheme.primary.opacity(0.1) : StarsilkTheme.surface)
            .cornerRadius(StarsilkTheme.radiusSM)
            .overlay(
                RoundedRectangle(cornerRadius: StarsilkTheme.radiusSM)
                    .stroke(
                        isSelected ? StarsilkTheme.primary : StarsilkTheme.border,
                        lineWidth: 1
                    )
            )
        }
        .buttonStyle(.plain)
    }
    
    private var statusColor: Color {
        switch block.status {
        case .notRendered: return StarsilkTheme.textTertiary
        case .queued: return StarsilkTheme.warning
        case .rendering: return StarsilkTheme.primary
        case .completed: return StarsilkTheme.success
        case .failed: return StarsilkTheme.error
        }
    }
}


#Preview {
    StudioView()
        .environmentObject(AppState())
        .environmentObject(BackendService())
        .frame(width: 1000, height: 700)
}
