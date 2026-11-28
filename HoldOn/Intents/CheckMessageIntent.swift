import AppIntents
import CryptoKit
import Foundation
import HoldOnCore

/// Called by the Shortcuts automation "When I receive a notification from Messages/WhatsApp".
/// Lives in the MAIN app target (KB§7): extensions cannot hold a ~170 MB model.
struct CheckMessageIntent: AppIntent {
    static let title: LocalizedStringResource = "Check Message"
    static let description = IntentDescription("Checks an incoming message on this iPhone. Nothing leaves the device.")
    /// Replacement for the deprecated openAppWhenRun = false: run without opening the app.
    static let supportedModes: IntentModes = .background

    @Parameter(title: "App", default: "Messages") var app: String
    @Parameter(title: "Sender", default: "Unknown") var sender: String
    @Parameter(title: "Message") var body: String

    static let history = HistoryStore(url: FileProtection.appSupport.appendingPathComponent("history.json"))
    /// v1 stopgap: the iOS 27 trigger passes "No Name" for an unknown number, but model v1 was trained on numbers.
    /// Replayed on all 159 unknown-sender rows of local_test v2: a fixed reserved fictional number keeps scam recall equal
    /// to real numbers (65 of 66 loud) while "No Name" lost 2. Model input only: sender kind (unknown) and history key are unchanged.
    /// Data v2 trains on the literal "No Name"; switch this off for v2.
    static let modelSenderForPlaceholder: String? = "+44 7700 900000"

    static func modelSender(_ sender: String) -> String {
        guard SignalExtractor.isPlaceholder(sender), let p = modelSenderForPlaceholder else { return sender }
        return p
    }

    /// One check at a time: two messages from one sender arriving together must see each other's history.
    static let mutex = AsyncMutex()

    func perform() async throws -> some IntentResult & ReturnsValue<String> {
        .result(value: await Self.check(app: app, sender: sender, body: body))
    }

    /// pre-filter -> history -> prompt -> model -> signals -> policy -> history update -> notification.
    static func check(app rawApp: String, sender: String, body: String, now: Date = Date()) async -> String {
        await mutex.lock()
        defer { Task { await mutex.unlock() } }
        return await checkLocked(app: rawApp, sender: sender, body: body, now: now)
    }

    private static func checkLocked(app rawApp: String, sender: String, body: String, now: Date) async -> String {
        let app = normalisedApp(rawApp)
        let base = ["source": "intent", "app": app, "sender_hash": shortHash(sender), "body_chars": "\(body.count)",
                    "sender_kind": SignalExtractor.senderKind(sender).rawValue,
                    "sender_placeholder": "\(SignalExtractor.isPlaceholder(sender))"]
        if case .skip(let why) = PreFilter.decide(body) {
            RunLog.write(base.merging(["event": "skip", "reason": why]) { $1 })
            return "skip"
        }
        let signals = SignalExtractor.extract(body: body, sender: sender)
        let state = await history.state(app: app, sender: sender, now: now)
        guard let model = ModelLocator.current() else {
            RunLog.write(base.merging(["event": "error", "error": "no model file"]) { $1 })
            await safetyRuleOnly(app: app, sender: sender, body: body, signals: signals, state: state, now: now)
            return "error"
        }
        // "start" before loading: a start without "done" reveals a killed run (KB§7). No message text or raw sender in the log.
        RunLog.write(base.merging(["event": "start", "model": model.lastPathComponent]) { $1 })
        do {
            var r: Classification
            do {
                r = try await LlamaClassifier.shared.classify(
                    prompt: PromptBuilder.buildPrompt(app: app, sender: modelSender(sender), history: state.messages.map(\.text), body: body), model: model)
            } catch ClassifierError.tooLong where !state.messages.isEmpty {
                // Long new message + full history: retry once without history before giving up.
                r = try await LlamaClassifier.shared.classify(
                    prompt: PromptBuilder.buildPrompt(app: app, sender: modelSender(sender), history: [], body: body), model: model)
            }
            let label = Label(rawValue: r.label) ?? .normal
            let d = AlertPolicy.decide(label: label, signals: signals, body: body, state: state, sharedSender: SignalExtractor.isPlaceholder(sender))
            try? await history.record(app: app, sender: sender, body: body, level: d.level, now: now)
            var fields = r.logFields(event: "done", source: "intent").merging(base) { a, _ in a }
            fields["history_n"] = "\(state.messages.count)"
            fields["prev_level"] = "\(state.level)"
            fields["level"] = "\(d.level)"
            fields["reason"] = d.reason.rawValue
            fields["posted"] = "\(d.post)"
            fields["signals"] = signalSummary(signals)
            RunLog.write(fields)
            if d.post { await Notifier.postAlert(level: d.level, reason: d.reason, label: label, sender: sender, senderKind: signals.senderKind, body: body, quote: d.quote) }
            if Notifier.debugEveryCheck { await Notifier.postDebug(label: "\(r.label) → \(d.level)", totalMs: r.totalMs, sender: sender, body: body) }
            return r.label
        } catch {
            RunLog.write(base.merging(["event": "error", "model": model.lastPathComponent, "error": "\(error)"]) { $1 })
            await safetyRuleOnly(app: app, sender: sender, body: body, signals: signals, state: state, now: now)
            if Notifier.debugEveryCheck { await Notifier.postDebug(label: "error", totalMs: 0, sender: sender, body: "\(error)") }
            return "error"
        }
    }

