import Foundation
import os

/// One JSON line per event in Application Support/runs.jsonl (readable with devicectl), plus os.Logger.
/// A "start" line without a "done" line reveals a killed run (KB§7).
enum RunLog {
    static let logger = Logger(subsystem: "com.urjhams.HoldOn", category: "inference")
    static var url: URL { FileProtection.appSupport.appendingPathComponent("runs.jsonl") }

    /// Milliseconds, so message-to-warning time can be measured against the sender's clock.
    nonisolated(unsafe) static let iso: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter(); f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]; return f
    }()

    /// "Clear check history" also empties the run log (it holds check metadata, never message text).
    static func clear() { try? FileManager.default.removeItem(at: url) }

    static func write(_ fields: [String: String]) {
        var f = fields
        f["ts"] = Self.iso.string(from: Date())
        guard let data = try? JSONSerialization.data(withJSONObject: f, options: [.sortedKeys]),
              let line = String(data: data, encoding: .utf8) else { return }
        logger.info("\(line, privacy: .public)")
        let bytes = Data((line + "\n").utf8)
        if let h = try? FileHandle(forWritingTo: url) {
            defer { try? h.close() }
            _ = try? h.seekToEnd()
            try? h.write(contentsOf: bytes)
        } else {
            try? bytes.write(to: url, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        }
    }
}
