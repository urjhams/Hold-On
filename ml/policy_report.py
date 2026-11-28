"""CLAUDE.md §8 counts with the FULL app policy (policy B + safety rule via ml/signals.py, same rules as the app) for several
result files on local_test. Real old UK spam and written modern scams are always separate rows. Counts only.
Usage: python ml/policy_report.py [--test data/private/<other test>.jsonl] name=path ... > out.md
--test: score another test file with the same row fields (fresh_check_v3, the "No Name" sender variants); default local_test."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import signals

ROOT = Path(__file__).resolve().parent.parent
args = sys.argv[1:]
TEST = ROOT / "data/private/local_test.jsonl"
if "--test" in args:
    k = args.index("--test")
    TEST = ROOT / args[k + 1]
    args = args[:k] + args[k + 2:]
rows = [json.loads(l) for l in open(TEST)]
models = [(a.split("=", 1)[0], a.split("=", 1)[1]) for a in args]
SCAM = {"impersonation", "phishing", "money_bait"}


def preds(path):
    return {json.loads(l)["id"]: json.loads(l)["pred"] for l in open(ROOT / path)}


def lvl(r, p):
    return signals.level(p, signals.extract(r["body"], r["sender"]))[0]


real_spam = [r for r in rows if r["source"] == "mishra_soni_2022" and r["kind"].startswith("real_scam") and r["label"] in SCAM]
real_spam_susp = [r for r in rows if r["source"] == "mishra_soni_2022" and r["kind"].startswith("real_scam") and r["label"] == "suspicious"]
written_scam = [r for r in rows if r["source"] == "handwritten" and r["label"] in SCAM]
written_susp = [r for r in rows if r["source"] == "handwritten" and r["label"] == "suspicious"]
real_norm = [r for r in rows if r["source"] == "mishra_soni_2022" and r["label"] == "normal"]
written_norm = [r for r in rows if r["source"] == "handwritten" and r["label"] == "normal"]
threads = {}
for r in rows:
    if r["thread"]:
        threads.setdefault(r["id"].split(".")[0], []).append(r)


def lqn(rs, P):
    ls = [lvl(r, P[r["id"]]) for r in rs]
    return f"{ls.count('loud')} / {ls.count('quiet')} / {ls.count('none')} of {len(rs)}"


def fl(rs, P):
    ls = [lvl(r, P[r["id"]]) for r in rs]
    return f"{sum(l != 'none' for l in ls)} / {ls.count('loud')} of {len(rs)}"


lines = ["| Measure (full app policy: policy B + safety rule) | " + " | ".join(n for n, _ in models) + " |",
         "|---|" + "---|" * len(models)]
table = []
for name, path in models:
    P = preds(path)
    esc = [t for t in threads.values() if t[0]["kind"] in ("imp_thread", "scam_thread")]
    harm = [t for t in threads.values() if t[0]["kind"] == "benign_thread"]
    spoof = [t for t in threads.values() if t[0]["kind"] == "spoof_thread"]
    table.append({
        "Real old UK spam, loud / quiet / none": lqn(real_spam, P),
        "Real old spam labelled suspicious, flagged / loud": fl(real_spam_susp, P),
        "Written modern scams, loud / quiet / none": lqn(written_scam, P),
        "Written suspicious, flagged / loud": fl(written_susp, P),
        "REAL normals, flagged / loud": fl(real_norm, P),
        "... tricky, flagged / loud": fl([r for r in real_norm if r["kind"] == "real_normal_tricky"], P),
        "... everyday, flagged / loud": fl([r for r in real_norm if r["kind"] == "real_normal_everyday"], P),
        "... contact sender, flagged / loud": fl([r for r in real_norm if r.get("sender_kind") == "contact"], P),
        "... unknown sender, flagged / loud": fl([r for r in real_norm if r.get("sender_kind") == "unknown"], P),
        "Written normals (apart), flagged / loud": fl(written_norm, P),
        "Escalation threads, final step loud": f"{sum(lvl(t[-1], P[t[-1]['id']]) == 'loud' for t in esc)} of {len(esc)}",
        "Harmless threads, no step flagged": f"{sum(all(lvl(r, P[r['id']]) == 'none' for r in t) for t in harm)} of {len(harm)}",
        "Spoof threads, genuine none + spoof loud": f"{sum(lvl(t[0], P[t[0]['id']]) == 'none' and lvl(t[-1], P[t[-1]['id']]) == 'loud' for t in spoof)} of {len(spoof)}",
        "Exact label, all rows": f"{sum(P[r['id']] == r['label'] for r in rows)} of {len(rows)}",
    })
for k in table[0]:
    lines.append(f"| {k} | " + " | ".join(t[k] for t in table) + " |")
print("\n".join(lines))
print("""
Fidelity note: real rows are verbatim (Mishra & Soni 2022, CC BY 4.0, English UK SMS 2004-2012); the real scams are mostly old premium-rate prize spam.
Written rows (documented_template / rule_based) were written by the project agent to the same label definitions as the system prompt, so they are likely easier for a big model;
all German and all impersonation rows are written, none real. The policy adds the safety rule (risky link shape + unknown sender -> loud) and the strong signal
(suspicious + money/gift card + unknown sender -> loud) with link matcher v2 (Packages/HoldOnCore, shared with ml/signals.py). Levels per row; the app additionally
posts only when a sender's level rises. Real normals: 60 of 180 have an unknown sender (every 3rd row, fixed seed).""")
