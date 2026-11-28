import Foundation

/// Which sender string the check uses (CLAUDE.md §3 trigger input: app, title, subtitle, body).
/// The iOS 27 trigger passes Sender = "No Name" for an unknown number, while the notification Title shows the number.
/// Prefer a real number from Title: it gives the stranger their OWN history key and switches off the v1 stand-in
/// (the stand-in replaces placeholders only). A Title is used only when it is unknown-shaped (number, email, "~Name"):
/// a name-like Title next to "No Name" must never turn a stranger into a "contact".
public enum SenderDerivation {
    public enum Source: String, Sendable { case sender, titleNumber = "title_number", titleUnknownShape = "title_unknown_shape", placeholder }

    static let phone = #"\+?\d(?:[\s()./-]{0,2}\d){6,}"#

    public static func phoneNumber(in text: String?) -> String? {
        guard let t = text.map(Senders.normalised), let r = t.range(of: phone, options: .regularExpression) else { return nil }
        return String(t[r])
    }

    public static func derive(sender: String, title: String?) -> (sender: String, source: Source) {
        guard SignalExtractor.isPlaceholder(sender) else { return (sender, .sender) }
        if let n = phoneNumber(in: title) { return (n, .titleNumber) }
        if let t = title.map(Senders.normalised), !t.isEmpty, !SignalExtractor.isPlaceholder(t),
           t.hasPrefix("~") || t.contains("@") {
            return (t, .titleUnknownShape)
        }
        return (sender, .placeholder)
    }
}
