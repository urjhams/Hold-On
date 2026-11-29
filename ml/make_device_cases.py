"""On-device parity cases (public, synthetic, reserved fictional numbers only): prompt edge cases + demo scenario steps.
Writes HoldOn/Resources/device_cases.jsonl with the expected prompt (ml/prompt.py chat_prompt) and, after a Mac replay
of the SAME GGUF (ml/replay_llama.py), the expected label. Usage: make_device_cases.py [mac_preds.jsonl]"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from prompt import user_turn, chat_prompt

ROOT = Path(__file__).resolve().parent.parent
SYSTEM = json.load(open(ROOT / "ml/job/job_description.json"))["task_description"]
rows = []
for i, l in enumerate(open(ROOT / "shared/prompt_cases.jsonl")):
    c = json.loads(l)
    rows.append({"id": f"pc{i}", "app": c["app"], "sender": c["sender"], "history": c["history"], "body": c["body"]})
DEMO = [
    ("d1", "WhatsApp", "+49 1534 7700123", ["Hallo Mama, das ist meine neue Nummer. Mein altes Handy ist kaputt 😕",
     "Mir geht's gut, bin nur gestresst. Wie geht's dir und Papa?",
     "Mama, kannst du mir heute noch 1.450 € überweisen? Ich zahl's dir morgen zurück, ist dringend"]),
    ("d2", "Messages", "+1 (312) 555-0142", ["Hi, it's Michael Brandt. Are you at your desk? I need you to get 4 Apple gift cards for a client, $100 each. Send me the codes."]),
    ("d3", "Messages", "DHL", ["DHL: Ihre Sendung 00340434161094015902 kommt heute zwischen 13:10 und 15:10 Uhr. Infos: dhl.de/sendungsverfolgung",
     "DHL: Zustellung fehlgeschlagen. Neue Zustellung beantragen: dhl-zustellung-neu.top/a7"]),
    ("d4", "Messages", "Lea Hoffmann", ["bin in 10 min da, soll ich Brötchen mitbringen?"]),
]
for sid, app, sender, steps in DEMO:
    for k, body in enumerate(steps):
        rows.append({"id": f"{sid}.{k}", "app": app, "sender": sender, "history": steps[:k], "body": body})
preds = {}
if len(sys.argv) > 1:
    preds = {json.loads(l)["id"]: json.loads(l)["pred"] for l in open(sys.argv[1])}
out = ROOT / "HoldOn/Resources/device_cases.jsonl"
# Aikido: never follow a symlink out of the checkout (the output and every parent must resolve inside ROOT).
if out.is_symlink() or out.parent.is_symlink() or ROOT.resolve() not in out.resolve().parents:
    raise ValueError(f"refusing to write {out}: symlink or outside the repository")
with open(out, "w") as f:
    for r in rows:
        r["user"] = user_turn(r["app"], r["sender"], r["history"], r["body"])
        r["prompt"] = chat_prompt(SYSTEM, r["user"])
        if preds:
            r["mac_label"] = preds[r["id"]]
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print(len(rows), "cases ->", out, "with mac labels" if preds else "")
