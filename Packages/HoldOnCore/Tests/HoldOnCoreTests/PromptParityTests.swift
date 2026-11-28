import Foundation
import Testing
@testable import HoldOnCore

/// Byte parity with ml/prompt.py (CLAUDE.md §5.3) on edge cases in shared/prompt_cases.jsonl.
@Suite struct PromptParityTests {
    struct Case: Decodable { let app, sender: String; let history: [String]; let body, user, prompt: String }

    static let cases: [Case] = {
        let url = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
            .appendingPathComponent("../../../../shared/prompt_cases.jsonl").standardized
        let text = (try? String(contentsOf: url, encoding: .utf8)) ?? ""
        return text.split(separator: "\n").compactMap { try? JSONDecoder().decode(Case.self, from: Data($0.utf8)) }
    }()

    @Test func fixtureLoaded() { #expect(Self.cases.count >= 10) }

    @Test(arguments: cases.indices) func byteIdentical(_ i: Int) {
        let c = Self.cases[i]
        #expect(PromptBuilder.userTurn(app: c.app, sender: c.sender, history: c.history, body: c.body) == c.user)
        #expect(PromptBuilder.buildPrompt(app: c.app, sender: c.sender, history: c.history, body: c.body) == c.prompt)
    }
}
