import SwiftUI

/// Starsilk Theme System
/// Terminal-sci-fi aesthetic with dark obsidian background and azure/cyan accents
enum StarsilkTheme {
    
    // MARK: - Colors
    
    /// Deep obsidian black background
    static let background = Color(hex: "0a0a0f")
    
    /// Slightly lighter surface for cards and panels
    static let surface = Color(hex: "12121a")
    
    /// Elevated surface (modals, popovers)
    static let surfaceElevated = Color(hex: "1a1a25")
    
    /// Primary azure/cyan accent
    static let primary = Color(hex: "00d4ff")
    
    /// Darker primary for hover states
    static let primaryDark = Color(hex: "00a3cc")
    
    /// Secondary accent (soft purple)
    static let secondary = Color(hex: "7c3aed")
    
    /// Success green
    static let success = Color(hex: "10b981")
    
    /// Warning amber
    static let warning = Color(hex: "f59e0b")
    
    /// Error red
    static let error = Color(hex: "ef4444")
    
    /// Primary text (high emphasis)
    static let textPrimary = Color(hex: "f0f0f5")
    
    /// Secondary text (medium emphasis)
    static let textSecondary = Color(hex: "a0a0b0")
    
    /// Tertiary text (low emphasis)
    static let textTertiary = Color(hex: "606070")
    
    /// Border color
    static let border = Color(hex: "2a2a35")
    
    /// Border color for focused elements
    static let borderFocused = Color(hex: "00d4ff").opacity(0.5)
    
    /// Glow color for primary elements
    static let glowPrimary = Color(hex: "00d4ff").opacity(0.3)
    
    /// Glow color for secondary elements
    static let glowSecondary = Color(hex: "7c3aed").opacity(0.3)
    
    
    // MARK: - Gradients
    
    /// Subtle background gradient
    static let backgroundGradient = LinearGradient(
        colors: [
            Color(hex: "0a0a0f"),
            Color(hex: "0f0a15"),
            Color(hex: "0a0a0f")
        ],
        startPoint: .topLeading,
        endPoint: .bottomTrailing
    )
    
    /// Primary button gradient
    static let primaryGradient = LinearGradient(
        colors: [
            Color(hex: "00d4ff"),
            Color(hex: "00a3cc")
        ],
        startPoint: .topLeading,
        endPoint: .bottomTrailing
    )
    
    /// Glass effect gradient
    static let glassGradient = LinearGradient(
        colors: [
            Color.white.opacity(0.08),
            Color.white.opacity(0.02)
        ],
        startPoint: .topLeading,
        endPoint: .bottomTrailing
    )
    
    
    // MARK: - Typography
    
    static let fontTitle = Font.system(size: 28, weight: .bold, design: .default)
    static let fontHeading = Font.system(size: 20, weight: .semibold, design: .default)
    static let fontSubheading = Font.system(size: 16, weight: .medium, design: .default)
    static let fontBody = Font.system(size: 14, weight: .regular, design: .default)
    static let fontCaption = Font.system(size: 12, weight: .regular, design: .default)
    static let fontMono = Font.system(size: 13, weight: .regular, design: .monospaced)
    
    
    // MARK: - Spacing
    
    static let spacingXS: CGFloat = 4
    static let spacingSM: CGFloat = 8
    static let spacingMD: CGFloat = 16
    static let spacingLG: CGFloat = 24
    static let spacingXL: CGFloat = 32
    
    
    // MARK: - Corner Radius
    
    static let radiusSM: CGFloat = 6
    static let radiusMD: CGFloat = 10
    static let radiusLG: CGFloat = 16
    
    
    // MARK: - Shadows
    
    static func glowShadow(_ color: Color = primary, radius: CGFloat = 20) -> some View {
        color.blur(radius: radius)
    }
}


// MARK: - Color Extension

extension Color {
    init(hex: String) {
        let hex = hex.trimmingCharacters(in: CharacterSet.alphanumerics.inverted)
        var int: UInt64 = 0
        Scanner(string: hex).scanHexInt64(&int)
        let a, r, g, b: UInt64
        switch hex.count {
        case 3: // RGB (12-bit)
            (a, r, g, b) = (255, (int >> 8) * 17, (int >> 4 & 0xF) * 17, (int & 0xF) * 17)
        case 6: // RGB (24-bit)
            (a, r, g, b) = (255, int >> 16, int >> 8 & 0xFF, int & 0xFF)
        case 8: // ARGB (32-bit)
            (a, r, g, b) = (int >> 24, int >> 16 & 0xFF, int >> 8 & 0xFF, int & 0xFF)
        default:
            (a, r, g, b) = (255, 0, 0, 0)
        }
        self.init(
            .sRGB,
            red: Double(r) / 255,
            green: Double(g) / 255,
            blue: Double(b) / 255,
            opacity: Double(a) / 255
        )
    }
}


// MARK: - View Modifiers

extension View {
    /// Apply Starsilk card styling
    func starsilkCard() -> some View {
        self
            .padding(StarsilkTheme.spacingMD)
            .background(StarsilkTheme.surface)
            .cornerRadius(StarsilkTheme.radiusMD)
            .overlay(
                RoundedRectangle(cornerRadius: StarsilkTheme.radiusMD)
                    .stroke(StarsilkTheme.border, lineWidth: 1)
            )
    }
    
    /// Apply Starsilk panel styling with optional glow
    func starsilkPanel(glow: Bool = false) -> some View {
        self
            .padding(StarsilkTheme.spacingMD)
            .background(StarsilkTheme.surfaceElevated)
            .cornerRadius(StarsilkTheme.radiusLG)
            .overlay(
                RoundedRectangle(cornerRadius: StarsilkTheme.radiusLG)
                    .stroke(
                        glow ? StarsilkTheme.borderFocused : StarsilkTheme.border,
                        lineWidth: 1
                    )
            )
            .shadow(
                color: glow ? StarsilkTheme.glowPrimary : .clear,
                radius: glow ? 20 : 0
            )
    }
    
