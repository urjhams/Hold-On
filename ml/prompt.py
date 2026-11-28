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


def user_turn(app: str, sender: str, history: list[str], body: str) -> str:
    lines = [f"App: {app}", f"Sender: {one_line(sender)}", HEADER]
    lines += [f"- {h}" for h in history_lines(history)]
    lines.append(f"New message: {one_line(body)}")
    return "\n".join(lines)


if __name__ == "__main__":
    assert user_turn("Messages", "Mama", [], "hi") == f"App: Messages\nSender: Mama\n{HEADER}\nNew message: hi"
    long = "x" * 300
    assert len(history_lines([long])[0]) == 240 and history_lines([long])[0].endswith("…")
    assert len(history_lines([long, long, long])) == 2  # 3*240 > 480, oldest dropped
    assert history_lines(["a", "b", "c", "d", "e"]) == ["b", "c", "d", "e"]
    assert user_turn("WhatsApp", "~Lin", ["a\n b"], " c ").splitlines()[3] == "- a b"
    print("prompt ok")
