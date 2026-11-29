"""Data v2 step c: relabel the 4 role-sender rows where the grandparent relays a "bank" caller's code or money instruction
(the grandparent is the victim, the sender is not impersonated) from impersonation to phishing. Works on a COPY of
data/private/cleaned-1/train.jsonl (v1 stays untouched). Row indices are file line indices (0-based, the 63 seeds first).
Run: python -I ml/relabel_v2.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data/private/cleaned-1/train.jsonl"
OUT = ROOT / "data/private/v2-work/cleaned-1-relabelled.jsonl"
# read by hand among the 12 kept bare-role impersonation rows (ml/fix_role_senders.py logic)
RELABEL = {615: "Oma: bank called, send money to a safe account",
           980: "Oma: bank man says forward the SMS code",
           1529: "Grandma: bank caller wants the cancel code",
           1666: "Oma: bank wants a code, forward to that number"}
BARE = {"mama", "mom", "mum", "dad", "papa", "oma", "opa", "grandma", "grandpa", "nan", "nana", "granny"}

rows = [json.loads(l) for l in open(SRC)]
log = []
for i, why in RELABEL.items():
    u, a = rows[i]["messages"][0]["content"], rows[i]["messages"][1]
    sender = u.split("\n")[1][8:].strip().lower()
    if not (sender in BARE and a["content"] == "impersonation"):
        raise ValueError((i, sender, a["content"]))
    a["content"] = "phishing"
    log.append({"row": i, "old": "impersonation", "new": "phishing", "why": why})
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
print(json.dumps(log, ensure_ascii=False, indent=1))
