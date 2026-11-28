import SwiftUI
import UIKit

// Colours, level styling and small shared pieces. Text colours pass WCAG AA (>= 4.5:1) on the system backgrounds
// in light and dark mode. That is why these aren't plain .red / .orange / .green, which fail on white.

extension Color {
    static func dk(light: UInt32, dark: UInt32) -> Color {
        Color(UIColor { $0.userInterfaceStyle == .dark ? UIColor(dkHex: dark) : UIColor(dkHex: light) })
    }
}

extension UIColor {
    convenience init(dkHex h: UInt32) {
        self.init(red: CGFloat((h >> 16) & 0xFF) / 255, green: CGFloat((h >> 8) & 0xFF) / 255, blue: CGFloat(h & 0xFF) / 255, alpha: 1)
    }
}

enum DKTheme {
    static let loud = DKTokens.Palette.loud
    static let quiet = DKTokens.Palette.quiet
    static let neutral = DKTokens.Palette.neutral   // honest grey states: readable, unlike .secondary
    static let call = DKTokens.Palette.action
    static let cardRadius = DKTokens.Radius.card
    static let bubbleRadius = DKTokens.Radius.bubble

    static func color(_ s: DKStatus) -> Color {
        switch s.normalised {
        case .level(.loud, _): loud
        case .level(.quiet, _): quiet
        default: neutral
        }
    }

    static func symbol(_ s: DKStatus) -> String {
        switch s.normalised {
        case .level(.loud, _): "exclamationmark.triangle.fill"
        case .level(.quiet, _): "exclamationmark.circle.fill"
        case .level(.none, _): "circle"
        case .notChecked: "minus.circle"
        case .notJudged: "questionmark.circle"
        }
    }
}

/// Level icon + word, never colour alone.
struct DKLevelBadge: View {
    var status: DKStatus
    var copy: DKCopy
    var body: some View {
        Label(copy.levelWord(status), systemImage: DKTheme.symbol(status))
            .font(DKTokens.Typeface.level)
            .foregroundStyle(DKTheme.color(status))
    }
}

struct DKChip: View {
    var text: String
    var tint: Color
    var body: some View {
        Text(text)
            .font(DKTokens.Typeface.chip)
            .foregroundStyle(tint)
            .padding(.horizontal, 10).padding(.vertical, 5)
            // Opaque base so the tint isn't stacked on the tinted card (keeps text >= 4.5:1).
            .background { Capsule().fill(DKTokens.Palette.surface).overlay(Capsule().strokeBorder(tint.opacity(0.35), lineWidth: 1)) }
    }
}

/// Wraps chips onto new lines (large Dynamic Type sizes need it).
struct DKFlowLayout: Layout {
    var spacing: CGFloat = 8

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        arrange(width: proposal.width ?? .infinity, subviews).size
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        for (i, p) in arrange(width: bounds.width, subviews).points.enumerated() {
            subviews[i].place(at: CGPoint(x: bounds.minX + p.x, y: bounds.minY + p.y), proposal: ProposedViewSize(width: bounds.width, height: nil))
        }
    }

    private func arrange(width: CGFloat, _ subviews: Subviews) -> (points: [CGPoint], size: CGSize) {
        var points: [CGPoint] = [], x: CGFloat = 0, y: CGFloat = 0, rowH: CGFloat = 0, maxX: CGFloat = 0
        for v in subviews {
            let s = v.sizeThatFits(ProposedViewSize(width: width, height: nil))
            if x > 0, x + s.width > width { x = 0; y += rowH + spacing; rowH = 0 }
            points.append(CGPoint(x: x, y: y))
            x += s.width + spacing; rowH = max(rowH, s.height); maxX = max(maxX, min(x - spacing, width))
        }
        return (points, CGSize(width: maxX, height: y + rowH))
    }
}

extension EnvironmentValues {
    /// DesignKit copy language. Defaults to the phone language (German or English).
    var dkLanguage: DKLanguage {
        get { self[DKLanguageKey.self] }
        set { self[DKLanguageKey.self] = newValue }
    }
}

private struct DKLanguageKey: EnvironmentKey {
    static let defaultValue: DKLanguage = .current
}

extension Date {
    func dkShort(_ lang: DKLanguage) -> String {
        formatted(.dateTime.weekday(.abbreviated).hour().minute().locale(lang.locale))
    }
}
