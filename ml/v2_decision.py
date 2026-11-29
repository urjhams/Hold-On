"""Data v2 decision (Quân's rule, fixed in advance). v2 replaces v1 only if, on BOTH sender forms (original numbers and the
"No Name" variants): (1) real normals flagged on local_test v2 AND fresh_check_v3 lower than v1 by >= 3; on local_test v2:
(2) loud scams (real old spam + written scams) not lower than v1 by more than 1; (3) escalation threads final step loud 9/9;
(4) rule-written normals flagged at most v1 + 1; (5) harmless threads never flagged >= v1; and on local_test v2 AND fresh_check_v3:
(6) real normals from CONTACT senders flagged at most v1 + 2 (training dropped everyday contact chats 301 -> 150; a better total
does not excuse more alarms on friends and family). Full app policy (ml/signals.level).
Writes ml/results/v2-decision.md (counts only). Usage: python -I ml/v2_decision.py"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import signals  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "ml/results"
SCAM = {"impersonation", "phishing", "money_bait"}
SETS = {  # (set, form) -> (test file, v1 preds, v2 preds)
    ("local_test v2", "numbers"): ("data/private/local_test.jsonl", "trained-qwen3-0.6b-q8_0.local_test-v2.jsonl",
                                   "trained-qwen3-0.6b-v2-q8_0.local_test-v2.jsonl"),
    ("local_test v2", "No Name"): ("data/private/local_test_v2_nn.jsonl", "trained-qwen3-0.6b-v1-q8_0.local_test-v2-nn.jsonl",
                                   "trained-qwen3-0.6b-v2-q8_0.local_test-v2-nn.jsonl"),
    ("fresh_check_v3", "numbers"): ("data/private/fresh_check_v3.jsonl", "trained-qwen3-0.6b-v1-q8_0.fresh_check_v3.jsonl",
                                    "trained-qwen3-0.6b-v2-q8_0.fresh_check_v3.jsonl"),
    ("fresh_check_v3", "No Name"): ("data/private/fresh_check_v3_nn.jsonl", "trained-qwen3-0.6b-v1-q8_0.fresh_check_v3-nn.jsonl",
                                    "trained-qwen3-0.6b-v2-q8_0.fresh_check_v3-nn.jsonl"),
}


def load(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def measures(rows, P):
    lv = {r["id"]: signals.level(P[r["id"]], signals.extract(r["body"], r["sender"]))[0] for r in rows}
    fl = lambda rs: sum(lv[r["id"]] != "none" for r in rs)
    ld = lambda rs: sum(lv[r["id"]] == "loud" for r in rs)
    rn = [r for r in rows if r["source"] == "mishra_soni_2022" and r["label"] == "normal"]
    th = {}
    for r in rows:
        if r["thread"]:
            th.setdefault(r["id"].split(".")[0], []).append(r)
    esc = [t for t in th.values() if t[0]["kind"] in ("imp_thread", "scam_thread")]
    harm = [t for t in th.values() if t[0]["kind"] == "benign_thread"]
    real_spam = [r for r in rows if r["source"] == "mishra_soni_2022" and r["kind"].startswith("real_scam") and r["label"] in SCAM]
    written_scam = [r for r in rows if r["source"] == "handwritten" and r["label"] in SCAM]
    written_norm = [r for r in rows if r["source"] == "handwritten" and r["label"] == "normal"]
    sub = lambda f: [r for r in rn if f(r)]
    m = {
        "real normals flagged": (fl(rn), len(rn)), "real normals loud": (ld(rn), len(rn)),
        "... tricky flagged": (fl(sub(lambda r: r["kind"] == "real_normal_tricky")), len(sub(lambda r: r["kind"] == "real_normal_tricky"))),
        "... everyday flagged": (fl(sub(lambda r: r["kind"] == "real_normal_everyday")), len(sub(lambda r: r["kind"] == "real_normal_everyday"))),
        "... contact sender flagged": (fl(sub(lambda r: r.get("sender_kind") == "contact")), len(sub(lambda r: r.get("sender_kind") == "contact"))),
        "... unknown sender flagged": (fl(sub(lambda r: r.get("sender_kind") == "unknown")), len(sub(lambda r: r.get("sender_kind") == "unknown"))),
        "... unknown sender loud": (ld(sub(lambda r: r.get("sender_kind") == "unknown")), len(sub(lambda r: r.get("sender_kind") == "unknown"))),
    }
    if real_spam or written_scam:
        m.update({
            "loud scams (real + written)": (ld(real_spam) + ld(written_scam), len(real_spam) + len(written_scam)),
            "... real old spam loud": (ld(real_spam), len(real_spam)), "... written scams loud": (ld(written_scam), len(written_scam)),
            "escalation threads final step loud": (sum(lv[t[-1]["id"]] == "loud" for t in esc), len(esc)),
            "harmless threads never flagged": (sum(all(lv[r["id"]] == "none" for r in t) for t in harm), len(harm)),
            "rule-written normals flagged": (fl(written_norm), len(written_norm)),
        })
    m["exact label"] = (sum(P[r["id"]] == r["label"] for r in rows), len(rows))
    return m


def main():
    M = {}
    for key, (test, f1, f2) in SETS.items():
        rows = load(ROOT / test)
        p1 = {x["id"]: x["pred"] for x in load(RES / f1)}
        p2 = {x["id"]: x["pred"] for x in load(RES / f2)}
        if not (set(p1) == set(p2) == {r["id"] for r in rows}):
            raise ValueError(key)
        M[key] = (measures(rows, p1), measures(rows, p2))
    checks = []
    for form in ("numbers", "No Name"):
        for st in ("local_test v2", "fresh_check_v3"):
            a, b = M[(st, form)]
            v1, v2 = a["real normals flagged"][0], b["real normals flagged"][0]
            checks.append((form, f"(1) {st}: real normals flagged, v2 <= v1 - 3", v1, v2, v2 <= v1 - 3))
            k = "... contact sender flagged"
            checks.append((form, f"(6) {st}: real normals from contact senders flagged, v2 <= v1 + 2", a[k][0], b[k][0], b[k][0] <= a[k][0] + 2))
        a, b = M[("local_test v2", form)]
        k = "loud scams (real + written)"
        checks.append((form, "(2) local_test v2: loud scams, v2 >= v1 - 1", a[k][0], b[k][0], b[k][0] >= a[k][0] - 1))
        k = "escalation threads final step loud"
        checks.append((form, "(3) local_test v2: escalation threads final step loud, v2 = 9/9", a[k][0], b[k][0], b[k][0] == b[k][1] == 9))
        k = "rule-written normals flagged"
        checks.append((form, "(4) local_test v2: rule-written normals flagged, v2 <= v1 + 1", a[k][0], b[k][0], b[k][0] <= a[k][0] + 1))
        k = "harmless threads never flagged"
        checks.append((form, "(5) local_test v2: harmless threads never flagged, v2 >= v1", a[k][0], b[k][0], b[k][0] >= a[k][0]))
    verdict = all(c[4] for c in checks)
    out = ["# Data v2 decision: trained Qwen3-0.6B v2 vs v1 (Q8_0, full app policy)", "",
           "Counts only, no message text. Sets: local_test v2 (324 rows, never uploaded) and the blind fresh_check_v3 (100 unused real",
           "normals, built before any model saw it). Each set in two sender forms: the original fictional numbers, and \"No Name\" (every",
           "Messages row from an unknown phone number gets the literal sender \"No Name\", which the iOS 27 trigger passes; ids unchanged).", ""]
    keys = list(M[("local_test v2", "numbers")][0])
    hdr = [f"{st} / {form}" for (st, form) in SETS]
    out += ["| Measure | " + " | ".join(f"{h}: v1 | v2" for h in hdr) + " |", "|---|" + "---|---|" * len(SETS)]
    for k in keys:
        cells = []
        for key in SETS:
            a, b = M[key]
            cells += [f"{a[k][0]} of {a[k][1]}" if k in a else "-", f"{b[k][0]} of {b[k][1]}" if k in b else "-"]
        out.append(f"| {k} | " + " | ".join(cells) + " |")
    out += ["", "## Rule (fixed in advance) and checks", "",
            "v2 replaces v1 only if every check passes on BOTH sender forms; otherwise v1 stays.", "",
            "| Form | Check | v1 | v2 | Pass |", "|---|---|---|---|---|"]
    out += [f"| {f} | {c} | {x} | {y} | {'PASS' if ok else 'FAIL'} |" for f, c, x, y, ok in checks]
    out += ["", f"**Verdict: {'v2 replaces v1' if verdict else 'keep v1'}** ({sum(c[4] for c in checks)} of {len(checks)} checks pass)."]
    (RES / "v2-decision.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
