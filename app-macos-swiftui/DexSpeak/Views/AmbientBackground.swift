import SwiftUI

/// Animated ambient background with subtle noise and parallax lines
/// Designed to be GPU-light and add visual depth without distraction
struct AmbientBackground: View {
    @State private var phase: Double = 0
    
    var body: some View {
        TimelineView(.animation(minimumInterval: 1/30)) { timeline in
            Canvas { context, size in
                // Base gradient
                let baseGradient = Gradient(colors: [
                    Color(hex: "0a0a0f"),
                    Color(hex: "0f0a15"),
                    Color(hex: "0a0a0f")
                ])
                
                context.fill(
                    Path(CGRect(origin: .zero, size: size)),
                    with: .linearGradient(
                        baseGradient,
                        startPoint: .zero,
                        endPoint: CGPoint(x: size.width, y: size.height)
                    )
                )
                
                // Subtle noise texture (simplified for performance)
                drawNoise(context: context, size: size, phase: timeline.date.timeIntervalSinceReferenceDate)
                
                // Slow parallax lines
                drawParallaxLines(context: context, size: size, phase: timeline.date.timeIntervalSinceReferenceDate)
                
                // Soft glow orbs
                drawGlowOrbs(context: context, size: size, phase: timeline.date.timeIntervalSinceReferenceDate)
            }
        }
        .ignoresSafeArea()
    }
    
    private func drawNoise(context: GraphicsContext, size: CGSize, phase: Double) {
        // Create pseudo-random noise pattern (very subtle)
        let gridSize: CGFloat = 60
        let rows = Int(size.height / gridSize) + 1
        let cols = Int(size.width / gridSize) + 1
        
        for row in 0..<rows {
            for col in 0..<cols {
                // Simple deterministic "random" based on position
                let seed = sin(Double(row * 7 + col * 13) + phase * 0.05)
                let opacity = 0.01 + abs(seed) * 0.02
                
                let rect = CGRect(
                    x: CGFloat(col) * gridSize,
                    y: CGFloat(row) * gridSize,
                    width: gridSize,
                    height: gridSize
                )
                
                context.fill(
                    Path(rect),
                    with: .color(Color.white.opacity(opacity))
                )
            }
        }
    }
    
    private func drawParallaxLines(context: GraphicsContext, size: CGSize, phase: Double) {
        // Slow-moving diagonal lines
        let lineCount = 5
        let lineSpacing = size.width / CGFloat(lineCount - 1)
        
        for i in 0..<lineCount {
            let offset = (phase * 2).truncatingRemainder(dividingBy: lineSpacing)
            let x = CGFloat(i) * lineSpacing + offset
            
            let path = Path { p in
                p.move(to: CGPoint(x: x - 100, y: 0))
                p.addLine(to: CGPoint(x: x + 100, y: size.height))
            }
            
            context.stroke(
                path,
                with: .color(Color(hex: "00d4ff").opacity(0.02)),
                lineWidth: 1
            )
        }
    }
    
    private func drawGlowOrbs(context: GraphicsContext, size: CGSize, phase: Double) {
        // Subtle floating glow orbs
        let orbConfigs: [(x: Double, y: Double, size: CGFloat, color: String)] = [
            (0.2, 0.3, 200, "00d4ff"),
            (0.8, 0.7, 150, "7c3aed"),
            (0.5, 0.1, 100, "00d4ff"),
        ]
        
        for (xRatio, yRatio, orbSize, colorHex) in orbConfigs {
            // Slow floating motion
            let xOffset = sin(phase * 0.1) * 20
            let yOffset = cos(phase * 0.08) * 15
            
            let center = CGPoint(
                x: size.width * xRatio + xOffset,
                y: size.height * yRatio + yOffset
            )
            
            // Radial gradient for glow effect
            let gradient = Gradient(colors: [
                Color(hex: colorHex).opacity(0.05),
                Color(hex: colorHex).opacity(0.02),
                Color(hex: colorHex).opacity(0)
            ])
            
            context.fill(
                Circle().path(in: CGRect(
                    x: center.x - orbSize / 2,
                    y: center.y - orbSize / 2,
                    width: orbSize,
                    height: orbSize
                )),
                with: .radialGradient(
                    gradient,
                    center: center,
                    startRadius: 0,
                    endRadius: orbSize / 2
                )
            )
        }
    }
}


#Preview {
    ZStack {
        AmbientBackground()
        
        Text("Starsilk")
            .font(.largeTitle)
            .foregroundColor(.white)
    }
    .frame(width: 800, height: 600)
}
