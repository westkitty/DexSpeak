//
//  KeyboardShortcuts.swift
//  DexSpeak
//
//  Keyboard shortcut definitions and handlers.
//

import SwiftUI
import AppKit

// MARK: - Keyboard Shortcuts Configuration

struct KeyboardShortcuts {
    
    // MARK: - Menu Commands
    
    struct Commands: Commands {
        @Environment(\.openWindow) private var openWindow
        
        var body: some Commands {
            // File Menu
            CommandGroup(replacing: .newItem) {
                Button("New Project") {
                    NotificationCenter.default.post(name: .newProject, object: nil)
                }
                .keyboardShortcut("n", modifiers: .command)
                
                Button("Open Project...") {
                    NotificationCenter.default.post(name: .openProject, object: nil)
                }
                .keyboardShortcut("o", modifiers: .command)
                
                Divider()
                
                Button("Quick Export") {
                    NotificationCenter.default.post(name: .quickExport, object: nil)
                }
                .keyboardShortcut("e", modifiers: [.command, .shift])
            }
            
            // Edit Menu
            CommandGroup(after: .pasteboard) {
                Divider()
                
                Button("Insert Pause Tag") {
                    NotificationCenter.default.post(name: .insertPauseTag, object: nil)
                }
                .keyboardShortcut("p", modifiers: [.command, .option])
                
                Button("Insert Rate Tag") {
                    NotificationCenter.default.post(name: .insertRateTag, object: nil)
                }
                .keyboardShortcut("r", modifiers: [.command, .option])
            }
            
            // View Menu
            CommandGroup(after: .sidebar) {
                Button("Show Voice Library") {
                    NotificationCenter.default.post(name: .showVoiceLibrary, object: nil)
                }
                .keyboardShortcut("1", modifiers: .command)
                
                Button("Show Studio") {
                    NotificationCenter.default.post(name: .showStudio, object: nil)
                }
                .keyboardShortcut("2", modifiers: .command)
                
                Button("Show Queue") {
                    NotificationCenter.default.post(name: .showQueue, object: nil)
                }
                .keyboardShortcut("3", modifiers: .command)
                
                Button("Show Console") {
                    NotificationCenter.default.post(name: .showConsole, object: nil)
                }
                .keyboardShortcut("4", modifiers: .command)
            }
            
            // Playback Menu
            CommandMenu("Playback") {
                Button("Play / Pause") {
                    NotificationCenter.default.post(name: .togglePlayback, object: nil)
                }
                .keyboardShortcut(.space, modifiers: [])
                
                Button("Stop") {
                    NotificationCenter.default.post(name: .stopPlayback, object: nil)
                }
                .keyboardShortcut(".", modifiers: .command)
                
                Divider()
                
                Button("Preview Selection") {
                    NotificationCenter.default.post(name: .previewSelection, object: nil)
                }
                .keyboardShortcut(.return, modifiers: .command)
                
                Button("Synthesize Block") {
                    NotificationCenter.default.post(name: .synthesizeBlock, object: nil)
                }
                .keyboardShortcut(.return, modifiers: [.command, .shift])
            }
            
            // Voice Menu
            CommandMenu("Voice") {
                Button("Voice Picker") {
                    NotificationCenter.default.post(name: .showVoicePicker, object: nil)
                }
                .keyboardShortcut("k", modifiers: .command)
                
                Divider()
                
                Button("Next Voice") {
                    NotificationCenter.default.post(name: .nextVoice, object: nil)
                }
                .keyboardShortcut("]", modifiers: .command)
                
                Button("Previous Voice") {
                    NotificationCenter.default.post(name: .previousVoice, object: nil)
                }
                .keyboardShortcut("[", modifiers: .command)
            }
        }
    }
}

// MARK: - Notification Names

extension Notification.Name {
    // File
    static let newProject = Notification.Name("newProject")
    static let openProject = Notification.Name("openProject")
    static let quickExport = Notification.Name("quickExport")
    
    // Tags
    static let insertPauseTag = Notification.Name("insertPauseTag")
    static let insertRateTag = Notification.Name("insertRateTag")
    
    // Navigation
    static let showVoiceLibrary = Notification.Name("showVoiceLibrary")
    static let showStudio = Notification.Name("showStudio")
    static let showQueue = Notification.Name("showQueue")
    static let showConsole = Notification.Name("showConsole")
    
