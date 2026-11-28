import Foundation

/// Group chats are never sent to the model (no group data in training); only the risky-link rule runs (CLAUDE.md §3).
public enum GroupDetection {
    /// The group's name when the notification trigger's fields show a group chat, else nil.
    public static func groupName(app: String, title: String?, subtitle: String?, sender: String) -> String? {
        nil // TODO(shape): filled from the real WhatsApp group trigger fields
    }
}
