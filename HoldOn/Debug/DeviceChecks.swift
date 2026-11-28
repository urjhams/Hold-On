import Foundation
import HoldOnCore

/// I1 device checks, started by launch arguments (-paritycheck, -demoscenarios) or the debug buttons.
/// Results go to runs.jsonl (no message text: ids, labels, levels only).
enum DeviceChecks {
    struct Case: Decodable { let id, app, sender: String; let history: [String]; let body, user, prompt: String; let mac_label: String? }

    static func cases() -> [Case] {
        guard let url = Bundle.main.url(forResource: "device_cases", withExtension: "jsonl"),
              let text = try? String(contentsOf: url, encoding: .utf8) else { return [] }
        return text.split(separator: "\n").compactMap { try? JSONDecoder().decode(Case.self, from: Data($0.utf8)) }
    }

    /// Prompt bytes vs ml/prompt.py, and labels vs the Mac replay of the SAME GGUF (llama-server, same grammar/greedy settings).
    static func parity() async -> String {
        guard let model = ModelLocator.current() else { return "no model" }
        let cs = cases()
        var promptOK = 0, labelOK = 0, labelN = 0
        for c in cs {
            let p = PromptBuilder.buildPrompt(app: c.app, sender: c.sender, history: c.history, body: c.body)
            let pOK = p == c.prompt
            if pOK { promptOK += 1 }
            var dev = "error"
            do { dev = try await LlamaClassifier.shared.classify(prompt: p, model: model).label }
            catch ClassifierError.tooLong { dev = "too_long" }
            catch { dev = "error" }
            let expected = c.mac_label ?? "too_long" // the Mac server refused the same over-long prompts
            labelN += 1
            if dev == expected { labelOK += 1 }
            RunLog.write(["event": "parity_case", "id": c.id, "prompt_ok": "\(pOK)", "device": dev, "mac": expected])
        }
        let summary = "prompt parity \(promptOK)/\(cs.count), label parity \(labelOK)/\(labelN) (model \(model.lastPathComponent))"
        RunLog.write(["event": "parity_summary", "summary": summary])
        return summary
    }

    /// Demo scenarios 1-4 (CLAUDE.md §9) through the REAL intent pipeline (pre-filter, history, model, signals, policy,
    /// notifications). Each scenario's thread is cleared first. Expected levels: 1 quiet, none, loud (quote = opener); 2 loud; 3 none, loud; 4 none.
    static func demoScenarios() async -> String {
        let steps = cases().filter { $0.id.hasPrefix("d") }
        let expected: [String: (AlertLevel, Bool)] = [
            "d1.0": (.quiet, true), "d1.1": (.quiet, false), "d1.2": (.loud, true), "d2.0": (.loud, true),
            "d3.0": (.none, false), "d3.1": (.loud, true), "d4.0": (.none, false),
        ]
        var cleared = Set<String>()
        var ok = 0
        for c in steps {
            let key = c.app + c.sender
            if !cleared.contains(key) { try? await CheckMessageIntent.history.clear(app: c.app, sender: c.sender); cleared.insert(key) }
            _ = await CheckMessageIntent.check(app: c.app, sender: c.sender, body: c.body)
            let st = await CheckMessageIntent.history.state(app: c.app, sender: c.sender)
            let last = st.messages.last
            let level = last?.level ?? .none
            let rose = (st.messages.dropLast().map(\.level).max() ?? .none) < level
            let (expLevel, expPost) = expected[c.id] ?? (.none, false)
            let pass = level == expLevel && rose == expPost
            if pass { ok += 1 }
            var f = ["event": "demo_step", "id": c.id, "level": "\(level)", "posted": "\(rose)", "expected": "\(expLevel)/\(expPost)", "pass": "\(pass)"]
            if c.id == "d1.2" { f["quote_is_opener"] = "\(st.firstRisky?.text == steps.first(where: { $0.id == "d1.0" })?.body)" }
            RunLog.write(f)
        }
        let summary = "demo scenarios \(ok)/\(steps.count) steps as expected"
        RunLog.write(["event": "demo_summary", "summary": summary])
        return summary
    }
}