    // Playback
    static let togglePlayback = Notification.Name("togglePlayback")
    static let stopPlayback = Notification.Name("stopPlayback")
    static let previewSelection = Notification.Name("previewSelection")
    static let synthesizeBlock = Notification.Name("synthesizeBlock")
    
    // Voice
    static let showVoicePicker = Notification.Name("showVoicePicker")
    static let nextVoice = Notification.Name("nextVoice")
    static let previousVoice = Notification.Name("previousVoice")
}

// MARK: - Global Hotkey Monitor

class HotkeyMonitor: ObservableObject {
    private var monitor: Any?
    
    @Published var spacePressed = false
    
    func startMonitoring() {
        monitor = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { [weak self] event in
            self?.handleKeyEvent(event)
            return event
        }
    }
    
    func stopMonitoring() {
        if let monitor = monitor {
            NSEvent.removeMonitor(monitor)
        }
    }
    
    private func handleKeyEvent(_ event: NSEvent) {
        // Handle space for play/pause when not in text field
        if event.keyCode == 49 && !isTextFieldFocused() {
            spacePressed = true
            NotificationCenter.default.post(name: .togglePlayback, object: nil)
        }
    }
    
    private func isTextFieldFocused() -> Bool {
        guard let firstResponder = NSApp.keyWindow?.firstResponder else { return false }
        return firstResponder is NSTextView || firstResponder is NSTextField
    }
}

// MARK: - Keyboard Shortcut Help View

struct KeyboardShortcutHelp: View {
    @Environment(\.dismiss) private var dismiss
    
    var body: some View {
        VStack(spacing: 0) {
            // Header
            HStack {
                Text("Keyboard Shortcuts")
                    .font(.headline)
                Spacer()
                Button {
                    dismiss()
                } label: {
                    Image(systemName: "xmark.circle.fill")
                        .foregroundColor(.secondary)
                }
                .buttonStyle(.plain)
            }
            .padding()
            
            Divider()
            
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    ShortcutGroup(title: "Navigation", shortcuts: [
                        ("⌘1", "Voice Library"),
                        ("⌘2", "Studio"),
                        ("⌘3", "Queue"),
                        ("⌘4", "Console"),
                    ])
                    
                    ShortcutGroup(title: "Playback", shortcuts: [
                        ("Space", "Play / Pause"),
                        ("⌘.", "Stop"),
                        ("⌘↵", "Preview"),
                        ("⇧⌘↵", "Synthesize"),
                    ])
                    
                    ShortcutGroup(title: "Editing", shortcuts: [
                        ("⌥⌘P", "Insert [pause]"),
                        ("⌥⌘R", "Insert [rate]"),
                        ("⌘K", "Voice Picker"),
                    ])
                    
                    ShortcutGroup(title: "File", shortcuts: [
                        ("⌘N", "New Project"),
                        ("⌘O", "Open Project"),
                        ("⇧⌘E", "Quick Export"),
                    ])
                    
                    ShortcutGroup(title: "Voice", shortcuts: [
                        ("⌘]", "Next Voice"),
                        ("⌘[", "Previous Voice"),
                    ])
                }
                .padding()
            }
        }
        .frame(width: 300, height: 450)
        .background(StarsilkTheme.surface)
    }
}

struct ShortcutGroup: View {
    let title: String
    let shortcuts: [(String, String)]
    
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title)
                .font(.subheadline.weight(.semibold))
                .foregroundColor(.secondary)
            
            ForEach(shortcuts, id: \.0) { shortcut in
                HStack {
                    Text(shortcut.0)
                        .font(.system(.body, design: .monospaced))
                        .foregroundColor(StarsilkTheme.azure)
                        .frame(width: 60, alignment: .leading)
                    
                    Text(shortcut.1)
                        .foregroundColor(.primary)
                    
                    Spacer()
                }
            }
        }
    }
}

// MARK: - Accessibility

struct AccessibilityModifiers: ViewModifier {
    let label: String
    let hint: String?
    
    func body(content: Content) -> some View {
        content
            .accessibilityLabel(label)
            .accessibilityHint(hint ?? "")
    }
}

extension View {
    func accessibleElement(label: String, hint: String? = nil) -> some View {
        self.modifier(AccessibilityModifiers(label: label, hint: hint))
    }
}
