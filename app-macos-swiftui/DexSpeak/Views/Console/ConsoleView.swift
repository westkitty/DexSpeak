import SwiftUI

/// Console view for viewing backend logs
struct ConsoleView: View {
    @EnvironmentObject var backendService: BackendService
    
    @State private var logs: [LogEntry] = []
    @State private var filterLevel: LogLevel = .all
    @State private var autoScroll = true
    
    enum LogLevel: String, CaseIterable {
        case all = "All"
        case info = "Info"
        case warning = "Warning"
        case error = "Error"
    }
    
    struct LogEntry: Identifiable {
        let id = UUID()
        let timestamp: Date
        let level: String
        let message: String
        
        var color: Color {
            switch level.lowercased() {
            case "error": return StarsilkTheme.error
            case "warning": return StarsilkTheme.warning
            case "debug": return StarsilkTheme.textTertiary
            default: return StarsilkTheme.textSecondary
            }
        }
        
        var icon: String {
            switch level.lowercased() {
            case "error": return "exclamationmark.circle"
            case "warning": return "exclamationmark.triangle"
            case "debug": return "ladybug"
            default: return "info.circle"
            }
        }
    }
    
    var filteredLogs: [LogEntry] {
        switch filterLevel {
        case .all:
            return logs
        case .info:
            return logs.filter { $0.level.lowercased() == "info" }
        case .warning:
            return logs.filter { $0.level.lowercased() == "warning" }
        case .error:
            return logs.filter { $0.level.lowercased() == "error" }
        }
    }
    
    var body: some View {
        VStack(spacing: 0) {
            // Provider Status
            HStack(spacing: StarsilkTheme.spacingMD) {
                providerBadge(name: "Sopro", isLoaded: true, status: "Ready (MPS)")
                providerBadge(name: "XTTS v2", isLoaded: backendService.modelStatus?.loaded ?? false, status: backendService.modelStatus?.loaded ?? false ? "Loaded" : "Not Loaded")
                providerBadge(name: "System", isLoaded: true, status: "macOS")
            }
            .padding(.horizontal, StarsilkTheme.spacingMD)
            .padding(.vertical, StarsilkTheme.spacingSM)
            .background(StarsilkTheme.surfaceElevated)
            
            Divider()
                .background(StarsilkTheme.border)
                
            // Toolbar
            HStack(spacing: StarsilkTheme.spacingSM) {
                Text("Console")
                    .font(StarsilkTheme.fontCaption)
                    .foregroundColor(StarsilkTheme.textTertiary)
                
                Spacer()
                
                // Filter
                Picker("Level", selection: $filterLevel) {
                    ForEach(LogLevel.allCases, id: \.self) { level in
                        Text(level.rawValue).tag(level)
                    }
                }
                .pickerStyle(.segmented)
                .frame(width: 200)
                
                Toggle(isOn: $autoScroll) {
                    Image(systemName: "arrow.down.to.line")
                }
                .toggleStyle(.button)
                .help("Auto-scroll")
                
                Button {
                    logs.removeAll()
                } label: {
                    Image(systemName: "trash")
                }
                .buttonStyle(.plain)
                .foregroundColor(StarsilkTheme.textTertiary)
                .help("Clear logs")
            }
            .padding(.horizontal, StarsilkTheme.spacingMD)
            .padding(.vertical, StarsilkTheme.spacingSM)
            
            Divider()
                .background(StarsilkTheme.border)
            
            // Log content
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 2) {
                        ForEach(filteredLogs) { entry in
                            logRow(entry)
                                .id(entry.id)
                        }
                        
                        // Anchor for auto-scroll
                        Color.clear
                            .frame(height: 1)
                            .id("bottom")
                    }
                    .padding(StarsilkTheme.spacingSM)
                }
                .onChange(of: logs.count) {
                    if autoScroll {
                        withAnimation {
                            proxy.scrollTo("bottom", anchor: .bottom)
                        }
                    }
                }
            }
            .background(StarsilkTheme.background)
        }
        .background(StarsilkTheme.surface)
        .onAppear {
            // Add some sample logs
            addSampleLogs()
        }
    }
    
    @ViewBuilder
    private func logRow(_ entry: LogEntry) -> some View {
        HStack(alignment: .top, spacing: StarsilkTheme.spacingSM) {
            // Timestamp
            Text(formatTimestamp(entry.timestamp))
                .font(StarsilkTheme.fontMono)
                .foregroundColor(StarsilkTheme.textTertiary)
                .frame(width: 70, alignment: .leading)
            
            // Level icon
            Image(systemName: entry.icon)
                .font(.caption)
                .foregroundColor(entry.color)
                .frame(width: 16)
            
            // Message
            Text(entry.message)
                .font(StarsilkTheme.fontMono)
                .foregroundColor(entry.color)
                .textSelection(.enabled)
        }
        .padding(.vertical, 1)
    }
    
    @ViewBuilder
    private func providerBadge(name: String, isLoaded: Bool, status: String) -> some View {
        HStack(spacing: 8) {
            Circle()
                .fill(isLoaded ? StarsilkTheme.success : StarsilkTheme.textTertiary)
                .frame(width: 8, height: 8)
            
            VStack(alignment: .leading, spacing: 0) {
                Text(name)
                    .font(.system(size: 10, weight: .bold))
                    .foregroundColor(StarsilkTheme.textPrimary)
                Text(status)
                    .font(.system(size: 8))
                    .foregroundColor(StarsilkTheme.textSecondary)
            }
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 6)
        .background(StarsilkTheme.surface)
        .cornerRadius(StarsilkTheme.radiusSM)
        .overlay(
            RoundedRectangle(cornerRadius: StarsilkTheme.radiusSM)
                .stroke(StarsilkTheme.border, lineWidth: 1)
        )
    }
    
    private func formatTimestamp(_ date: Date) -> String {
        let formatter = DateFormatter()
        formatter.dateFormat = "HH:mm:ss"
        return formatter.string(from: date)
    }
    
    private func addSampleLogs() {
        let entries: [(String, String)] = [
            ("INFO", "Backend service started on port 8765"),
            ("INFO", "SQLite database initialized"),
            ("INFO", "Queue manager ready with 1 worker"),
            ("INFO", "Health check endpoint responding"),
            ("DEBUG", "Loaded 2 system voices"),
            ("INFO", "Ready to accept connections"),
        ]
        
        for (i, (level, message)) in entries.enumerated() {
            let entry = LogEntry(
                timestamp: Date().addingTimeInterval(Double(i)),
                level: level,
                message: message
            )
            logs.append(entry)
        }
    }
}


#Preview {
    ConsoleView()
        .environmentObject(BackendService())
        .frame(width: 800, height: 200)
}
