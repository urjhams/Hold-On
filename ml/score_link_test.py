"""Scores the fresh unseen-link test (KA§4b step 5) ONCE per mode. Never tune a rule on it (step 6).
rule  : link rule alone (risky shape + unknown sender -> escalated), per region/source.
chain : full policy with model labels: --preds <replay jsonl with id,pred> (run once per model).
Writes counts only (no domains) to ml/results/; refuses to overwrite."""
import argparse, json, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import signals

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--mode", choices=["rule", "chain"], required=True)
ap.add_argument("--preds"); ap.add_argument("--name", default="")
a = ap.parse_args()
rows = [json.loads(l) for l in open(ROOT / "data/private/link_test/link_test.jsonl")]
out = ROOT / f"ml/results/link_test_{a.mode}{('-' + a.name) if a.name else ''}.md"
if out.exists():
    sys.exit(f"refusing: {out.name} exists (score once, KA§4b)")
preds = {}
if a.mode == "chain":
    preds = {json.loads(l)["id"]: json.loads(l)["pred"] for l in open(a.preds)}


def group(r):
    if r["region"] == "control":
        return "control"
    src = r["source"]
    if r["region"] == "de":
        return "de (Phishing.Database, German brands)"
    if src.startswith("unit42:2026-02"):
        return "intl: Unit42 2026-02 smishing (in window)"
    if src.startswith("unit42:2026"):
        return "intl: Unit42 2026-07 DMV (SMS not stated)"
    if src.startswith("unit42:2025"):
        return "intl: Unit42 2025 smishing (older, may overlap PoC)"
    return "intl: Phishing.Database UK brands"


stats = defaultdict(Counter)
shapes = defaultdict(Counter)
for r in rows:
    s = signals.extract(r["body"], r["sender"])
    g = group(r)
    st = stats[g]
    st["n"] += 1
    risky_rule = s["risky_link"] and s["sender_unknown"]
    for l in s["links"]:
        for sh in l["shapes"]:
            shapes[g][sh] += 1
    if a.mode == "rule":
        st["escalated (loud)" if risky_rule else "not escalated"] += 1
        if not s["links"]:
            st["no link detected"] += 1
    else:
        p = preds.get(r["id"], "missing")
        lvl, _ = signals.level(p, s) if p in signals.__dict__.get("LABELS", ("impersonation", "phishing", "money_bait", "suspicious", "normal")) else ("none", "")
        st[f"loud" if lvl == "loud" else "quiet only" if lvl == "quiet" else "no alert"] += 1
        st[f"model: {p}"] += 1

lines = [f"# Fresh unseen-link test: {a.mode}{(' (' + a.name + ')') if a.name else ''}", "",
         "Built before the rule list was frozen (data/private/link_test/README.md, sha256 8e8090…91de). Scored once; never tune a rule on it.",
         "Counts only; no domains. Controls = genuine brand links from brand sender IDs and harmless shared links from new contacts.", ""]
for g in sorted(stats):
    st = stats[g]
    lines.append(f"## {g}: {st['n']} rows")
    for k, v in sorted(st.items()):
        if k != "n":
            lines.append(f"- {k}: {v} of {st['n']}")
    if shapes[g]:
        lines.append("- shapes hit: " + ", ".join(f"{k} {v}" for k, v in shapes[g].most_common()))
    lines.append("")
out.write_text("\n".join(lines))
print("\n".join(lines))
