import SwiftUI
import UIKit

/// The Hold On mark: a message bubble with a pause sign ("hold on"). Drawn in code, no SF Symbols (Apple doesn't
/// allow SF Symbols in app icons). The same drawing renders the 1024 px app icon (see AppIcon/).
struct DKAppGlyph: View {
    var rounded = true
    var body: some View {
        GeometryReader { g in
            let s = min(g.size.width, g.size.height)
            ZStack {
                LinearGradient(colors: [Color(UIColor(dkHex: 0x2B2F77)), Color(UIColor(dkHex: 0x14163A))],
                               startPoint: .top, endPoint: .bottom)
                DKBubbleShape()
                    .fill(.white)
                    .frame(width: s * 0.64, height: s * 0.56)
                    .offset(y: -s * 0.01)
                HStack(spacing: s * 0.075) {
                    Capsule().frame(width: s * 0.085, height: s * 0.24)
                    Capsule().frame(width: s * 0.085, height: s * 0.24)
                }
                .foregroundStyle(Color(UIColor(dkHex: 0xF59E0B)))
                .offset(y: -s * 0.045)
            }
            .frame(width: s, height: s)
            .clipShape(.rect(cornerRadius: rounded ? s * 0.225 : 0, style: .continuous))
        }
        .aspectRatio(1, contentMode: .fit)
    }
}

/// Rounded bubble with a short tail at the bottom left.
struct DKBubbleShape: Shape {
    func path(in r: CGRect) -> Path {
        let body = CGRect(x: r.minX, y: r.minY, width: r.width, height: r.height * 0.84)
        var p = Path(roundedRect: body, cornerRadius: body.height * 0.42, style: .continuous)
        p.move(to: CGPoint(x: r.minX + r.width * 0.20, y: body.maxY - 2))
        p.addLine(to: CGPoint(x: r.minX + r.width * 0.12, y: r.maxY))
        p.addLine(to: CGPoint(x: r.minX + r.width * 0.42, y: body.maxY - 2))
        p.closeSubpath()
        return p
    }
}

#Preview("Glyph") { DKAppGlyph().frame(width: 300).padding() }
