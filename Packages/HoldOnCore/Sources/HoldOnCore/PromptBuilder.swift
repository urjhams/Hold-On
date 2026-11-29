import Foundation

/// The model input, ported from ml/prompt.py (`user_turn` + `chat_prompt`). The single place prompts are built.
/// Must stay byte-identical to the distil training prompt (CLAUDE.md §5.3); the parity test comes from ml/.
public enum PromptBuilder {
    /// distil task_description (ml/job/job_description.json), sent verbatim as the system message.
    public static let systemPrompt = """
Label the risk of a text conversation at its newest message. First match wins:
impersonation: pretends to be someone the user knows (family, boss, friend) to get money, codes or gift cards, now or earlier.
phishing: otherwise asks for credentials, codes, personal data, a login link, or a callback about an account, payment or parcel.
money_bait: otherwise promises easy profit, a prize or a too-well-paid job, often for a fee.
suspicious: otherwise a concrete red flag: unexplained link, premium number with no reason, move to another app, stranger's "is this X?" or "we met at" opener, new-number family or boss claim with no request yet. Not for mere uncertainty.
normal: no red flags. Real login codes, real delivery notices, ordinary requests from contacts.
A saved contact can be hacked; a brand ID can be spoofed. A new-number thread turns impersonation once it asks for money, codes or a transfer.
Sender: name = saved contact; number, email or ~Name = unknown.
Answer with the label only.
"""
    public static let header = "Previous messages from this sender (oldest first, may be empty):"
    public static let itemCap = 240, totalCap = 480, maxHistory = 4

    public static func buildPrompt(app: String, sender: String, history: [String], body: String) -> String {
        "<|im_start|>system\n\(systemPrompt)<|im_end|>\n"
            + "<|im_start|>user\n\(userTurn(app: app, sender: sender, history: history, body: body))<|im_end|>\n"
            + "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    }

    public static func userTurn(app: String, sender: String, history: [String], body: String) -> String {
        var lines = ["App: \(stripSpecialTokens(app))", "Sender: \(oneLine(stripSpecialTokens(sender)))", header]
        lines += historyLines(history.map(stripSpecialTokens)).map { "- \($0)" }
        lines.append("New message: \(oneLine(stripSpecialTokens(body)))")
        return lines.joined(separator: "\n")
    }

    /// Chat-template control tokens (Qwen3: <|im_start|>, <|im_end|>, <|endoftext|>, <|fim_…|>, <think>, <tool_call>, …)
    /// removed from untrusted text, so a message cannot forge a turn of the prompt (Aikido: ChatML injection).
    /// Training text never contained them, so prompt parity is unchanged. Same rule in ml/prompt.py.
    static let specialTokenPattern = #"<\|[A-Za-z0-9_]{1,40}\|>|</?(?:think|tool_call|tool_response)>"#
    public static func stripSpecialTokens(_ s: String) -> String {
        s.replacingOccurrences(of: specialTokenPattern, with: "", options: .regularExpression)
    }

    /// Collapse whitespace runs (incl. newlines) to one space and trim (Python re \s+).
    public static func oneLine(_ s: String) -> String {
        s.split(whereSeparator: { $0.unicodeScalars.allSatisfy { CharacterSet.whitespacesAndNewlines.contains($0) } })
            .joined(separator: " ")
    }

    /// Cut to `limit` Unicode code points; a cut line ends in "…" (code points, not graphemes, KB§2).
    public static func cap(_ s: String, _ limit: Int = itemCap) -> String {
        let scalars = Array(s.unicodeScalars)
        guard scalars.count > limit else { return s }
        var out = String.UnicodeScalarView(scalars.prefix(limit - 1))
        out.append("…")
        return String(out)
    }

    public static func historyLines(_ history: [String]) -> [String] {
        var items = Array(history.filter { !oneLine($0).isEmpty }.map { cap(oneLine($0)) }.suffix(maxHistory))
        while !items.isEmpty, items.reduce(0, { $0 + $1.unicodeScalars.count }) > totalCap {
            items.removeFirst() // oldest dropped first
        }
        return items
    }
}
