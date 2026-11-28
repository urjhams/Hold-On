"""Dumps ml/signals.py output for a corpus (stdin: JSONL with body, sender) -> stdout JSONL. For Swift/Python parity only."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import signals
for line in sys.stdin:
    r = json.loads(line)
    s = signals.extract(r["body"], r["sender"])
    print(json.dumps({"body": r["body"], "sender": r["sender"], "shapes": [[l["host"], l["shapes"]] for l in s["links"]],
                      "money": s["money"], "gift_card": s["gift_card"], "code_request": s["code_request"], "kind": s["sender_kind"],
                      "personal_data": s["personal_data"], "callback": s["callback"], "new_number": s["new_number"]},
                     ensure_ascii=False))
