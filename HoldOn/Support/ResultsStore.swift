import Foundation
import HoldOnCore

/// Results list store (design/HANDOFF.md wiring note 1): one entry per intent run, INCLUDING skipped, group and
/// untrusted checks, newest first, capped. Holds message excerpts, so it is never logged; file protection as the history.
/// Contact data is never stored: only the opaque contact identifier, resolved to a name / saved number when the user
/// opens the detail screen (hard rule 8).
struct ResultEntry: Codable, Identifiable, Sendable {
    var row: DKResultRow
    var app: String            // normalised app, history key part
    var senderKey: String      // derived sender, history key part
    var contactID: String?     // section 6c saved-contact match (opaque identifier only)
    var id: String { row.id }
}

enum ResultsStore {
    static let cap = 50
    static var url: URL { FileProtection.appSupport.appendingPathComponent("results.json") }

    static func load() -> [ResultEntry] {
        guard let d = try? Data(contentsOf: url) else { return [] }
        return (try? JSONDecoder().decode([ResultEntry].self, from: d)) ?? []
    }

    /// Called inside the intent's mutex, so writes never race each other.
    static func add(_ e: ResultEntry) {
        let all = Array(([e] + load()).prefix(cap))
        guard let d = try? JSONEncoder().encode(all) else { return }
        try? d.write(to: url, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        BackupExclusion.apply(url)
    }

    static func clear() { try? FileManager.default.removeItem(at: url) }

    static func entry(_ id: String) -> ResultEntry? { load().first { $0.id == id } }

    static func makeRow(id: String = UUID().uuidString, sender: String, app: String, body: String, status: DKStatus, verdict: DKVerdict) -> DKResultRow {
        DKResultRow(id: id, sender: DKMap.sender(sender), app: DKMap.app(app), isGroup: false, date: Date(),
                    excerpt: DKNotificationCopy.excerpt(DKNotificationCopy.oneLine(body), 90), status: status, verdict: verdict)
    }
}
