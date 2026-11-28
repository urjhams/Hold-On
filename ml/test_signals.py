"""Rule parity: ml/signals.py must give the same output as Signals.swift on shared/link_cases.jsonl. Run: python -I ml/test_signals.py"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import signals

fails = 0
for line in open(Path(__file__).resolve().parent.parent / "shared/link_cases.jsonl"):
    c = json.loads(line)
    s = signals.extract(c["text"], c["sender"])
    shapes = [sh for l in s["links"] for sh in l["shapes"]]
    ok = s["risky_link"] == c["risky"] and shapes == c["shapes"] and ("links" not in c or len(s["links"]) == c["links"])
    if not ok:
        fails += 1
        print("FAIL", c["text"], "->", s["risky_link"], shapes, len(s["links"]))
assert signals.sender_kind("No Name") == "unknown" and signals.sender_kind(" no  name ") == "unknown" and signals.sender_kind("Noam") == "contact"
assert signals.sender_kind("+49 1534 1234567") == "unknown" and signals.sender_kind("DHL") == "brand" and signals.sender_kind("Mama") == "contact"
assert signals.level("normal", signals.extract("dhl.de-x.top/a", "DHL"))[0] == "loud"
assert signals.level("suspicious", signals.extract("buy 4 Apple gift cards", "+1 555"))[0] == "loud"
assert signals.level("suspicious", signals.extract("hi is this Sarah?", "+1 555"))[0] == "quiet"
print("signals parity:", "OK" if not fails else f"{fails} failures")
sys.exit(1 if fails else 0)
