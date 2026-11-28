import SwiftUI

@main
struct HoldOnApp: App {
    init() { FileProtection.applyAtLaunch() }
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
        }
        .padding()
        .task { if ProcessInfo.processInfo.arguments.contains("-autorun") { await classify() } }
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
            RunLog.write(["event": "done", "model": r.modelFile, "label": r.label, "backend": r.backend,
                          "prompt_tokens": "\(r.promptTokens)", "load_ms": String(format: "%.0f", r.loadMs),
                          "prompt_ms": String(format: "%.0f", r.promptMs), "total_ms": String(format: "%.0f", r.totalMs),
                          "footprint_before_mb": String(format: "%.0f", r.footprintBeforeMB),
                          "footprint_load_mb": String(format: "%.0f", r.footprintAfterLoadMB),
                          "footprint_peak_mb": String(format: "%.0f", r.footprintPeakMB),
                          "available_mb": String(format: "%.0f", r.availableMB)])
        } catch {
            self.error = "\(error)"
            RunLog.write(["event": "error", "model": model.lastPathComponent, "error": "\(error)"])
        }
    }
}
