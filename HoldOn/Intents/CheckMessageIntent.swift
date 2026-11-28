import AppIntents
import CryptoKit
import Foundation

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

    func perform() async throws -> some IntentResult & ReturnsValue<String> {
        let appName = Self.normalisedApp(app)
        guard let model = ModelLocator.current() else {
            RunLog.write(["event": "error", "source": "intent", "error": "no model file"])
            return .result(value: "error")
        }
        // "start" before loading: a start without "done" reveals a killed run (KB§7). No message text or raw sender in the log.
        RunLog.write(["event": "start", "source": "intent", "model": model.lastPathComponent, "app": appName,
                      "sender_hash": Self.shortHash(sender), "body_chars": "\(body.count)"])
        let prompt = PromptBuilder.buildPrompt(app: appName, sender: sender, history: [], body: body)
        do {
            let r = try await LlamaClassifier.shared.classify(prompt: prompt, model: model)
            RunLog.write(r.logFields(event: "done", source: "intent"))
            await Notifier.postDebug(label: r.label, totalMs: r.totalMs, sender: sender, body: body)
            return .result(value: r.label)
        } catch {
            RunLog.write(["event": "error", "source": "intent", "model": model.lastPathComponent, "error": "\(error)"])
            await Notifier.postDebug(label: "error", totalMs: 0, sender: sender, body: "\(error)")
            return .result(value: "error")
        }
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
