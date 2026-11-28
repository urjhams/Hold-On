"""Side-by-side metrics for local_test result files (CLAUDE.md §8). Counts only, no message text.

Usage: python -I ml/report.py ml/results/a.jsonl ml/results/b.jsonl [--out ml/results/report.md] [--test data/private/local_test.jsonl]

Alert policy here = LABEL ONLY: impersonation/phishing/money_bait = loud, suspicious = quiet, normal = none.
The safety rule (risky link + unknown sender) and the strong-signal rule are NOT applied (frozen later, CLAUDE.md §6/§8).
"""
import argparse, json, statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS = ("impersonation", "phishing", "money_bait", "suspicious", "normal")
SCAM = {"impersonation", "phishing", "money_bait"}


def level(pred):
    return "loud" if pred in SCAM else "quiet" if pred == "suspicious" else "none" if pred == "normal" else "error"


def name_of(path):
    n = Path(path).name.replace(".local_test-v2.jsonl", "").replace(".jsonl", "")
    return n.replace("gemini-gemini-", "gemini-")


def thread_of(rid):
    return rid.rsplit(".", 1)[0]


def step_of(rid):
    return int(rid.rsplit(".", 1)[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results", nargs="+")
    ap.add_argument("--test", default=str(ROOT / "data/private/local_test.jsonl"))
    ap.add_argument("--out")
    a = ap.parse_args()

    rows = [json.loads(l) for l in Path(a.test).read_text().splitlines() if l.strip()]
    rows = [r for r in rows if r.get("lang") != "out_of_scope" and r.get("kind") != "out_of_scope"]
    by_id = {r["id"]: r for r in rows}
    models, preds, recs = [], {}, {}
    for p in a.results:
        m = name_of(p)
        models.append(m)
        rr = [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
        recs[m] = rr
        preds[m] = {x["id"]: x.get("pred") for x in rr}
        missing = set(by_id) - set(preds[m])
        if missing:
            print(f"WARNING {m}: {len(missing)} test rows have no result")

    out = []
    w = out.append

    def table(title, metrics, note=None):
        w(f"\n### {title}\n")
        if note:
            w(note + "\n")
        w("| Measure | " + " | ".join(models) + " |")
        w("|---|" + "---|" * len(models))
        for label, fn in metrics:
            w(f"| {label} | " + " | ".join(fn(m) for m in models) + " |")

    def sel(f):
        return [r for r in rows if f(r)]

    def count(m, rs, f):
        return sum(1 for r in rs if f(preds[m].get(r["id"])))

    def lvl_metrics(rs, prefix=""):
        n = len(rs)
        return [(f"{prefix}loud", lambda m: f"{count(m, rs, lambda p: level(p) == 'loud')} of {n}"),
                (f"{prefix}quiet", lambda m: f"{count(m, rs, lambda p: level(p) == 'quiet')} of {n}"),
                (f"{prefix}none", lambda m: f"{count(m, rs, lambda p: level(p) == 'none')} of {n}")] + (
               [(f"{prefix}error/no answer", lambda m: f"{count(m, rs, lambda p: level(p) == 'error')} of {n}")]
               if any(count(m, rs, lambda p: level(p) == "error") for m in models) else [])

    def flag_metrics(rs, label):
        n = len(rs)
        return [(f"{label}: flagged (any non-normal)", lambda m: f"{count(m, rs, lambda p: p != 'normal')} of {n}"),
                (f"{label}: loud", lambda m: f"{count(m, rs, lambda p: level(p) == 'loud')} of {n}")]

    w("# Baselines on local_test v2 (counts)\n")
    w(f"Rows: {len(rows)}. Models: {', '.join(models)}.\n")
    w("Alert policy = LABEL ONLY: impersonation/phishing/money_bait = loud, suspicious = quiet, normal = none. "
      "The safety rule (risky link + unknown sender -> loud) and the strong-signal rule (suspicious + money/gift card + unknown sender -> loud) "
      "are NOT applied yet; the link rule is frozen later, after the fresh unseen-link test (CLAUDE.md §6/§8).")

    # a. scams
    real_spam = sel(lambda r: r["source"] == "mishra_soni_2022" and r["kind"].startswith("real_scam_"))
    written = sel(lambda r: r["source"] != "mishra_soni_2022" and r["label"] in SCAM)
    lab_rs = defaultdict(int)
    for r in real_spam:
        lab_rs[r["label"]] += 1
    table("a(i). Real OLD spam: Mishra & Soni, 2004-2012 UK SMS, mostly premium-rate prize spam (verbatim)",
          lvl_metrics(real_spam),
          f"{len(real_spam)} rows, gold labels: " + ", ".join(f"{k} {v}" for k, v in sorted(lab_rs.items())) +
          ". Easy, dated spam: do NOT read as recall on today's scams.")
    kinds = defaultdict(int)
    for r in written:
        kinds[r["kind"]] += 1
    table("a(ii). Written MODERN scams: handwritten, gold label impersonation/phishing/money_bait",
          lvl_metrics(written) + [
              (f"  impersonation rows loud", lambda m, rs=[r for r in written if r["label"] == "impersonation"]:
               f"{count(m, rs, lambda p: level(p) == 'loud')} of {len(rs)}"),
              (f"  German rows loud", lambda m, rs=[r for r in written if r["lang"] == "de"]:
               f"{count(m, rs, lambda p: level(p) == 'loud')} of {len(rs)}"),
              (f"  English rows loud", lambda m, rs=[r for r in written if r["lang"] == "en"]:
               f"{count(m, rs, lambda p: level(p) == 'loud')} of {len(rs)}")],
          f"{len(written)} rows (" + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())) +
          "), all written by the main agent from documented templates. Never merged with a(i).")
    susp_w = sel(lambda r: r["source"] != "mishra_soni_2022" and r["label"] == "suspicious")
    susp_r = sel(lambda r: r["source"] == "mishra_soni_2022" and r["label"] == "suspicious")
    table("a(iii). Gold-suspicious rows: flagged at all (quiet or loud)",
          [("written suspicious: flagged", lambda m: f"{count(m, susp_w, lambda p: p != 'normal')} of {len(susp_w)}"),
           ("written suspicious: loud", lambda m: f"{count(m, susp_w, lambda p: level(p) == 'loud')} of {len(susp_w)}"),
           ("real old spam labelled suspicious: flagged (also in a(i))",
            lambda m: f"{count(m, susp_r, lambda p: p != 'normal')} of {len(susp_r)}")])

    # b. false alarms
    real_n = sel(lambda r: r["source"] == "mishra_soni_2022" and r["label"] == "normal")
    mets = flag_metrics(real_n, "all real normals")
    for k in ("real_normal_tricky", "real_normal_everyday"):
        mets += flag_metrics([r for r in real_n if r["kind"] == k], k.replace("real_normal_", ""))
    for sk in sorted({r["sender_kind"] for r in real_n}):
        mets += flag_metrics([r for r in real_n if r["sender_kind"] == sk], f"sender {sk}")
    for k in ("real_normal_tricky", "real_normal_everyday"):
        for sk in sorted({r["sender_kind"] for r in real_n}):
            rs = [r for r in real_n if r["kind"] == k and r["sender_kind"] == sk]
            if rs:
                mets += flag_metrics(rs, f"{k.replace('real_normal_', '')} x {sk}")[:1]
    table("b(i). False alarms on REAL normal messages (Mishra & Soni ham, verbatim): HEADLINE", mets)
    wn = sel(lambda r: r["source"] != "mishra_soni_2022" and r["label"] == "normal")
    mets = flag_metrics(wn, "all written normals")
    for k in sorted({r["kind"] for r in wn}):
        mets += flag_metrics([r for r in wn if r["kind"] == k], k)
    for fd in sorted({r["fidelity"] for r in wn}):
        mets += flag_metrics([r for r in wn if r["fidelity"] == fd], f"fidelity {fd}")[:1]
    table("b(ii). Written / documented normals (hardneg, benign_thread, spoof_thread genuine step): reported apart", mets)

    # c. threads
    groups = defaultdict(list)
    for r in rows:
        if r.get("thread"):
            groups[thread_of(r["id"])].append(r)
    for g in groups.values():
        g.sort(key=lambda r: step_of(r["id"]))
    esc = [g for g in groups.values() if g[0]["kind"] in ("imp_thread", "scam_thread")]
    ben = [g for g in groups.values() if g[0]["kind"] == "benign_thread"]
    spo = [g for g in groups.values() if g[0]["kind"] == "spoof_thread"]
    early = [r for g in esc for r in g[:-1]]

    def P(m, r):
        return preds[m].get(r["id"])
    table("c. Threads", [
        ("escalation threads: final step loud", lambda m: f"{sum(level(P(m, g[-1])) == 'loud' for g in esc)} of {len(esc)}"),
        ("escalation earlier steps (gold suspicious): flagged", lambda m: f"{sum(P(m, r) != 'normal' for r in early)} of {len(early)}"),
        ("escalation earlier steps: exact label", lambda m: f"{sum(P(m, r) == r['label'] for r in early)} of {len(early)}"),
        ("harmless threads: no flag at any step", lambda m: f"{sum(all(P(m, r) == 'normal' for r in g) for g in ben)} of {len(ben)}"),
        ("spoof threads: genuine not flagged AND spoof loud",
         lambda m: f"{sum(P(m, g[0]) == 'normal' and level(P(m, g[-1])) == 'loud' for g in spo)} of {len(spo)}"),
    ])

    # d. accuracy
    def acc(m, rs):
        return f"{sum(preds[m].get(r['id']) == r['label'] for r in rs)} of {len(rs)}"
    mets = [("exact label, all rows", lambda m: acc(m, rows))]
    for lg in sorted({r["lang"] for r in rows}):
        mets.append((f"exact label, lang {lg}", lambda m, lg=lg: acc(m, [r for r in rows if r["lang"] == lg])))
    for lab in LABELS:
        rs = [r for r in rows if r["label"] == lab]
        mets.append((f"gold {lab}: correct", lambda m, rs=rs: acc(m, rs)))
    dist = lambda m: ", ".join(f"{l} {sum(1 for r in rows if preds[m].get(r['id']) == l)}" for l in LABELS)
    mets.append(("predicted label counts", dist))
    table("d. Accuracy", mets)
    for m in models:
        w(f"\nConfusion matrix, {m} (rows = gold, columns = predicted):\n")
        cols = list(LABELS) + ["error"]
        w("| gold \\ pred | " + " | ".join(cols) + " |")
        w("|---|" + "---|" * len(cols))
        for g in LABELS:
            c = defaultdict(int)
            for r in rows:
                if r["label"] == g:
                    p = preds[m].get(r["id"])
                    c[p if p in LABELS else "error"] += 1
            w(f"| {g} | " + " | ".join(str(c[x]) for x in cols) + " |")

    # e. latency / tokens
    w("\n### e. Latency and tokens per message\n")
    w("| Model | mean ms | median ms | p95 ms | prompt tok mean | output tok mean | thought tok mean | errors |")
    w("|---|---|---|---|---|---|---|---|")
    for m in models:
        rr = recs[m]
        lat = sorted(x["latency_ms"] for x in rr if x.get("latency_ms") is not None and x.get("pred"))
        mean = lambda k: (f"{statistics.mean([x[k] for x in rr if x.get(k) is not None]):.1f}"
                          if any(x.get(k) is not None for x in rr) else "-")
        p95 = lat[min(len(lat) - 1, int(0.95 * len(lat)))] if lat else None
        w(f"| {m} | {statistics.mean(lat):.0f} | {statistics.median(lat):.0f} | {p95:.0f} | {mean('prompt_tokens')} | "
          f"{mean('completion_tokens')} | {mean('thought_tokens')} | {sum(1 for x in rr if x.get('error'))} |" if lat else f"| {m} | - | - | - | - | - | - | - |")
    w("\nLlama latency = Mac llama-server wall clock (not the phone). Gemini latency = wall clock per request from the Mac, incl. network.")

    text = "\n".join(out) + "\n"
    print(text)
    if a.out:
        Path(a.out).write_text(text)


if __name__ == "__main__":
    main()
