"""Written reference for the model input (CLAUDE.md §5.3-5.4, KA§1).
The Swift app must produce byte-identical strings (parity test).
"""
import re

LABELS = ("impersonation", "phishing", "money_bait", "suspicious", "normal")
HEADER = "Previous messages from this sender (oldest first, may be empty):"
ITEM_CAP = 240   # code points per earlier message, incl. the ellipsis
TOTAL_CAP = 480  # code points over all earlier messages
MAX_HISTORY = 4


def one_line(text: str) -> str:
    """Collapse all whitespace runs (incl. newlines) to one space, trim."""
    return re.sub(r"\s+", " ", text).strip()


def cap(text: str, limit: int = ITEM_CAP) -> str:
    """Cut to limit code points; a cut line ends in '…'. Python str indexes code points."""
    return text if len(text) <= limit else text[: limit - 1] + "…"


def history_lines(history: list[str]) -> list[str]:
    items = [cap(one_line(h)) for h in history if one_line(h)][-MAX_HISTORY:]
    while items and sum(len(i) for i in items) > TOTAL_CAP:
        items.pop(0)  # oldest dropped first
    return items


# Chat-template control tokens stripped from untrusted text (Aikido: ChatML injection). Same as PromptBuilder.stripSpecialTokens.
SPECIAL_TOKENS = re.compile(r"<\|[A-Za-z0-9_]{1,40}\|>|</?(?:think|tool_call|tool_response)>")


def strip_special_tokens(text: str) -> str:
    return SPECIAL_TOKENS.sub("", text)


def user_turn(app: str, sender: str, history: list[str], body: str) -> str:
    app, sender, body = strip_special_tokens(app), strip_special_tokens(sender), strip_special_tokens(body)
    history = [strip_special_tokens(h) for h in history]
    lines = [f"App: {app}", f"Sender: {one_line(sender)}", HEADER]
    lines += [f"- {h}" for h in history_lines(history)]
    lines.append(f"New message: {one_line(body)}")
    return "\n".join(lines)


def chat_prompt(system: str, user: str) -> str:
    """Qwen3 ChatML generation prompt, as the Qwen3 jinja template renders it with enable_thinking=false.
    Parity reference for the app; checked byte-for-byte against llama-server /apply-template (ml/replay_llama.py --parity)."""
    return (f"<|im_start|>system\n{system}<|im_end|>\n"
            f"<|im_start|>user\n{user}<|im_end|>\n"
            "<|im_start|>assistant\n<think>\n\n</think>\n\n")


if __name__ == "__main__":
    if not (user_turn("Messages", "Mama", [], "hi") == f"App: Messages\nSender: Mama\n{HEADER}\nNew message: hi"):
        raise RuntimeError("prompt self-test failed: user_turn format")
    long = "x" * 300
    if not (len(history_lines([long])[0]) == 240 and history_lines([long])[0].endswith("…")):
        raise RuntimeError("prompt self-test failed: 240 code point cap")
    if not (len(history_lines([long, long, long])) == 2):  # 3*240 > 480, oldest dropped
        raise RuntimeError("prompt self-test failed: 480 total cap")
    if not (history_lines(["a", "b", "c", "d", "e"]) == ["b", "c", "d", "e"]):
        raise RuntimeError("prompt self-test failed: 4 message cap")
    if not (user_turn("WhatsApp", "~Lin", ["a\n b"], " c ").splitlines()[3] == "- a b"):
        raise RuntimeError("prompt self-test failed: whitespace collapse")
    if not (chat_prompt("S", "U") == "<|im_start|>system\nS<|im_end|>\n<|im_start|>user\nU<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"):
        raise RuntimeError("prompt self-test failed: chat template")
    print("prompt ok")
