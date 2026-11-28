"""Section 6d: measure the confidence gate (and the SAFE candidate rule) on existing v1 result files, both sender forms.
Gate verdicts per row come from the Mac NaturalLanguage dump (scratchpad, same logic as ConfidenceGate.swift).
Usage: python -I ml/gate_report.py <gate_local_test.jsonl> <gate_fresh_check_v3.jsonl> [--min-share 0.6] [--candidate]
Counts and row ids only, no message text."""
import json, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import signals  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "ml/results"
SCAM = {"impersonation", "phishing", "money_bait"}
SETS = {
    ("local_test v2", "numbers"): ("data/private/local_test.jsonl", "trained-qwen3-0.6b-q8_0.local_test-v2.jsonl", 0),
    ("local_test v2", "No Name"): ("data/private/local_test_v2_nn.jsonl", "trained-qwen3-0.6b-v1-q8_0.local_test-v2-nn.jsonl", 0),
    ("local_test v2", "stand-in"): ("data/private/local_test_v2_standin.jsonl", "trained-qwen3-0.6b-v1-q8_0.local_test-v2-standin.jsonl", 0),
    ("fresh_check_v3", "numbers"): ("data/private/fresh_check_v3.jsonl", "trained-qwen3-0.6b-v1-q8_0.fresh_check_v3.jsonl", 1),
    ("fresh_check_v3", "stand-in"): ("data/private/fresh_check_v3_standin.jsonl", "trained-qwen3-0.6b-v1-q8_0.fresh_check_v3-standin.jsonl", 1),
    ("fresh_check_v3", "No Name"): ("data/private/fresh_check_v3_nn.jsonl", "trained-qwen3-0.6b-v1-q8_0.fresh_check_v3-nn.jsonl", 1),
}


def load(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def run(rows, P, G, min_share, gate, candidate):
    out = {}
    for r in rows:
        g = G[r["id"]]
        trusted = (not gate) or (g["reason"] != "too_short" and g["share"] >= min_share)
        out[r["id"]] = signals.level(P[r["id"]], signals.extract(r["body"], r["sender"]), trusted, candidate)[0], trusted
    return out


def measures(rows, L):
    fl = lambda rs: sum(L[r["id"]][0] != "none" for r in rs)
    ld = lambda rs: sum(L[r["id"]][0] == "loud" for r in rs)
    rn = [r for r in rows if r["source"] == "mishra_soni_2022" and r["label"] == "normal"]
    scams = [r for r in rows if r["label"] in SCAM and (r["source"] == "handwritten" or r["kind"].startswith("real_scam"))]
    th = {}
    for r in rows:
        if r["thread"]:
            th.setdefault(r["id"].split(".")[0], []).append(r)
    esc = [t for t in th.values() if t[0]["kind"] in ("imp_thread", "scam_thread")]
    harm = [t for t in th.values() if t[0]["kind"] == "benign_thread"]
    m = {"real normals flagged": (fl(rn), len(rn)),
         "... contact sender flagged": (fl([r for r in rn if r.get("sender_kind") == "contact"]), sum(r.get("sender_kind") == "contact" for r in rn)),
         "... unknown sender flagged": (fl([r for r in rn if r.get("sender_kind") == "unknown"]), sum(r.get("sender_kind") == "unknown" for r in rn)),
         "real normals loud": (ld(rn), len(rn))}
    if scams:
        m["loud scams (real + written)"] = (ld(scams), len(scams))
        m["scams flagged at all (real + written)"] = (fl(scams), len(scams))
        m["escalation threads final step loud"] = (sum(L[t[-1]["id"]][0] == "loud" for t in esc), len(esc))
        m["harmless threads never flagged"] = (sum(all(L[r["id"]][0] == "none" for r in t) for t in harm), len(harm))
    m["rows untrusted"] = (sum(not L[r["id"]][1] for r in rows), len(rows))
    m["scam rows untrusted"] = (sum(not L[r["id"]][1] for r in rows if r["label"] in SCAM), sum(r["label"] in SCAM for r in rows))
    return m


def main():
    a = sys.argv[1:]
    min_share = float(a[a.index("--min-share") + 1]) if "--min-share" in a else 0.6
    candidate = "--candidate" in a
    gates = [{g["id"]: g for g in load(a[0])}, {g["id"]: g for g in load(a[1])}]
    lines = [f"min_share={min_share} candidate={candidate}", ""]
    for key, (test, pf, gi) in SETS.items():
        rows = load(ROOT / test)
        P = {x["id"]: x["pred"] for x in load(RES / pf)}
        # --candidate: baseline = the shipping policy WITH the gate; compare adding the candidate rule on top.
        before = run(rows, P, gates[gi], min_share, gate=candidate, candidate=False)
        after = run(rows, P, gates[gi], min_share, gate=True, candidate=candidate)
        mb, ma = measures(rows, before), measures(rows, after)
        lines.append(f"## {key} (v1)")
        lines += [f"| {k} | {mb[k][0]} of {mb[k][1]} | {ma[k][0]} of {ma[k][1]} |" for k in ma]
        moved = Counter()
        for r in rows:
            if r["label"] in SCAM and not after[r["id"]][1]:
                moved[f"{before[r['id']][0]}->{after[r['id']][0]}"] += 1
        lines.append(f"untrusted scam rows, level before->after: {dict(moved)}")
        lost = [r["id"] for r in rows if r["label"] in SCAM and before[r["id"]][0] == "loud" and after[r["id"]][0] != "loud"]
        lines.append(f"LOUD SCAMS LOST: {len(lost)} {lost}")
        lines.append("")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
