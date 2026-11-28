import Foundation

/// Rule pre-filter (CLAUDE.md §3): system notices, reactions and empty bodies never reach the model.
public enum PreFilter {
    public enum Decision: Equatable, Sendable { case check, skip(String) }

    public static func decide(_ body: String) -> Decision {
        let t = PromptBuilder.oneLine(body)
        if t.isEmpty { return .skip("empty") }
        let l = t.lowercased()
        // Tapbacks / reactions (iMessage EN + DE, WhatsApp): a verb, then a quoted message, nothing else.
        let reaction = #"^(liked|loved|disliked|laughed at|emphasized|emphasised|questioned|reacted .{1,4} to|gefällt|hat|mag) [“"„'‘].*[”"“'’]( mit .{1,4} markiert| markiert| hervorgehoben| gefallen)?$"#
        if l.range(of: reaction, options: .regularExpression) != nil { return .skip("reaction") }
        let notices = [
            "messages and calls are end-to-end encrypted", "nachrichten und anrufe sind ende-zu-ende-verschlüsselt",
            "missed voice call", "missed video call", "verpasster sprachanruf", "verpasster videoanruf",
            "this message was deleted", "you deleted this message", "diese nachricht wurde gelöscht",
            "du hast diese nachricht gelöscht", "waiting for this message", "warten auf diese nachricht",
        ]
        if notices.contains(where: { l.hasPrefix($0) }) { return .skip("system_notice") }
        let media = #"^(📷|🎥|🎤|📄|🎵|📍|👤|🖼️?|gif|sticker)?\s*(photo|foto|video|audio|voice message|sprachnachricht|document|dokument|sticker|gif|location|standort|contact|kontakt|image|bild)( omitted| weggelassen)?$"#
        if l.range(of: media, options: .regularExpression) != nil { return .skip("media_placeholder") }
        return .check
    }
}
