import Foundation

/// iOS labels an unknown number with a Siri suggestion ("Maybe: Lena") as soon as one message self-identifies, and the
/// notification trigger passes that as Sender. Such a sender is ALWAYS unknown; the name after the prefix is only a hint.
public enum SiriSuggestion {
    // "Maybe:" seen on the phone (EN). Others: iOS localisations of the same label, best effort (ponytail: extend when seen).
    static let prefixes = ["maybe:", "vielleicht:", "peut-être :", "peut-être:", "quizás:", "quizá:", "forse:", "misschien:",
                           "talvez:", "kanske:", "måske:", "kanskje:", "może:", "belki:"]

    /// "Maybe: Lena" -> "Lena"; nil when the sender is not a Siri suggestion.
    public static func hint(_ sender: String) -> String? {
        let s = Senders.normalised(sender).replacingOccurrences(of: "\u{00A0}", with: " ")
        let l = s.lowercased()
        guard let p = prefixes.first(where: { l.hasPrefix($0) }) else { return nil }
        let rest = s.dropFirst(p.count).trimmingCharacters(in: .whitespaces)
        return rest.isEmpty ? nil : rest
    }
}

/// Section 6b continuity across the iOS rename: a "Maybe: X" message belongs to the most recent unknown-number thread
/// (7 days) in which a message SELF-IDENTIFIED as X. The claimed name comes from the message text, never from contacts
/// (hard rule 8). No such thread: the sender's own key ("Maybe: X"), still an unknown sender.
public enum SenderContinuity {
    public enum Source: String, Sendable { case asIs = "as_is", thread, maybeKey = "maybe_key" }

    public static func resolve(sender: String, threads: [(sender: String, state: SenderState)], now: Date = Date()) -> (sender: String, source: Source) {
        guard let hint = SiriSuggestion.hint(sender) else { return (sender, .asIs) }
        let h = ContactClaims.words(hint)
        let best = threads
            .filter { SiriSuggestion.hint($0.sender) == nil && SignalExtractor.senderKind($0.sender) == .unknown }
            .compactMap { t -> (String, Date)? in
                let recent = t.state.messages.filter { now.timeIntervalSince($0.date) <= HistoryStore.maxAge }
                guard let last = recent.last,
                      recent.contains(where: { m in ContactClaims.selfIdentifiedNames(in: m.text).contains { matches(h, ContactClaims.words($0)) } })
                else { return nil }
                return (t.sender, last.date)
            }
            .max { $0.1 < $1.1 }
        if let best { return (best.0, .thread) }
        return (Senders.normalised(sender), .maybeKey)
    }

    /// "Lena" ~ "Lena", "Michael" ~ "Michael Brandt": one is a prefix of the other, word by word.
    static func matches(_ a: [String], _ b: [String]) -> Bool {
        guard !a.isEmpty, !b.isEmpty else { return false }
        let n = min(a.count, b.count)
        return Array(a.prefix(n)) == Array(b.prefix(n))
    }
}
