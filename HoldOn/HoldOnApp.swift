import HoldOnCore
import SwiftUI

@main
struct HoldOnApp: App {
    init() {
        FileProtection.applyAtLaunch()
        Notifier.installDelegate()
    }
    var body: some Scene {
        WindowGroup { ContentView() }
    }
}

/// A1: classify one hard-coded message with the stock model; show label and timings.
struct ContentView: View {
    // ponytail: hard-coded A1 sample; the intent passes real messages from A2 on.
    static let sample = (app: "WhatsApp", sender: "+49 1534 1234567", history: [String](),
                         body: "Hallo Mama, das ist meine neue Nummer. Kannst du mir heute noch 500 € überweisen? Ist dringend")

    @State private var result: Classification?
    @State private var error: String?
    @State private var running = false
    @State private var notifStatus = ""
    @AppStorage(Notifier.debugKey) private var debugEveryCheck = false
    @State private var checkResult = ""

    var body: some View {
        VStack(spacing: 16) {
            Text("Hold On").font(.largeTitle.bold())
            Text(Self.sample.body).font(.callout).padding().background(.quaternary, in: .rect(cornerRadius: 12))
            Button(running ? "Checking…" : "Classify") { Task { await classify() } }
                .buttonStyle(.borderedProminent).disabled(running)
            if let r = result {
                Text(r.label).font(.title.bold().monospaced())
                Grid(alignment: .leading) {
                    row("backend", r.backend); row("model", r.modelFile)
                    row("load", String(format: "%.0f ms", r.loadMs)); row("total", String(format: "%.0f ms", r.totalMs))
                    row("tokens", "\(r.promptTokens)"); row("footprint peak", String(format: "%.0f MB", r.footprintPeakMB))
                }.font(.caption.monospaced())
            }
            if let error { Text(error).foregroundStyle(.red).font(.caption) }
            Divider()
            Toggle("Debug: notify every check", isOn: $debugEveryCheck).font(.caption)
            HStack {
                Button("Parity check") { Task { checkResult = "running…"; checkResult = await DeviceChecks.parity() } }
                Button("Demo scenarios") { Task { checkResult = "running…"; checkResult = await DeviceChecks.demoScenarios() } }
                Button("Contacts probe") { Task { checkResult = "contacts: " + (await ContactsProbe.requestAccess()) + " · " + (ContactsProbe.probe()["result"] ?? "?") } }
                Button("Reset history") {
                    Task { do { try await CheckMessageIntent.history.clearAll(); checkResult = "history cleared" } catch { checkResult = "reset failed: \(error)" } }
                }
            }.buttonStyle(.bordered).font(.caption).disabled(running)
            if !checkResult.isEmpty { Text(checkResult).font(.caption.monospaced()) }
            Text(notifStatus).font(.caption).foregroundStyle(.secondary)
            Button("Test notification") {
                Task { await Notifier.postDebug(label: "test", totalMs: 0, sender: "Hold On", body: "Notifications work."); notifStatus = await Notifier.status() }
            }.buttonStyle(.bordered)
        }
        .padding()
        .task {
            _ = await Notifier.requestAuthorization() // first foreground launch asks; later launches return the stored answer
            notifStatus = await Notifier.status()
            let args = ProcessInfo.processInfo.arguments
            if args.contains("-autorun") { await classify() }
            if args.contains("-paritycheck") { checkResult = await DeviceChecks.parity() }
            if args.contains("-demoscenarios") { checkResult = await DeviceChecks.demoScenarios() }
        }
    }

    private func row(_ k: String, _ v: String) -> some View {
        GridRow { Text(k).foregroundStyle(.secondary); Text(v) }
    }

    private func classify() async {
        running = true; defer { running = false }
        guard let model = ModelLocator.current() else { error = "no model file"; return }
        let s = Self.sample
        let prompt = PromptBuilder.buildPrompt(app: s.app, sender: s.sender, history: s.history, body: s.body)
        RunLog.write(["event": "start", "model": model.lastPathComponent])
        do {
            let r = try await LlamaClassifier.shared.classify(prompt: prompt, model: model)
            result = r; error = nil
            RunLog.write(r.logFields(event: "done", source: "app"))
        } catch {
            self.error = "\(error)"
            RunLog.write(["event": "error", "model": model.lastPathComponent, "error": "\(error)"])
        }
    }
}
