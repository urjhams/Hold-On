import SwiftUI
import UIKit

/// The Hold On mark (concept I5/I6): one shape that is both a shield and a message bubble, with amber pause bars
/// ("hold on"). Drawn in code, so the app icon PNGs and the in-app glyph come from one source (no SF Symbols: Apple
/// doesn't allow them in app icons). Coordinates are on a 1024 grid, the app icon canvas.
struct DKAppGlyph: View {
    enum Variant { case light, dark, tinted }
    /// nil = follow the colour scheme (light or dark icon), like the home screen.
    var variant: Variant? = nil
    @Environment(\.colorScheme) private var scheme
    /// false for icon export (iOS masks the corners itself).
    var rounded = true

    var body: some View {
        GeometryReader { g in
            let s = min(g.size.width, g.size.height)
            let (bg, shield, bars) = colors
            ZStack {
                bg
                DKShieldBubbleShape().fill(shield)
                DKPauseBarsShape().fill(bars)
            }
            .frame(width: s, height: s)
            .clipShape(.rect(cornerRadius: rounded ? s * 0.225 : 0, style: .continuous))
        }
        .aspectRatio(1, contentMode: .fit)
        .accessibilityHidden(true)
    }

    private var colors: (Color, Color, Color) {
        switch variant ?? (scheme == .dark ? .dark : .light) {
        case .light: (Color(UIColor(dkHex: 0xEEF0FF)), Color(UIColor(dkHex: 0x3730A3)), Color(UIColor(dkHex: 0xFFB020)))
        case .dark: (Color(UIColor(dkHex: 0x1E1B4B)), .white, Color(UIColor(dkHex: 0xF08C00)))
        case .tinted: (.black, .white, Color(white: 0.35))   // grayscale: iOS applies the tint
        }
    }
}

/// Shield with a crest on top and a bubble tail at the bottom left (1024 grid, scaled to the rect).
struct DKShieldBubbleShape: Shape {
    func path(in r: CGRect) -> Path {
        let k = min(r.width, r.height) / 1024
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: r.minX + x * k, y: r.minY + y * k) }
        var path = Path()
        path.move(to: p(534, 180))
        path.addCurve(to: p(770, 236), control1: p(612, 220), control2: p(694, 236))
        path.addQuadCurve(to: p(810, 276), control: p(810, 236))
        path.addLine(to: p(810, 500))
        path.addCurve(to: p(562, 834), control1: p(810, 668), control2: p(702, 778))
        path.addCurve(to: p(338, 886), control1: p(496, 860), control2: p(420, 876))
        path.addQuadCurve(to: p(324, 866), control: p(312, 889))
        path.addLine(to: p(370, 790))
        path.addCurve(to: p(214, 500), control1: p(272, 722), control2: p(214, 622))
        path.addLine(to: p(214, 276))
        path.addQuadCurve(to: p(254, 236), control: p(214, 236))
        path.addCurve(to: p(490, 180), control1: p(330, 236), control2: p(412, 220))
        path.addQuadCurve(to: p(534, 180), control: p(512, 168))
        path.closeSubpath()
        return path
    }
}

struct DKPauseBarsShape: Shape {
    func path(in r: CGRect) -> Path {
        let k = min(r.width, r.height) / 1024
        var path = Path()
        for x in [404.0, 532.0] {
            path.addRoundedRect(in: CGRect(x: r.minX + x * k, y: r.minY + 394 * k, width: 88 * k, height: 252 * k),
                                cornerSize: CGSize(width: 44 * k, height: 44 * k))
        }
        return path
    }
}

#Preview("Glyph: light, dark, tinted") {
    HStack { DKAppGlyph(); DKAppGlyph(variant: .dark); DKAppGlyph(variant: .tinted) }.padding()
}
