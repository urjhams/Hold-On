"""Data v2 train-serve consistency (sender forms). Verified on the phone: the iOS 27 notification trigger passes the literal
"No Name" as Sender for an unknown number in the Messages app. Helpers shared by ml/cleanup_v2.py (train: ~70% of Messages
unknown-phone rows -> "No Name") and the "nn" test variants (every Messages unknown-phone row -> "No Name", ids unchanged).
Build the nn variants: python -I ml/sender_forms.py nn data/private/local_test.jsonl data/private/local_test_v2_nn.jsonl
Counts only on stdout."""
import json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import signals  # noqa: E402
from prompt import user_turn  # noqa: E402

NO_NAME = "No Name"
PHONE = re.compile(r"^\+?[\d\s()\-./]{5,}$")


def is_unknown_phone(sender):
    """An unknown PHONE-NUMBER sender: not an email, not ~Name, not a brand ID, not a placeholder."""
    s = signals.normalised_sender(sender)
    return (signals.sender_kind(s) == "unknown" and "@" not in s and not s.startswith("~")
            and bool(PHONE.match(s)) and len(re.sub(r"\D", "", s)) >= 5)


def eligible(app, sender):
    return app == "Messages" and is_unknown_phone(sender)


def nn_variant(src, dst):
    rows = [json.loads(l) for l in open(src) if l.strip()]
    n = 0
    with open(dst, "w") as f:
        for r in rows:
            if eligible(r["app"], r["sender"]):
                r = dict(r, sender=NO_NAME, user=user_turn(r["app"], NO_NAME, r["history"], r["body"]))
                if not (signals.sender_kind(r["sender"]) == "unknown"):
                    raise RuntimeError("No Name sender must classify as unknown")
                n += 1
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps({"src": Path(src).name, "dst": Path(dst).name, "rows": len(rows), "sender_to_no_name": n}))


if __name__ == "__main__":
    if not (is_unknown_phone("+44 7700 900123") and is_unknown_phone("+1 (312) 555-0100") and is_unknown_phone("015112345678")):
        raise RuntimeError("sender_forms self-test failed: unknown phone numbers")
    if not (not is_unknown_phone("~Lena") and not is_unknown_phone("a.b@icloud.com") and not is_unknown_phone("DHL")):
        raise RuntimeError("sender_forms self-test failed: names, emails, short codes")
    if not (not is_unknown_phone("Mama") and not is_unknown_phone("No Name") and not is_unknown_phone("")):
        raise RuntimeError("sender_forms self-test failed: roles, No Name, empty")
    if len(sys.argv) == 4 and sys.argv[1] == "nn":
        nn_variant(sys.argv[2], sys.argv[3])
    else:
        print("sender_forms ok")
