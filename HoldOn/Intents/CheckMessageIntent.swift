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

    func perform() async throws -> some IntentResult & ReturnsValue<String> {
        .result(value: await Self.check(app: app, sender: sender, body: body))
    }

    /// pre-filter -> history -> prompt -> model -> signals -> policy -> history update -> notification.
    static func check(app rawApp: String, sender: String, body: String, now: Date = Date()) async -> String {
        let app = normalisedApp(rawApp)
        let base = ["source": "intent", "app": app, "sender_hash": shortHash(sender), "body_chars": "\(body.count)"]
        if case .skip(let why) = PreFilter.decide(body) {
            RunLog.write(base.merging(["event": "skip", "reason": why]) { $1 })
            return "skip"
        }
        guard let model = ModelLocator.current() else {
            RunLog.write(base.merging(["event": "error", "error": "no model file"]) { $1 })
            return "error"
        }
        // "start" before loading: a start without "done" reveals a killed run (KB§7). No message text or raw sender in the log.
        RunLog.write(base.merging(["event": "start", "model": model.lastPathComponent]) { $1 })
        let state = await history.state(app: app, sender: sender, now: now)
        let prompt = PromptBuilder.buildPrompt(app: app, sender: sender, history: state.messages.map(\.text), body: body)
        do {
            let r = try await LlamaClassifier.shared.classify(prompt: prompt, model: model)
            let label = Label(rawValue: r.label) ?? .normal
            let signals = SignalExtractor.extract(body: body, sender: sender)
            let d = AlertPolicy.decide(label: label, signals: signals, body: body, state: state)
            try? await history.record(app: app, sender: sender, body: body, level: d.level, now: now)
            var fields = r.logFields(event: "done", source: "intent").merging(base) { a, _ in a }
            fields["history_n"] = "\(state.messages.count)"
            fields["prev_level"] = "\(state.level)"
            fields["level"] = "\(d.level)"
            fields["reason"] = d.reason.rawValue
            fields["posted"] = "\(d.post)"
            fields["signals"] = signalSummary(signals)
            RunLog.write(fields)
            if d.post { await Notifier.postAlert(level: d.level, reason: d.reason, label: label, sender: sender, body: body, quote: d.quote) }
            if Notifier.debugEveryCheck { await Notifier.postDebug(label: "\(r.label) → \(d.level)", totalMs: r.totalMs, sender: sender, body: body) }
            return r.label
        } catch {
            RunLog.write(base.merging(["event": "error", "model": model.lastPathComponent, "error": "\(error)"]) { $1 })
            if Notifier.debugEveryCheck { await Notifier.postDebug(label: "error", totalMs: 0, sender: sender, body: "\(error)") }
            return "error"
        }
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

    static func shortHash(_ s: String) -> String {
        SHA256.hash(data: Data(s.utf8)).prefix(4).map { String(format: "%02x", $0) }.joined()
    }
}

struct HoldOnShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(intent: CheckMessageIntent(), phrases: ["Check message with \(.applicationName)"],
                    shortTitle: "Check Message", systemImageName: "exclamationmark.shield")
    }
}
