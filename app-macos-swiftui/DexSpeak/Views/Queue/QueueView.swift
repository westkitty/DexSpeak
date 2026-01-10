import SwiftUI

/// Queue view for managing TTS render jobs
struct QueueView: View {
    @EnvironmentObject var appState: AppState
    @EnvironmentObject var backendService: BackendService
    
    @State private var selectedJobId: String?
    @State private var isRefreshing = false
    
    var body: some View {
        VStack(spacing: 0) {
            // Header
            header
            
            Divider()
                .background(StarsilkTheme.border)
            
            // Content
            if appState.queueJobs.isEmpty {
                emptyState
            } else {
                jobList
            }
        }
        .background(StarsilkTheme.background)
        .task {
            await refreshQueue()
        }
    }
    
    private var header: some View {
        HStack(spacing: StarsilkTheme.spacingMD) {
            Text("Render Queue")
                .font(StarsilkTheme.fontHeading)
                .foregroundColor(StarsilkTheme.textPrimary)
            
            Spacer()
            
            // Stats
            HStack(spacing: StarsilkTheme.spacingMD) {
                StatBadge(label: "Pending", count: pendingCount, color: StarsilkTheme.warning)
                StatBadge(label: "Processing", count: processingCount, color: StarsilkTheme.primary)
                StatBadge(label: "Completed", count: completedCount, color: StarsilkTheme.success)
                StatBadge(label: "Failed", count: failedCount, color: StarsilkTheme.error)
            }
            
            Button {
                Task {
                    await refreshQueue()
                }
            } label: {
                if isRefreshing {
                    StarsilkLoadingIndicator(size: 16)
                } else {
                    Image(systemName: "arrow.clockwise")
                }
            }
            .buttonStyle(StarsilkGhostButtonStyle())
            
            Button {
                clearCompleted()
            } label: {
                Label("Clear Completed", systemImage: "trash")
            }
            .buttonStyle(StarsilkSecondaryButtonStyle())
            .disabled(completedCount == 0 && failedCount == 0)
        }
        .padding(StarsilkTheme.spacingMD)
    }
    
