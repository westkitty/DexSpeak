import SwiftUI

/// TTS Studio view for editing text and generating speech
struct StudioView: View {
    @EnvironmentObject var appState: AppState
    @EnvironmentObject var backendService: BackendService
    
    @State private var text = ""
    @State private var selectedBlockId: String?
    @State private var jobPollingTimer: Timer?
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
        .onAppear {
            backendService.refreshModelStatus()
            startJobPolling()
        }
        .onDisappear {
            stopJobPolling()
        }
    }
    
    // MARK: - Toolbar
    
    private var toolbar: some View {
        VStack(spacing: StarsilkTheme.spacingXS) {
            HStack(spacing: StarsilkTheme.spacingMD) {
                // Project name
                if appState.currentProject != nil {
                    HStack(spacing: StarsilkTheme.spacingSM) {
                        Image(systemName: "doc.text")
                            .foregroundColor(StarsilkTheme.textTertiary)
                        
                        TextField("Project Name", text: Binding(
                            get: { appState.currentProject?.name ?? "" },
                            set: { newValue in
                                appState.currentProject?.name = newValue
                                // Also update in projects list
                                if let index = appState.projects.firstIndex(where: { $0.id == appState.currentProject?.id }) {
                                    appState.projects[index].name = newValue
                                }
                            }
                        ))
                        .textFieldStyle(.plain)
                        .font(StarsilkTheme.fontSubheading)
                        .foregroundColor(StarsilkTheme.textPrimary)
                        .frame(minWidth: 200)
                    }
                }
                
                Spacer()
                
                // Quick actions
                HStack(spacing: StarsilkTheme.spacingSM) {
                    Button {
                        addScene()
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
                    .disabled(!isPreviewEnabled)
                    .help(previewHelpText)
                    
                    Button {
                        // Render all
                        enqueueRender()
                    } label: {
                        Label("Render", systemImage: "waveform")
                    }
                    .buttonStyle(StarsilkPrimaryButtonStyle())
                    .disabled(!isRenderEnabled)
                    .help(renderHelpText)
                    
                    Divider()
                        .frame(height: 20)
                    
                    Button {
                        openOutputDirectory()
                    } label: {
                        Image(systemName: "folder")
                    }
                    .buttonStyle(StarsilkGhostButtonStyle())
                    .help("Open Output Directory")
                }
            }
            
            if !isRenderEnabled {
                HStack {
                    Spacer()
                    Text(renderStatusLine)
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.textTertiary)
                }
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
                                isSelected: block.id == selectedBlockId,
                                onSelect: {
                                    selectedBlockId = block.id
                                },
                                onPlay: {
                                    playBlock(block)
                                },
                                onShowInFinder: {
                                    showBlockInFinder(block)
                                },
                                onSaveAs: {
                                    saveAsBlock(block)
                                }
                            )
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
            // For system voices, keep legacy path or use /render
            if voice.provider == "system" {
                let audioURL = try await backendService.synthesizeSystemVoice(
                    text: text,
                    voiceId: voice.id
                )
                try await audioPlayer.load(url: audioURL)
                audioPlayer.play()
            } else {
                // For Sopro/XTTS, use unified /render with preview mode
                // Note: Real-time streaming would require AVPlayer, 
                // but for now we'll do a quick fetch-and-play.
                let response = try await backendService.enqueueTTS(
                    text: text,
                    voiceId: voice.id,
                    parameters: SpeechParameters(),
                    mode: "preview_stream" // This will return a file if not actually streaming PCM
                )
                
                // Wait for the preview job (it's synchronous on backend for short text)
                // Actually, our /render returns a job_id. We need to fetch the audio.
                let audioURL = backendService.baseURL.appendingPathComponent("tts/audio/\(response.jobId)")
                try await audioPlayer.load(url: audioURL)
                audioPlayer.play()
            }
        } catch {
            print("Preview failed: \(error)")
        }
    }
    
    private func enqueueRender() {
        guard let voice = appState.selectedVoice, !text.isEmpty else { return }
        
        Task {
            do {
                // 1. Enqueue with backend
                let response = try await backendService.enqueueTTS(
                    text: text,
                    voiceId: voice.id,
                    parameters: SpeechParameters()
                )
                
                // 2. Create block and update project state
                let newBlock = TextBlock(
                    id: response.jobId,
                    text: text,
                    voiceId: voice.id,
                    status: .queued
                )
                
                await MainActor.run {
                    if appState.currentProject?.scenes.isEmpty ?? true {
                        let firstScene = ProjectScene(name: "Initial Scene", blocks: [newBlock])
                        appState.currentProject?.scenes.append(firstScene)
                    } else {
                        appState.currentProject?.scenes[0].blocks.append(newBlock)
                    }
                    self.text = "" // Clear editor after render
                }
                
                print("Enqueued job: \(response.jobId)")
            } catch {
                print("Enqueue failed: \(error)")
            }
        }
    }
    
    private func addScene() {
        let sceneName = "Scene \( (appState.currentProject?.scenes.count ?? 0) + 1)"
        let newScene = ProjectScene(name: sceneName)
        appState.currentProject?.scenes.append(newScene)
    }
    
    // MARK: - Job Polling
    
    private func startJobPolling() {
        jobPollingTimer?.invalidate()
        jobPollingTimer = Timer.scheduledTimer(withTimeInterval: 2.0, repeats: true) { _ in
            Task {
                await checkJobStatus()
            }
        }
    }
    
    private func stopJobPolling() {
        jobPollingTimer?.invalidate()
        jobPollingTimer = nil
    }
    
    private func checkJobStatus() async {
        guard let project = appState.currentProject else { return }
        
        // Get all blocks that are queued or rendering
        let pendingBlocks = project.scenes.flatMap { $0.blocks }.filter {
            $0.status == .queued || $0.status == .rendering
        }
        
        guard !pendingBlocks.isEmpty else { return }
        
        do {
            let queueStatus = try await backendService.getQueueStatus()
            
            await MainActor.run {
                // Update each block based on backend job status
                for job in queueStatus.jobs {
                    updateBlock(jobId: job.id, status: job.status, outputPath: job.outputPath)
                }
            }
        } catch {
            print("Failed to check job status: \(error)")
        }
    }
    
    private func updateBlock(jobId: String, status: TTSJob.JobStatus, outputPath: String?) {
        guard var project = appState.currentProject else { return }
        
        for (sceneIndex, scene) in project.scenes.enumerated() {
            for (blockIndex, block) in scene.blocks.enumerated() {
                if block.id == jobId {
                    var updatedBlock = block
                    
                    // Update status
                    switch status {
                    case .pending:
                        updatedBlock.status = .queued
                    case .processing:
                        updatedBlock.status = .rendering
                    case .completed:
                        updatedBlock.status = .completed
                        if let path = outputPath {
                            updatedBlock.renderedAudioURL = URL(fileURLWithPath: path)
                            print("Block \(jobId) completed: \(path)")
                        }
                    case .failed:
                        updatedBlock.status = .failed
                    case .cancelled:
                        updatedBlock.status = .failed
                    }
                    
                    // Update in project
                    project.scenes[sceneIndex].blocks[blockIndex] = updatedBlock
                    appState.currentProject = project
                    
                    // Also update in projects list
                    if let projectIndex = appState.projects.firstIndex(where: { $0.id == project.id }) {
                        appState.projects[projectIndex] = project
                    }
                }
            }
        }
    }
    
    private func playBlock(_ block: TextBlock) {
        guard let url = block.renderedAudioURL else { return }
        Task {
            do {
                try await audioPlayer.load(url: url)
                audioPlayer.play()
            } catch {
                print("Failed to play block: \(error)")
            }
        }
    }
    
    private func showBlockInFinder(_ block: TextBlock) {
        guard let url = block.renderedAudioURL else { return }
        NSWorkspace.shared.activateFileViewerSelecting([url])
    }
    
    private func saveAsBlock(_ block: TextBlock) {
        guard let sourceURL = block.renderedAudioURL else { return }
        
        let panel = NSSavePanel()
        panel.allowedContentTypes = [.wav]
        panel.nameFieldStringValue = sourceURL.lastPathComponent
        
        if panel.runModal() == .OK, let destinationURL = panel.url {
            try? FileManager.default.copyItem(at: sourceURL, to: destinationURL)
        }
    }
    
    private func openOutputDirectory() {
        let appSupport = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first!
        let outputDir = appSupport.appendingPathComponent("DexSpeak/Renders")
        
        // Ensure directory exists so it opens correctly
        try? FileManager.default.createDirectory(at: outputDir, withIntermediateDirectories: true)
        
        NSWorkspace.shared.open(outputDir)
    }

    private var isPreviewEnabled: Bool {
        !text.isEmpty && appState.selectedVoice != nil && backendService.isConnected
    }

    private var isRenderEnabled: Bool {
        guard !text.isEmpty, let voice = appState.selectedVoice, backendService.isConnected else {
            return false
        }

        if voice.provider == "xtts" {
            return backendService.modelStatus?.downloaded == true
        }
        
        return true // Sopro and System are always "enabled" if connected
    }

    private var previewHelpText: String {
        if isPreviewEnabled {
            return "Preview the current text with the selected voice."
        }

        return "Preview disabled: add text, select a voice, and ensure the backend is connected."
    }

    private var renderHelpText: String {
        if isRenderEnabled {
            return "Render the current text into the queue."
        }

        return "Render disabled: \(renderMissingReasons.joined(separator: ", "))."
    }

    private var renderMissingReasons: [String] {
        var reasons: [String] = []

        if text.isEmpty {
            reasons.append("add text")
        }

        if appState.selectedVoice == nil {
            reasons.append("select a voice")
        }

        if !backendService.isConnected {
            reasons.append("connect backend")
        }

        if let voice = appState.selectedVoice,
           requiresXttsModel(for: voice),
           backendService.modelStatus?.downloaded != true {
            reasons.append("download XTTS model")
        }

        return reasons
    }

    private var renderStatusLine: String {
        "Render disabled: \(renderMissingReasons.joined(separator: ", "))."
    }

    private func requiresXttsModel(for voice: VoiceProfile) -> Bool {
        voice.provider == "xtts"
    }
}


