import Foundation

/// Notification text helpers (CLAUDE.md §10). Pure, unit-tested.
public enum NotificationCopy {
    /// "DHL: DHL: Ihr Paket ..." -> the body often already starts with the sender name (brand SMS do this): don't repeat it.
    public static func senderLine(sender: String, excerpt: String) -> String {
        let s = Senders.normalised(sender), e = PromptBuilder.oneLine(excerpt)
        guard !s.isEmpty else { return e }
        for sep in [":", " -", " –", "|"] {
            let p = s + sep
            if e.lowercased().hasPrefix(p.lowercased()) || e.lowercased().hasPrefix("[" + s.lowercased() + "]") { return e }
        }
        return "\(s): \(e)"
    }
}