    /// The deterministic safety rule is a second line of defence: it still runs when the model cannot (CLAUDE.md §6, §11).
    private static func safetyRuleOnly(app: String, sender: String, body: String, signals: Signals, state: SenderState, now: Date) async {
        let d = AlertPolicy.decide(label: .normal, signals: signals, body: body, state: state, sharedSender: SignalExtractor.isPlaceholder(sender))
        try? await history.record(app: app, sender: sender, body: body, level: d.level, now: now)
        RunLog.write(["event": "fallback", "source": "intent", "level": "\(d.level)", "reason": d.reason.rawValue, "posted": "\(d.post)"])
        if d.post { await Notifier.postAlert(level: d.level, reason: d.reason, label: .normal, sender: sender, senderKind: signals.senderKind, body: body, quote: d.quote) }
    }

    static func signalSummary(_ s: Signals) -> String {
        var parts = ["sender:\(s.senderKind.rawValue)"]
        if s.hasRiskyLink { parts.append("risky_link:" + s.links.flatMap(\.shapes).joined(separator: "+")) }
        else if !s.links.isEmpty { parts.append("link") }
        if s.money { parts.append("money") }
        if s.giftCard { parts.append("gift_card") }
        if s.codeRequest { parts.append("code_request") }
        return parts.joined(separator: ",")
    }

    static func normalisedApp(_ raw: String) -> String {
        raw.lowercased().contains("whatsapp") ? "WhatsApp" : "Messages" // Messages, iMessage, SMS, com.apple.MobileSMS
    }

    /// Keyed hash (per-install random key, never logged): log lines can group by sender without being reversible by brute force.
    static func shortHash(_ s: String) -> String {
        let mac = HMAC<SHA256>.authenticationCode(for: Data(Senders.normalised(s).utf8), using: logKey)
        return Data(mac).prefix(8).map { String(format: "%02x", $0) }.joined()
    }

    static let logKey: SymmetricKey = {
        let url = FileProtection.appSupport.appendingPathComponent("log.key")
        if let d = try? Data(contentsOf: url), d.count == 32 { return SymmetricKey(data: d) }
        let k = SymmetricKey(size: .bits256)
        let data = k.withUnsafeBytes { Data($0) }
        try? FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? data.write(to: url, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        return k
    }()
}

struct HoldOnShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(intent: CheckMessageIntent(), phrases: ["Check message with \(.applicationName)"],
                    shortTitle: "Check Message", systemImageName: "exclamationmark.shield")
    }
}
