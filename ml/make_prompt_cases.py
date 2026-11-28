"""Writes shared/prompt_cases.jsonl: edge cases rendered by ml/prompt.py; the Swift PromptBuilder test must match byte for byte."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from prompt import user_turn, chat_prompt

SYSTEM = json.load(open(Path(__file__).parent / "job/job_description.json"))["task_description"]
ACUTE, NBSP = chr(0x301), chr(0xA0)
cases = [
    ("Messages", "Mama", [], "hi"),
    ("WhatsApp", "  ~Lin  ", ["a\n b", "  ", "c\t\td"], "  new\n\nmessage  "),
    ("Messages", "+49 1534 1234567", ["eins", "zwei", "drei", "vier", "fünf"], "sechs"),
    ("Messages", "x", ["x" * 300], "y"),
    ("Messages", "x", ["x" * 300, "y" * 300, "z" * 300], "w"),
    ("Messages", "x", ["Ä" * 250], "emoji 👨‍👩‍👧 and 🇩🇪"),
    ("WhatsApp", "Chef Jan", ["👍" * 245], "ok 👍"),
    ("Messages", "DHL", ["DHL: Ihre Sendung kommt morgen.", "a" * 239, "b" * 241], "Zustellung: dhl.de-x.top/a7"),
    ("Messages", "lily.walsh4821@icloud.com", [("e" + ACUTE) * 130], "Grandma it's me"),
    ("WhatsApp", "~Grace", [NBSP + "nbsp" + NBSP + "start", "tab\there"], "line1\r\nline2"),
]
out = Path(__file__).resolve().parent.parent / "shared/prompt_cases.jsonl"
out.parent.mkdir(exist_ok=True)
with open(out, "w") as f:
    for app, sender, hist, body in cases:
        u = user_turn(app, sender, hist, body)
        f.write(json.dumps({"app": app, "sender": sender, "history": hist, "body": body,
                            "user": u, "prompt": chat_prompt(SYSTEM, u)}, ensure_ascii=False) + "\n")
print(len(cases), "cases ->", out)
