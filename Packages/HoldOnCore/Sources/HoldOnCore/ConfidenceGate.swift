import Foundation
import NaturalLanguage

/// Section 6d input confidence gate: the model learned German and English 1:1 messages only. On anything else (or a very
/// short text) its label is a guess, and a guess alone never raises an alert. Offline (Apple NaturalLanguage, on device).
public enum ConfidenceGate {
    public struct Result: Equatable, Sendable {
        public var trusted: Bool
        public var reason: String   // "ok", "too_short", "language"
        public var language: String // top hypothesis code, for the log ("und" when none)
    }

    static let minWords = 3
    static let minShare = 0.6       // ponytail: fixed threshold; tune only on new data, never on the test sets

    public static func assess(_ text: String) -> Result {
        let t = PromptBuilder.oneLine(text)
        let words = t.split(whereSeparator: \.isWhitespace).filter { $0.unicodeScalars.contains(where: CharacterSet.letters.contains) }
        let r = NLLanguageRecognizer()
        r.processString(t)
        let hyp = r.languageHypotheses(withMaximum: 5)
        let top = hyp.max(by: { $0.value < $1.value })?.key.rawValue ?? "und"
        if words.count < minWords { return Result(trusted: false, reason: "too_short", language: top) }
        let share = (hyp[.german] ?? 0) + (hyp[.english] ?? 0)
        return share >= minShare ? Result(trusted: true, reason: "ok", language: top) : Result(trusted: false, reason: "language", language: top)
    }
}
