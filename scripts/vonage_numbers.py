"""Read-only: price of renting a Vonage virtual number (no purchase). Prints counts and costs, never keys.
Usage: python -I scripts/vonage_numbers.py DE [GB ...]"""
import json, sys, urllib.parse, urllib.request
from collections import Counter
from pathlib import Path

env = dict(l.split("=", 1) for l in (Path(__file__).resolve().parent.parent / ".local/keys.env").read_text().splitlines()
           if "=" in l and not l.lstrip().startswith("#"))
auth = {"api_key": env["VONAGE_API_KEY"].strip(), "api_secret": env["VONAGE_API_SECRET"].strip()}
for country in sys.argv[1:] or ["DE"]:
    for feat in ("SMS", "SMS,VOICE"):
        q = urllib.parse.urlencode({**auth, "country": country, "features": feat, "size": 50})
        try:
            with urllib.request.urlopen(f"https://rest.nexmo.com/number/search?{q}", timeout=20) as r:
                d = json.load(r)
        except Exception as e:
            print(country, feat, "error", type(e).__name__, getattr(e, "code", "")); continue
        nums = d.get("numbers", [])
        print(json.dumps({"country": country, "features": feat, "available": d.get("count"),
                          "types": dict(Counter(n.get("type") for n in nums)),
                          "monthly_cost": sorted({n.get("cost") for n in nums}),
                          "initial_price": sorted({n.get("initialPrice") for n in nums if n.get("initialPrice")})}))