    /// Apply glow effect
    func starsilkGlow(_ color: Color = StarsilkTheme.primary, radius: CGFloat = 10) -> some View {
        self.shadow(color: color.opacity(0.5), radius: radius)
    }
    
    /// Apply glass morphism effect
    func starsilkGlass() -> some View {
        self
            .background(.ultraThinMaterial)
            .background(StarsilkTheme.glassGradient)
            .cornerRadius(StarsilkTheme.radiusMD)
    }
}


// MARK: - Button Styles

struct StarsilkPrimaryButtonStyle: ButtonStyle {
    @Environment(\.isEnabled) private var isEnabled
    
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(StarsilkTheme.fontSubheading)
            .foregroundColor(isEnabled ? StarsilkTheme.background : StarsilkTheme.textPrimary)
            .padding(.horizontal, StarsilkTheme.spacingMD)
            .padding(.vertical, StarsilkTheme.spacingSM)
            .background(
                Group {
                    if isEnabled {
                        StarsilkTheme.primaryGradient
                    } else {
                        StarsilkTheme.surface
                    }
                }
            )
            .cornerRadius(StarsilkTheme.radiusSM)
            .overlay(
                RoundedRectangle(cornerRadius: StarsilkTheme.radiusSM)
                    .stroke(isEnabled ? .clear : StarsilkTheme.border, lineWidth: 1)
            )
            .scaleEffect(configuration.isPressed ? 0.97 : 1.0)
            .shadow(
                color: isEnabled && !configuration.isPressed ? StarsilkTheme.glowPrimary : .clear,
                radius: 10
            )
            .animation(.easeInOut(duration: 0.15), value: configuration.isPressed)
    }
}


struct StarsilkSecondaryButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(StarsilkTheme.fontBody)
            .foregroundColor(StarsilkTheme.textPrimary)
            .padding(.horizontal, StarsilkTheme.spacingMD)
            .padding(.vertical, StarsilkTheme.spacingSM)
            .background(StarsilkTheme.surface)
            .cornerRadius(StarsilkTheme.radiusSM)
            .overlay(
                RoundedRectangle(cornerRadius: StarsilkTheme.radiusSM)
                    .stroke(StarsilkTheme.border, lineWidth: 1)
            )
            .scaleEffect(configuration.isPressed ? 0.97 : 1.0)
            .animation(.easeInOut(duration: 0.15), value: configuration.isPressed)
    }
}


struct StarsilkGhostButtonStyle: ButtonStyle {
    var color: Color = StarsilkTheme.primary
    
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(StarsilkTheme.fontBody)
            .foregroundColor(color)
            .padding(.horizontal, StarsilkTheme.spacingSM)
            .padding(.vertical, StarsilkTheme.spacingXS)
            .background(configuration.isPressed ? color.opacity(0.1) : .clear)
            .cornerRadius(StarsilkTheme.radiusSM)
            .animation(.easeInOut(duration: 0.15), value: configuration.isPressed)
    }
}


// MARK: - Text Field Styles

struct StarsilkTextFieldStyle: TextFieldStyle {
    var isFocused: Bool = false
    
    func _body(configuration: TextField<Self._Label>) -> some View {
        configuration
            .font(StarsilkTheme.fontBody)
            .foregroundColor(StarsilkTheme.textPrimary)
            .padding(StarsilkTheme.spacingSM)
            .background(StarsilkTheme.surface)
            .cornerRadius(StarsilkTheme.radiusSM)
            .overlay(
                RoundedRectangle(cornerRadius: StarsilkTheme.radiusSM)
                    .stroke(
                        isFocused ? StarsilkTheme.borderFocused : StarsilkTheme.border,
                        lineWidth: 1
                    )
            )
    }
}


// MARK: - Icon Components

struct StarsilkIcon: View {
    let systemName: String
    var size: CGFloat = 18
    var color: Color = StarsilkTheme.textSecondary
    
    var body: some View {
        Image(systemName: systemName)
            .font(.system(size: size, weight: .medium))
            .foregroundColor(color)
    }
}


// MARK: - Loading Indicator

struct StarsilkLoadingIndicator: View {
    @State private var isAnimating = false
    var size: CGFloat = 24
    
    var body: some View {
        Circle()
            .trim(from: 0, to: 0.7)
            .stroke(
                StarsilkTheme.primary,
                style: StrokeStyle(lineWidth: 2, lineCap: .round)
            )
            .frame(width: size, height: size)
            .rotationEffect(.degrees(isAnimating ? 360 : 0))
            .onAppear {
                withAnimation(
                    .linear(duration: 1)
                    .repeatForever(autoreverses: false)
                ) {
                    isAnimating = true
                }
            }
    }
}


// MARK: - Progress Bar

struct StarsilkProgressBar: View {
    var progress: Double
    var height: CGFloat = 4
    var showGlow: Bool = true
    
    var body: some View {
        GeometryReader { geometry in
            ZStack(alignment: .leading) {
                // Background
                RoundedRectangle(cornerRadius: height / 2)
                    .fill(StarsilkTheme.surface)
                
                // Progress
                RoundedRectangle(cornerRadius: height / 2)
                    .fill(StarsilkTheme.primaryGradient)
                    .frame(width: max(0, geometry.size.width * CGFloat(progress)))
                    .shadow(
                        color: showGlow ? StarsilkTheme.glowPrimary : .clear,
                        radius: 6
                    )
            }
        }
        .frame(height: height)
    }
}
