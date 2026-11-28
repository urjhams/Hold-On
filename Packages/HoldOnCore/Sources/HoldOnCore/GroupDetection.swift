import Foundation

/// Group chats are never sent to the model (no group data in training); only the risky-link rule runs (CLAUDE.md §3).
public enum GroupDetection {
    /// The group's name when the notification trigger's fields show a group chat, else nil.
    /// Real WhatsApp shape (phone log, 23:04): Title = Sender = member name, Subtitle = group name; 1:1 chats pass an
    /// empty Subtitle. Messages never passed a Subtitle in any run, so Messages groups are not detected (README known limit).
    public static func groupName(app: String, title: String?, subtitle: String?, sender: String) -> String? {
        guard app.lowercased().contains("whatsapp"),
              let g = subtitle?.trimmingCharacters(in: .whitespacesAndNewlines), !g.isEmpty else { return nil }
        return g
    }
}
