"""Demo harness: send ONE text-only SMS via the Vonage SMS API to our own verified number (CLAUDE.md §11b).
Keys from .local/keys.env, never printed. No links in SMS (German carriers filter them, K§5).
DRY-RUN by default: prints what it would send (length only, no keys, no numbers). Only --send really sends (costs credit).
Usage: python -I scripts/vonage_sms.py "message text" [--from HoldOn | --from-env VONAGE_FROM_NUMBER_OLD] [--send]"""
import json, sys, urllib.parse, urllib.request
from pathlib import Path

env = {}
for line in (Path(__file__).resolve().parent.parent / ".local/keys.env").read_text().splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()

text = sys.argv[1]
sender = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else (env.get("VONAGE_FROM_NUMBER") or "HoldOn")
if "--from-env" in sys.argv:  # another rented number by its keys.env NAME, so the number never appears on a command line
    sender = env[sys.argv[sys.argv.index("--from-env") + 1]]
to = "".join(ch for ch in env["VONAGE_TO_NUMBER"] if ch.isdigit())  # E.164 without "+"
import re  # noqa: E402
if "http" in text.lower() or "www." in text.lower() or re.search(r"\b[\w-]+\.[a-z]{2,24}(/|\b)", text.lower()):
    sys.exit("refusing: no links in SMS (carrier filters, K§5); send link scenarios as iMessage/WhatsApp")
# GSM 03.38: basic set (1 unit) + extension set (2 units). ASCII-only texts with straight quotes stay GSM-7: 160 per SMS.
GSM_BASIC = set("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")
GSM_EXT = set("^{}\\[~]|€")
gsm = all(ch in GSM_BASIC or ch in GSM_EXT for ch in text)
units = sum(2 if ch in GSM_EXT else 1 for ch in text) if gsm else len(text.encode("utf-16-le")) // 2
parts = 1 if units <= (160 if gsm else 70) else -(-units // (153 if gsm else 67))
enc = "GSM-7" if gsm else "UCS-2 (unicode)"
bad = sorted({ch for ch in text if not (ch in GSM_BASIC or ch in GSM_EXT)})
if "--send" not in sys.argv:
    print(json.dumps({"dry_run": True, "encoding": enc, "units": units, "parts": parts, "non_gsm_chars": bad}, ensure_ascii=False))
    sys.exit(0)
data = urllib.parse.urlencode({"api_key": env["VONAGE_API_KEY"], "api_secret": env["VONAGE_API_SECRET"],
                               "from": "".join(ch for ch in sender if ch.isalnum()), "to": to, "text": text,
                               "type": "text" if gsm else "unicode"}).encode()
req = urllib.request.Request("https://rest.nexmo.com/sms/json", data=data, method="POST")
from datetime import datetime, timezone  # noqa: E402
print(json.dumps({"sent_at_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds")}))
with urllib.request.urlopen(req, timeout=20) as r:
    resp = json.load(r)
for m in resp.get("messages", []):
    # print only non-identifying fields
    print(json.dumps({k: m.get(k) for k in ("status", "error-text", "message-price", "remaining-balance", "network")}))
