import Foundation

public enum AlertLevel: Int, Codable, Comparable, Sendable {
    case none = 0, quiet = 1, loud = 2
    public static func < (a: AlertLevel, b: AlertLevel) -> Bool { a.rawValue < b.rawValue }
}

public struct StoredMessage: Codable, Equatable, Sendable {
    public var text: String
    public var date: Date
    public var level: AlertLevel
    public init(text: String, date: Date, level: AlertLevel = .none) { self.text = text; self.date = date; self.level = level }
    public init(from d: Decoder) throws {
        let c = try d.container(keyedBy: CodingKeys.self)
        text = try c.decode(String.self, forKey: .text)
        date = try c.decode(Date.self, forKey: .date)
        level = try c.decodeIfPresent(AlertLevel.self, forKey: .level) ?? .none
    }
}

/// A sender's thread: the last 4 messages within 7 days. Level and quote are DERIVED from that window,
/// so a risky message that ages out stops holding the level up (a later scam alerts again).
public struct SenderState: Codable, Equatable, Sendable {
    public var messages: [StoredMessage] = []
    public init(messages: [StoredMessage] = []) { self.messages = messages }
    public var level: AlertLevel { messages.map(\.level).max() ?? .none }
    /// The message that first made the thread risky (for the loud alert's quote).
    public var firstRisky: StoredMessage? { messages.first { $0.level > .none } }
}

public enum HistoryError: Error { case unreadable(String) }

/// Per-sender history (CLAUDE.md §3, §5.4): key = app + sender. One JSON file, readable while locked (KB§13).
public actor HistoryStore {
    public static let maxMessages = 4
    public static let maxAge: TimeInterval = 7 * 24 * 3600
    /// The trigger passes "No Name" for every unknown number, so all strangers share one key: keep only the last hour there.
    public static let placeholderMaxAge: TimeInterval = 60 * 60

    static func maxAge(for sender: String) -> TimeInterval {
        SignalExtractor.isPlaceholder(sender) ? placeholderMaxAge : maxAge
    }

    private let url: URL
    private var cache: [String: SenderState]?

    public init(url: URL) { self.url = url }

    public static func key(app: String, sender: String) -> String { "\(app)\u{1F}\(Senders.normalised(sender))" }

    /// Earlier messages (oldest first), pruned to 7 days / 4 messages. An unreadable file reads as empty but is never overwritten.
    public func state(app: String, sender: String, now: Date = Date()) -> SenderState {
        Self.pruned((try? load())?[Self.key(app: app, sender: sender)] ?? SenderState(), now: now, maxAge: Self.maxAge(for: sender))
    }

    public func record(app: String, sender: String, body: String, level: AlertLevel, now: Date = Date()) throws {
        var all = try load() // throws on an unreadable/undecodable file: never overwrite other senders' history
        let k = Self.key(app: app, sender: sender)
        var s = Self.pruned(all[k] ?? SenderState(), now: now, maxAge: Self.maxAge(for: sender))
        s.messages.append(StoredMessage(text: body, date: now, level: level))
        s.messages = Array(s.messages.suffix(Self.maxMessages))
        all[k] = s
        for (key, v) in all where Self.pruned(v, now: now, maxAge: Self.maxAge).messages.isEmpty { all[key] = nil }
        cache = all
        try save(all)
    }

    /// Every thread of one app (pruned), for sender continuity across the iOS "Maybe: X" rename.
    public func threads(app: String, now: Date = Date()) -> [(sender: String, state: SenderState)] {
        let prefix = app + "\u{1F}"
        return ((try? load()) ?? [:]).compactMap { k, v in
            guard k.hasPrefix(prefix) else { return nil }
            let sender = String(k.dropFirst(prefix.count))
            let s = Self.pruned(v, now: now, maxAge: Self.maxAge(for: sender))
            return s.messages.isEmpty ? nil : (sender, s)
        }
    }

    /// Forget one sender's thread (demo/debug runs only).
    public func clear(app: String, sender: String) throws {
        var all = try load()
        all[Self.key(app: app, sender: sender)] = nil
        cache = all
        try save(all)
    }

    static func pruned(_ s: SenderState, now: Date, maxAge: TimeInterval) -> SenderState {
        SenderState(messages: Array(s.messages.filter { now.timeIntervalSince($0.date) <= maxAge }.suffix(maxMessages)))
    }

    /// Forget every thread (debug "Reset history" button, before each demo scenario).
    public func clearAll() throws {
        cache = [:]
        try save([:])
    }

    private func load() throws -> [String: SenderState] {
        if let cache { return cache }
        let data: Data
        do { data = try Data(contentsOf: url) }
        catch let e as CocoaError where e.code == .fileReadNoSuchFile { cache = [:]; return [:] }
        catch { throw HistoryError.unreadable("read: \(error)") }
        do {
            let decoded = try Self.decoder.decode([String: SenderState].self, from: data)
            cache = decoded
            return decoded
        } catch { throw HistoryError.unreadable("decode: \(error)") }
    }

    private func save(_ all: [String: SenderState]) throws {
        try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        #if os(iOS)
        try Self.encoder.encode(all).write(to: url, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        #else
        try Self.encoder.encode(all).write(to: url, options: [.atomic])
        #endif
        BackupExclusion.apply(url)
    }

    private static let encoder: JSONEncoder = { let e = JSONEncoder(); e.dateEncodingStrategy = .secondsSince1970; return e }()
    private static let decoder: JSONDecoder = { let d = JSONDecoder(); d.dateDecodingStrategy = .secondsSince1970; return d }()
}

/// Async mutex: serialises state -> classify -> decide -> record so two messages from one sender
/// arriving together see each other's history (review finding).
public actor AsyncMutex {
    private var busy = false
    private var waiters: [CheckedContinuation<Void, Never>] = []
    public init() {}
    public func lock() async {
        if !busy { busy = true; return }
        await withCheckedContinuation { waiters.append($0) } // ownership is handed over by unlock()
    }
    public func unlock() {
        if waiters.isEmpty { busy = false } else { waiters.removeFirst().resume() }
    }
}