// MARK: - Timeline Block

struct TimelineBlockView: View {
    let block: TextBlock
    let isSelected: Bool
    let onSelect: () -> Void
    let onPlay: () -> Void
    let onShowInFinder: () -> Void
    let onSaveAs: () -> Void
    
    var body: some View {
        Button(action: onSelect) {
            HStack(spacing: StarsilkTheme.spacingSM) {
                // Status indicator
                Circle()
                    .fill(statusColor)
                    .frame(width: 8, height: 8)
                
                // Audio controls
                if block.status == .completed {
                    Button(action: onPlay) {
                        Image(systemName: "play.circle.fill")
                            .font(.system(size: 20))
                            .foregroundColor(StarsilkTheme.primary)
                    }
                    .buttonStyle(.plain)
                } else {
                    // Waveform placeholder
                    RoundedRectangle(cornerRadius: 2)
                        .fill(StarsilkTheme.primary.opacity(0.3))
                        .frame(width: 40, height: 24)
                        .overlay {
                            // Fake waveform
                            HStack(spacing: 1) {
                                ForEach(0..<8, id: \.self) { i in
                                    RoundedRectangle(cornerRadius: 1)
                                        .fill(StarsilkTheme.primary)
                                        .frame(width: 3, height: CGFloat.random(in: 4...20))
                                }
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
                
                // Actions
                if block.status == .completed {
                    HStack(spacing: StarsilkTheme.spacingXS) {
                        Button(action: onShowInFinder) {
                            Image(systemName: "magnifyingglass")
                                .font(.system(size: 14))
                                .foregroundColor(StarsilkTheme.textTertiary)
                        }
                        .buttonStyle(.plain)
                        .help("Show in Finder")
                        
                        Button(action: onSaveAs) {
                            Image(systemName: "square.and.arrow.down")
                                .font(.system(size: 14))
                                .foregroundColor(StarsilkTheme.textTertiary)
                        }
                        .buttonStyle(.plain)
                        .help("Save As...")
                    }
                }
                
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
