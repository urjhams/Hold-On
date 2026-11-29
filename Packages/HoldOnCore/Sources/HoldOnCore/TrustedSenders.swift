import Foundation

/// "Trust this sender": a list of exact app + sender keys the user marked genuine. On this phone only, file protection,
/// never sent anywhere. Effect: AlertPolicy.level(trustedSender:).
public struct TrustedSender: Codable, Hashable, Sendable, Identifiable {
    public var app: String
    public var sender: String
    public var added: Date
    public var id: String { app + "|" + sender }
    public init(app: String, sender: String, added: Date = Date()) { self.app = app; self.sender = sender; self.added = added }
}

public struct TrustedSenders: Sendable {
    public let url: URL
    public init(url: URL) { self.url = url }

    /// Not offered for impersonation results, group chats, or shared / unresolved keys ("No Name", "Maybe: Lena"):
    /// those keys can belong to any stranger.
    public static func canOffer(sender: String, isGroup: Bool, isImpersonation: Bool) -> Bool {
        !isGroup && !isImpersonation && !SignalExtractor.isPlaceholder(sender) && SiriSuggestion.hint(sender) == nil
    }

    public func all() -> [TrustedSender] {
        guard let d = try? Data(contentsOf: url) else { return [] }
        return (try? JSONDecoder().decode([TrustedSender].self, from: d)) ?? []
    }

    public func contains(app: String, sender: String) -> Bool { all().contains { $0.app == app && $0.sender == sender } }

    public func add(app: String, sender: String) throws {
        guard Self.canOffer(sender: sender, isGroup: false, isImpersonation: false), !contains(app: app, sender: sender) else { return }
        try save(all() + [TrustedSender(app: app, sender: sender)])
    }

    public func remove(id: String) throws { try save(all().filter { $0.id != id }) }

    private func save(_ list: [TrustedSender]) throws {
        let d = try JSONEncoder().encode(list)
        #if os(iOS)
        try d.write(to: url, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        #else
        try d.write(to: url, options: [.atomic])
        #endif
        BackupExclusion.apply(url)
    }
}
