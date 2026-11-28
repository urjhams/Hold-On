import Foundation

public enum AlertLevel: Int, Codable, Comparable, Sendable {
    case none = 0, quiet = 1, loud = 2
    public static func < (a: AlertLevel, b: AlertLevel) -> Bool { a.rawValue < b.rawValue }
}

public struct StoredMessage: Codable, Equatable, Sendable {
    public var text: String
    public var date: Date
    public init(text: String, date: Date) { self.text = text; self.date = date }
}

public struct SenderState: Codable, Equatable, Sendable {
    public var messages: [StoredMessage] = []
    public var level: AlertLevel = .none
    public var firstRisky: StoredMessage?
    public init() {}
}

/// Per-sender history (CLAUDE.md §3, §5.4): key = app + sender, last 4 messages within 7 days,
/// plus the sender's alert level and the message that first made the thread risky.
/// Stored in one JSON file, readable while locked (KB§13).
public actor HistoryStore {
    public static let maxMessages = 4
    public static let maxAge: TimeInterval = 7 * 24 * 3600

    private let url: URL
    private var cache: [String: SenderState]?

    public init(url: URL) { self.url = url }

    public static func key(app: String, sender: String) -> String { "\(app)\u{1F}\(PromptBuilder.oneLine(sender))" }

    /// Earlier messages (oldest first) and state, pruned to 7 days / 4 messages. An empty thread resets the level.
    public func state(app: String, sender: String, now: Date = Date()) -> SenderState {
        Self.pruned(load()[Self.key(app: app, sender: sender)] ?? SenderState(), now: now)
    }

    public func record(app: String, sender: String, body: String, level: AlertLevel, now: Date = Date()) throws {
        var all = load()
        let k = Self.key(app: app, sender: sender)
        var s = Self.pruned(all[k] ?? SenderState(), now: now)
        let msg = StoredMessage(text: body, date: now)
        if level > .none, s.firstRisky == nil { s.firstRisky = msg }
        s.level = max(s.level, level)
        s.messages.append(msg)
        s.messages = Array(s.messages.suffix(Self.maxMessages))
        all[k] = s
        for (key, v) in all where v.messages.isEmpty { all[key] = nil }
        cache = all
        try save(all)
    }

    static func pruned(_ s: SenderState, now: Date) -> SenderState {
        var s = s
        s.messages = Array(s.messages.filter { now.timeIntervalSince($0.date) <= maxAge }.suffix(maxMessages))
        if s.messages.isEmpty { return SenderState() } // ponytail: level decays with the thread; per-sender level history if needed later
        if let f = s.firstRisky, now.timeIntervalSince(f.date) > maxAge { s.firstRisky = nil }
        return s
    }

    private func load() -> [String: SenderState] {
        if let cache { return cache }
        let decoded = (try? Data(contentsOf: url)).flatMap { try? Self.decoder.decode([String: SenderState].self, from: $0) } ?? [:]
        cache = decoded
        return decoded
    }

    private func save(_ all: [String: SenderState]) throws {
        try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        #if os(iOS)
        try Self.encoder.encode(all).write(to: url, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        #else
        try Self.encoder.encode(all).write(to: url, options: [.atomic])
        #endif
    }

    private static let encoder: JSONEncoder = { let e = JSONEncoder(); e.dateEncodingStrategy = .secondsSince1970; return e }()
    private static let decoder: JSONDecoder = { let d = JSONDecoder(); d.dateDecodingStrategy = .secondsSince1970; return d }()
}
