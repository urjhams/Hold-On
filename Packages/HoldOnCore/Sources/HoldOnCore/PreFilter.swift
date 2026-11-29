import Foundation

/// Rule pre-filter (CLAUDE.md §3): system notices, reactions, empty, media-only and emoji-only bodies never reach the model.
/// Never skips a body that carries a link, money or gift-card signal (a scam dressed as a notice or tapback still gets checked).
public enum PreFilter {
    /// iOS Messages live translation puts a "Translated:" label in front of the notification body. It is not part of the
    /// message: strip it so the model, the signals and the history see the text itself (model input stays training-shaped).
    static let translationLabels = ["translated:", "übersetzt:", "traduit :", "traduit:", "traducido:", "tradotto:", "vertaald:"]
    public static func strippingTranslationLabel(_ body: String) -> String {
        let t = body.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let l = translationLabels.first(where: { t.lowercased().hasPrefix($0) }) else { return body }
        return String(t.dropFirst(l.count)).trimmingCharacters(in: .whitespacesAndNewlines)
    }

    public enum Decision: Equatable, Sendable { case check, skip(String) }

    static let banners = ["messages and calls are end-to-end encrypted", "nachrichten und anrufe sind ende-zu-ende-verschlüsselt"]
    static let notices = [
        "missed voice call", "missed video call", "verpasster sprachanruf", "verpasster videoanruf",
        "this message was deleted", "you deleted this message", "diese nachricht wurde gelöscht",
        "du hast diese nachricht gelöscht", "waiting for this message", "warten auf diese nachricht",
    ]

    static func isLetterOrDigit(_ u: Unicode.Scalar) -> Bool {
        switch u.properties.generalCategory {
        case .uppercaseLetter, .lowercaseLetter, .titlecaseLetter, .modifierLetter, .otherLetter, .decimalNumber: true
        default: false
        }
    }

    public static func decide(_ body: String) -> Decision {
        let t = Senders.normalised(body)   // also drops bidi marks WhatsApp puts before "📷 Photo"
        if t.isEmpty { return .skip("empty") }
        // No letter and no digit at all: emoji, punctuation or symbols only ("👍", "😂😂", "?!"). Nothing for the model to judge.
        // (Not CharacterSet.letters: it includes marks, so the emoji variation selector U+FE0F in "❤️" would count as a letter.)
        if !t.unicodeScalars.contains(where: isLetterOrDigit) {
            return .skip("emoji_only")
        }
        let s = SignalExtractor.extract(body: t, sender: "")
        // Any link or deterministic signal (money, gift card, code, personal data, callback, "new number"): a scam dressed
        // as a notice or tapback still gets checked (Aikido: sender-controlled text must not buy a skip).
        if !s.links.isEmpty || s.deterministic { return .check }
        let l = t.lowercased()
        // Tapbacks: a verb, then ONE matching double-quoted message, nothing else.
        let reaction = #"^(liked|loved|disliked|laughed at|emphasized|emphasised|questioned|reacted .{1,4} to|gefällt|hat|mag) [“"„][^“”"„]*[”"“]( mit .{1,4} markiert| markiert| hervorgehoben| gefallen)?$"#
        if l.range(of: reaction, options: .regularExpression) != nil { return .skip("reaction") }
        if banners.contains(where: { l.hasPrefix($0) }) { return .skip("system_notice") }
        // Short notices are whole bodies (optionally a trailing time or punctuation), never a prefix.
        if notices.contains(where: { l.range(of: "^" + NSRegularExpression.escapedPattern(for: $0) + #"[.!]?( \d{1,2}[:.]\d{2}( ?[ap]m)?)?$"#, options: .regularExpression) != nil }) {
            return .skip("system_notice")
        }
        let media = #"^(📷|🎥|🎤|📄|🎵|📍|👤|🖼️?|📎|gif|sticker)?\s*(\d+ )?(photos?|fotos?|videos?|audio|voice message|sprachnachricht|document|dokument|sticker|gif|location|live location|standort|live-standort|contact|kontakt|images?|bild(er)?|attachments?|anhang|anhänge|video ?call|sprachanruf)( omitted| weggelassen)?$"#
        if l.range(of: media, options: .regularExpression) != nil { return .skip("media_placeholder") }
        // iMessage lock-screen summaries: "Attachment: 1 Image", "Anhang: 2 Bilder".
        if l.range(of: #"^(attachment|anhang): \d+ \w+$"#, options: .regularExpression) != nil { return .skip("media_placeholder") }
        return .check
    }
}
