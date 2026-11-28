import SwiftUI
import UIKit

/// Small token set (Phase 3, direction S1 "Steady Indigo"): colours, type scale, spacing, radius. Not a design system:
/// only what the detail screen, the results list and the welcome screen use. All text colours pass WCAG AA (≥ 4.5:1)
/// on background and surface, light and dark.
enum DKTokens {
    enum Palette {
        static let brand = Color.dk(light: 0x3730A3, dark: 0xA5A6F6)
        static let onBrand = Color.dk(light: 0xFFFFFF, dark: 0x14123A)
        /// Screen background: iOS grouped grey (#F2F2F7 / black). Cards sit on it in `surface`.
        static let background = Color(.systemGroupedBackground)
        static let surface = Color(.secondarySystemGroupedBackground)
        static let loud = Color.dk(light: 0xB3001B, dark: 0xFF7A7A)     // 6.4:1 on #F2F2F7, 6.7:1 on #1C1C1E
        static let quiet = Color.dk(light: 0x9A4600, dark: 0xFFB340)    // 6.5:1 on white, 9.5:1 on #1C1C1E
        static let neutral = Color.dk(light: 0x545458, dark: 0xAEAEB2)  // 6.8:1 / 7.7:1
        static let action = Color.dk(light: 0x1B7A3A, dark: 0x1B7A3A)   // call button FILL only, white label 5.4:1
        static let success = Color.dk(light: 0x1B7A3A, dark: 0x4ADE80)  // "done" text: 4.8:1 on #F2F2F7, 11:1 on black
    }

    /// Type scale: Dynamic Type text styles only (no fixed sizes).
    enum Typeface {
        static let display = Font.largeTitle.weight(.bold)          // welcome title
        static let verdict = Font.title.weight(.bold)               // the question
        static let section = Font.footnote.weight(.semibold)        // uppercase section labels
        static let level = Font.subheadline.weight(.bold)           // "Warning", "Note"
        static let chip = Font.subheadline.weight(.semibold)
        static let action = Font.headline
        static let body = Font.body
        static let support = Font.subheadline
        static let meta = Font.footnote.monospacedDigit()           // times, numbers
    }

    /// 4-pt spacing scale.
    enum Space {
        static let xs: CGFloat = 4, s: CGFloat = 8, m: CGFloat = 12, l: CGFloat = 16, xl: CGFloat = 24, xxl: CGFloat = 32
    }

    enum Radius {
        static let card: CGFloat = 18, bubble: CGFloat = 14, button: CGFloat = 14
    }

    /// Tint behind a level-coloured card. Dark mode stays ≤ 16 % so text keeps ≥ 4.5:1.
    static let cardTint = 0.10
}