    private var emptyState: some View {
        VStack(spacing: StarsilkTheme.spacingLG) {
            Image(systemName: "tray")
                .font(.system(size: 64))
                .foregroundColor(StarsilkTheme.textTertiary)
            
            VStack(spacing: StarsilkTheme.spacingSM) {
                Text("Queue is Empty")
                    .font(StarsilkTheme.fontHeading)
                    .foregroundColor(StarsilkTheme.textPrimary)
                
                Text("Render jobs will appear here when you generate speech")
                    .font(StarsilkTheme.fontBody)
                    .foregroundColor(StarsilkTheme.textSecondary)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
    
    private var jobList: some View {
        ScrollView {
            LazyVStack(spacing: StarsilkTheme.spacingSM) {
                ForEach(appState.queueJobs, id: \.id) { job in
                    JobRow(
                        job: job,
                        isSelected: job.id == selectedJobId,
                        onSelect: { selectedJobId = job.id },
                        onCancel: { cancelJob(job.id) },
                        onRetry: { retryJob(job.id) },
                        onDownload: { downloadJob(job.id) }
                    )
                }
            }
            .padding(StarsilkTheme.spacingMD)
        }
    }
    
    // MARK: - Computed
    
    private var pendingCount: Int {
        appState.queueJobs.filter { $0.status == .pending }.count
    }
    
    private var processingCount: Int {
        appState.queueJobs.filter { $0.status == .processing }.count
    }
    
    private var completedCount: Int {
        appState.queueJobs.filter { $0.status == .completed }.count
    }
    
    private var failedCount: Int {
        appState.queueJobs.filter { $0.status == .failed || $0.status == .cancelled }.count
    }
    
    // MARK: - Actions
    
    private func refreshQueue() async {
        isRefreshing = true
        defer { isRefreshing = false }
        
        do {
            let status = try await backendService.getQueueStatus()
            await MainActor.run {
                appState.queueJobs = status.jobs
                
                // TODO: Update project block statuses once blocks are tracked without flattening copies.
            }
        } catch {
            print("Failed to refresh queue: \(error)")
        }
    }
    
    private func clearCompleted() {
        appState.queueJobs.removeAll { $0.status == .completed || $0.status == .failed || $0.status == .cancelled }
    }
    
    private func cancelJob(_ jobId: String) {
        Task {
            do {
                try await backendService.cancelJob(jobId: jobId)
                await refreshQueue()
            } catch {
                print("Failed to cancel job: \(error)")
            }
        }
    }
    
    private func retryJob(_ jobId: String) {
        // TODO: Implement retry
    }
    
    private func downloadJob(_ jobId: String) {
        Task {
            do {
                let data = try await backendService.downloadAudio(jobId: jobId)
                // Show save panel
                let panel = NSSavePanel()
                panel.allowedContentTypes = [.wav]
                panel.nameFieldStringValue = "\(jobId).wav"
                
                if panel.runModal() == .OK, let url = panel.url {
                    try data.write(to: url)
                }
            } catch {
                print("Failed to download: \(error)")
            }
        }
    }
}


// MARK: - Stat Badge

struct StatBadge: View {
    let label: String
    let count: Int
    let color: Color
    
    var body: some View {
        HStack(spacing: 4) {
            Circle()
                .fill(color)
                .frame(width: 8, height: 8)
            
            Text("\(count)")
                .font(StarsilkTheme.fontSubheading)
                .foregroundColor(StarsilkTheme.textPrimary)
            
            Text(label)
                .font(StarsilkTheme.fontCaption)
                .foregroundColor(StarsilkTheme.textSecondary)
        }
    }
}


// MARK: - Job Row

struct JobRow: View {
    let job: TTSJob
    let isSelected: Bool
    let onSelect: () -> Void
    let onCancel: () -> Void
    let onRetry: () -> Void
    let onDownload: () -> Void
    
    @State private var isHovered = false
    
    var body: some View {
        Button(action: onSelect) {
            HStack(spacing: StarsilkTheme.spacingMD) {
                // Status icon
                statusIcon
                    .frame(width: 32, height: 32)
                
                // Job info
                VStack(alignment: .leading, spacing: 2) {
                    Text(job.textPreview)
                        .font(StarsilkTheme.fontBody)
                        .foregroundColor(StarsilkTheme.textPrimary)
                        .lineLimit(1)
                    
                    HStack(spacing: StarsilkTheme.spacingSM) {
                        Text("\(job.textLength) chars")
                            .font(StarsilkTheme.fontCaption)
                            .foregroundColor(StarsilkTheme.textTertiary)
                        
                        Text("•")
                            .foregroundColor(StarsilkTheme.textTertiary)
                        
                        Text("\(job.chunkCount) chunks")
                            .font(StarsilkTheme.fontCaption)
                            .foregroundColor(StarsilkTheme.textTertiary)
                        
                        if let eta = job.estimatedSecondsRemaining {
                            Text("•")
                                .foregroundColor(StarsilkTheme.textTertiary)
                            
                            Text("~\(Int(eta))s remaining")
                                .font(StarsilkTheme.fontCaption)
                                .foregroundColor(StarsilkTheme.textTertiary)
                        }
                    }
                }
                
                Spacer()
                
                // Progress (for processing jobs)
                if job.status == .processing {
                    VStack(alignment: .trailing, spacing: 4) {
                        Text("\(Int(job.progressPercent))%")
                            .font(StarsilkTheme.fontMono)
                            .foregroundColor(StarsilkTheme.primary)
                        
                        StarsilkProgressBar(progress: job.progressPercent / 100)
                            .frame(width: 100)
                    }
                }
                
                // Error message
                if job.status == .failed, let error = job.error {
                    Text(error)
                        .font(StarsilkTheme.fontCaption)
                        .foregroundColor(StarsilkTheme.error)
                        .lineLimit(1)
                        .frame(maxWidth: 150)
                }
                
                // Actions
                HStack(spacing: StarsilkTheme.spacingXS) {
                    if job.isActive {
                        Button(action: onCancel) {
                            Image(systemName: "xmark.circle")
                                .foregroundColor(StarsilkTheme.error)
                        }
                        .buttonStyle(.plain)
                        .help("Cancel")
                    }
                    
                    if job.status == .failed {
                        Button(action: onRetry) {
                            Image(systemName: "arrow.clockwise")
                                .foregroundColor(StarsilkTheme.warning)
                        }
                        .buttonStyle(.plain)
                        .help("Retry")
                    }
                    
                    if job.status == .completed {
                        Button(action: onDownload) {
                            Image(systemName: "arrow.down.circle")
                                .foregroundColor(StarsilkTheme.success)
                        }
                        .buttonStyle(.plain)
                        .help("Download")
                    }
                }
            }
            .padding(StarsilkTheme.spacingSM)
            .background(isSelected ? StarsilkTheme.primary.opacity(0.1) : StarsilkTheme.surface)
            .cornerRadius(StarsilkTheme.radiusSM)
            .overlay(
                RoundedRectangle(cornerRadius: StarsilkTheme.radiusSM)
                    .stroke(
                        isSelected ? StarsilkTheme.primary : (isHovered ? StarsilkTheme.borderFocused : StarsilkTheme.border),
                        lineWidth: 1
                    )
            )
        }
        .buttonStyle(.plain)
        .onHover { hovering in
            withAnimation(.easeInOut(duration: 0.15)) {
                isHovered = hovering
            }
        }
    }
    
    @ViewBuilder
    private var statusIcon: some View {
        switch job.status {
        case .pending:
            ZStack {
                Circle()
                    .fill(StarsilkTheme.warning.opacity(0.2))
                Image(systemName: "clock")
                    .foregroundColor(StarsilkTheme.warning)
            }
            
        case .processing:
            ZStack {
                Circle()
                    .fill(StarsilkTheme.primary.opacity(0.2))
                StarsilkLoadingIndicator(size: 16)
            }
            
        case .completed:
            ZStack {
                Circle()
                    .fill(StarsilkTheme.success.opacity(0.2))
                Image(systemName: "checkmark")
                    .foregroundColor(StarsilkTheme.success)
            }
            
        case .failed, .cancelled:
            ZStack {
                Circle()
                    .fill(StarsilkTheme.error.opacity(0.2))
                Image(systemName: "exclamationmark.triangle")
                    .foregroundColor(StarsilkTheme.error)
            }
        }
    }
}


#Preview {
    QueueView()
        .environmentObject(AppState())
        .environmentObject(BackendService())
        .frame(width: 900, height: 600)
}
