"""Rents ONE Vonage virtual number (paid: Quân's explicit OK required) and stores it as VONAGE_FROM_NUMBER in .local/keys.env.
Prints only the country, type, price and the last 3 digits. Usage: python -I scripts/vonage_buy_number.py GB"""
import base64, json, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

KEYS = Path(__file__).resolve().parent.parent / ".local/keys.env"
lines = KEYS.read_text().splitlines()
env = {l.split("=", 1)[0].strip(): l.split("=", 1)[1].strip() for l in lines if "=" in l and not l.lstrip().startswith("#")}
if env.get("VONAGE_FROM_NUMBER", "").strip("+").isdigit():
    sys.exit("refusing: VONAGE_FROM_NUMBER already set (one number only)")
# Credentials go in an HTTP Basic Authorization header, never in a URL or query string.
auth = {"Authorization": "Basic " + base64.b64encode(f'{env["VONAGE_API_KEY"]}:{env["VONAGE_API_SECRET"]}'.encode()).decode()}
country = sys.argv[1] if len(sys.argv) > 1 else "GB"
q = urllib.parse.urlencode({"country": country, "features": "SMS", "type": "mobile-lvn", "size": 10})
with urllib.request.urlopen(urllib.request.Request(f"https://rest.nexmo.com/number/search?{q}", headers=auth), timeout=20) as r:
    nums = json.load(r).get("numbers", [])
if not nums:
    sys.exit("no number available")
n = nums[0]
data = urllib.parse.urlencode({"country": country, "msisdn": n["msisdn"]}).encode()
try:
    with urllib.request.urlopen(urllib.request.Request("https://rest.nexmo.com/number/buy", data=data, headers=auth, method="POST"), timeout=30) as r:
        resp = json.load(r)
except urllib.error.HTTPError as e:
    sys.exit(f"buy failed: HTTP {e.code} {e.read()[:200]!r}")
if str(resp.get("error-code")) != "200":
    sys.exit(f"buy failed: {resp}")
out = [l if not l.startswith("VONAGE_FROM_NUMBER=") else f"VONAGE_FROM_NUMBER={n['msisdn']}" for l in lines]
KEYS.write_text("\n".join(out) + "\n")
print(json.dumps({"country": country, "type": n.get("type"), "monthly_cost": n.get("cost"), "initial_price": n.get("initialPrice"),
                  "features": n.get("features"), "ends_with": n["msisdn"][-3:]}))
