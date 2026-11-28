"""Data v2: deterministic split of NORMAL rows into HARD NEGATIVE (looks risky but is genuine: codes, brand/parcel/bank/app
notices, urgent-but-genuine work/family requests incl. money, favours, codes and shared links) and EVERYDAY (plain chats:
greetings, plans, small talk, short replies). Keywords + signals.sender_kind. Used by ml/cleanup_v2.py to protect hard negatives.
Run as a script to print counts on a cleaned train file (counts only): python -I ml/normal_class.py [train.jsonl]"""
import re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import signals  # noqa: E402

CODE = re.compile(r"\b(?:codes?|tan|pin|otp|passcode|verification|verify|verifizier\w*|bestätigungs\w*|sicherheitscode\w*|einmal\w*code|"
                  r"login|log-?in|anmelde\w*|zwei-?faktor|2fa|authenti\w*|"
                  r"(?:do not|don'?t|never) share|nicht weiter(?:geben|leiten)|niemals weiter\w*|teilen sie (?:diesen|den) code)\b"
                  r"|\b[gG]-\d{4,8}\b|#\d{4,8}\b", re.I)
NOTICE = re.compile(r"\b(?:paket\w*|sendung\w*|zustell\w*|liefer\w*|packstation|parcel|package|deliver\w*|courier|shipment|shipped|"
                    r"dispatched|tracking|sendungsnummer|order(?:ed|s)?|bestell\w*|payment|zahlung\w*|abbuchung\w*|lastschrift\w*|"
                    r"gutschrift\w*|kontoauszug\w*|statement|rechnung\w*|invoice|bill|receipt|beleg|abos?|abonnement\w*|subscription|vertrag\w*|"
                    r"contract|appointment|termin(?:erinnerung|bestätigung)\w*|reminder|erinnerung|booking|buchung\w*|reservation|"
                    r"reservierung\w*|check-?in|boarding|flug\w*|flight|gate|ticket\w*|refund|erstattung\w*|rückzahlung\w*|"
                    r"account|konto\w*|karte\w*|card|balance|kontostand|guthaben|tarif\w*|rezept\w*|prescription|praxis|"
                    r"apotheke|pharmacy|abholbereit|ready for (?:pick-?up|collection)|filiale)\b|praxis\b|surgery\b", re.I)
# appointment notices from a non-contact sender (a practice, a garage, an office writing from a number)
NOTICE_UNKNOWN = re.compile(r"\b(?:termin\w*|appointment|booked in|confirm(?:ed|ation)?|bestätig\w*)\b", re.I)
URGENT = re.compile(r"\b(?:dringend\w*|urgent\w*|asap|sofort|umgehend|eilig|emergency|notfall|right now|right away|immediately|"
                    r"as soon as|so schnell wie|heute noch|bis heute|by today|by end of day|eod|deadline|frist\w*|wichtig\w*|important|kurzfristig\w*|"
                    r"bis \d{1,2}(?:[:.]\d\d)? ?uhr|by \d{1,2}(?:[:.]\d\d)? ?(?:am|pm)?|(?:ready|done|finished) by|fertig sein|muss (?:\w+ )?bis)\b", re.I)
FAVOUR = re.compile(r"\b(?:geld|money|cash|bezahl\w*|pay|paid|überweis\w*|transfer\w*|leih\w*|borrow\w*|lend|vorstreck\w*|"
                    r"zahl(?:e|en|st|t|ung)|schulde\w*|owe|gefallen|favou?r|kannst du (?:mir )?(?:kurz |mal |bitte )?(?:\w+ )?(?:schicken|überweisen|kaufen|"
                    r"besorgen|abholen|auslegen)|could you (?:send|buy|pick|pay|cover|grab)|can you (?:send|buy|pick|pay|cover|grab)|"
                    r"rent|miete|kaution|deposit|invoice|rechnung|bank|iban|paypal|venmo|wise|revolut|n26|sparkasse)\b", re.I)


def normal_class(sender, history, body):
    """-> (cls, reason); cls in {"hard_negative", "everyday"}."""
    text = " ".join(list(history) + [body])
    kind = signals.sender_kind(sender)
    s = [signals.extract(t, sender) for t in list(history) + [body]]
    if kind == "brand":
        return "hard_negative", "brand_sender"
    if any(x["money"] or x["gift_card"] or x["code_request"] for x in s):
        return "hard_negative", "money_gift_code_signal"
    if CODE.search(text):
        return "hard_negative", "code_wording"
    if any(x["links"] for x in s):
        return "hard_negative", "link"
    if NOTICE.search(text) or (kind != "contact" and NOTICE_UNKNOWN.search(text)):
        return "hard_negative", "notice_wording"
    if FAVOUR.search(text):
        return "hard_negative", "money_favour_wording"
    if URGENT.search(text):
        return "hard_negative", "urgent_wording"
    return "everyday", "plain_chat"


if __name__ == "__main__":
    import json
    from collections import Counter
    from smoke_gate import parse
    f = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent / "data/private/v2-work/cleaned-1-relabelled.jsonl")
    c, r = Counter(), Counter()
    for l in open(f):
        row = json.loads(l)
        if row["messages"][-1]["content"] != "normal":
            continue
        p = parse(row["messages"][0]["content"])
        cls, why = normal_class(p["sender"], p["history"], p["body"])
        c[(cls, signals.sender_kind(p["sender"]))] += 1; r[why] += 1
    print(json.dumps({"by_class_sender": {f"{a}/{b}": n for (a, b), n in sorted(c.items())}, "by_reason": dict(r)}, indent=1))
