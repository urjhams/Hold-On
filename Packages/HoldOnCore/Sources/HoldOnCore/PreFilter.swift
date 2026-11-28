import Foundation

/// Rule pre-filter (CLAUDE.md §3): system notices, reactions and empty bodies never reach the model.
/// Never skips a body that carries a link, money or gift-card signal (a scam dressed as a notice or tapback still gets checked).
public enum PreFilter {
    public enum Decision: Equatable, Sendable { case check, skip(String) }

    static let banners = ["messages and calls are end-to-end encrypted", "nachrichten und anrufe sind ende-zu-ende-verschlüsselt"]
    static let notices = [
        "missed voice call", "missed video call", "verpasster sprachanruf", "verpasster videoanruf",
        "this message was deleted", "you deleted this message", "diese nachricht wurde gelöscht",
        "du hast diese nachricht gelöscht", "waiting for this message", "warten auf diese nachricht",
    ]

    public static func decide(_ body: String) -> Decision {
        let t = PromptBuilder.oneLine(body)
        if t.isEmpty { return .skip("empty") }
        let s = SignalExtractor.extract(body: t, sender: "")
        if !s.links.isEmpty || s.money || s.giftCard { return .check }
        let l = t.lowercased()
        // Tapbacks: a verb, then ONE matching double-quoted message, nothing else.
        let reaction = #"^(liked|loved|disliked|laughed at|emphasized|emphasised|questioned|reacted .{1,4} to|gefällt|hat|mag) [“"„][^“”"„]*[”"“]( mit .{1,4} markiert| markiert| hervorgehoben| gefallen)?$"#
        if l.range(of: reaction, options: .regularExpression) != nil { return .skip("reaction") }
        if banners.contains(where: { l.hasPrefix($0) }) { return .skip("system_notice") }
        // Short notices are whole bodies (optionally a trailing time or punctuation), never a prefix.
        if notices.contains(where: { l.range(of: "^" + NSRegularExpression.escapedPattern(for: $0) + #"[.!]?( \d{1,2}[:.]\d{2}( ?[ap]m)?)?$"#, options: .regularExpression) != nil }) {
            return .skip("system_notice")
        }
        let media = #"^(📷|🎥|🎤|📄|🎵|📍|👤|🖼️?|gif|sticker)?\s*(photo|foto|video|audio|voice message|sprachnachricht|document|dokument|sticker|gif|location|standort|contact|kontakt|image|bild)( omitted| weggelassen)?$"#
        if l.range(of: media, options: .regularExpression) != nil { return .skip("media_placeholder") }
        return .check
    }
}
