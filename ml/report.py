"""Side-by-side metrics for local_test result files (CLAUDE.md §8). Counts only, no message text.

Usage: python -I ml/report.py ml/results/a.jsonl ml/results/b.jsonl [--out ml/results/report.md] [--test data/private/local_test.jsonl]
       A result arg may be "path=Column name" to set the column header (default: derived from the file name).

Alert policy here = LABEL ONLY: impersonation/phishing/money_bait = loud, suspicious = quiet, normal = none.
The safety rule (risky link + unknown sender) and the strong-signal rule are NOT applied (frozen later, CLAUDE.md §6/§8).
"""
import argparse, json, statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS = ("impersonation", "phishing", "money_bait", "suspicious", "normal")
SCAM = {"impersonation", "phishing", "money_bait"}
FIDELITY = ("*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). "
            "Written rows = documented_template / rule_based, written by the project agent to the same label definitions "
            "as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are "
            "written, none real.")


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
    ap.add_argument("--note", help="extra line printed under the header")
    a = ap.parse_args()

    rows = [json.loads(l) for l in Path(a.test).read_text().splitlines() if l.strip()]
    rows = [r for r in rows if r.get("lang") != "out_of_scope" and r.get("kind") != "out_of_scope"]
    by_id = {r["id"]: r for r in rows}
    models, preds, recs = [], {}, {}
    for spec in a.results:
        p, _, disp = spec.partition("=")
        m = disp.strip() or name_of(p)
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
        w("\n" + FIDELITY)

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
    if a.note:
        w(a.note + "\n")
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
          "), all written by the project agent. Never merged with a(i).")
    susp_w = sel(lambda r: r["source"] != "mishra_soni_2022" and r["label"] == "suspicious")
    susp_r = sel(lambda r: r["source"] == "mishra_soni_2022" and r["label"] == "suspicious")
    table("a(iii). Gold-suspicious rows: flagged at all (quiet or loud)",
          [("written suspicious: flagged", lambda m: f"{count(m, susp_w, lambda p: p != 'normal')} of {len(susp_w)}"),
           ("written suspicious: loud", lambda m: f"{count(m, susp_w, lambda p: level(p) == 'loud')} of {len(susp_w)}"),
           ("real old spam labelled suspicious: flagged (also in a(i))",
            lambda m: f"{count(m, susp_r, lambda p: p != 'normal')} of {len(susp_r)}")])

    # sender assignment (counted from the test file; logic in ml/build_data.py, UNKNOWN_EVERY = 3)
    real_n = sel(lambda r: r["source"] == "mishra_soni_2022" and r["label"] == "normal")
    c = lambda rs, f: sum(1 for r in rs if f(r))
    uk = lambda r: r["sender"].startswith("+44 7700 900")
    us = lambda r: r["sender"].startswith("+1 (") and " 555-01" in r["sender"]
    wr = sel(lambda r: r["source"] != "mishra_soni_2022")
    w("\n### Sender assignment\n")
    w(f"Real normals ({len(real_n)}, Mishra & Soni ham): ml/build_data.py walks them in fixed-seed order (SEED 20261128; "
      "120 tricky first, then 60 everyday) and gives every 3rd row (UNKNOWN_EVERY = 3, i % 3 == 0) an UNKNOWN sender: a fictional "
      "number from UK mobile +44 7700 900xxx or US +1 (xxx) 555-01xx. The other rows keep a saved-contact style name \"First Last\" "
      "drawn from fixed lists. The sender line must not give away the label.\n")
    w("| Group | unknown number | contact name | of which UK +44 7700 900xxx | of which US 555-01xx |")
    w("|---|---|---|---|---|")
    for lab, rs in (("all real normals", real_n),
                    ("real normals, tricky", [r for r in real_n if r["kind"] == "real_normal_tricky"]),
                    ("real normals, everyday", [r for r in real_n if r["kind"] == "real_normal_everyday"])):
        un = [r for r in rs if r["sender_kind"] == "unknown"]
        w(f"| {lab} | {len(un)} of {len(rs)} | {c(rs, lambda r: r['sender_kind'] == 'contact')} of {len(rs)} | "
          f"{c(un, uk)} | {c(un, us)} |")
    un = [r for r in real_spam if r["sender_kind"] == "unknown"]
    w(f"| real old UK spam | {len(un)} of {len(real_spam)} | {c(real_spam, lambda r: r['sender_kind'] == 'contact')} of {len(real_spam)} | "
      f"{c(un, uk)} | {c(un, us)} |")
    w(f"\nWritten rows ({len(wr)}): senders as written (names, brand IDs, unknown numbers / emails / ~Name). Sender kinds: " +
      ", ".join(f"{k} {c(wr, lambda r, k=k: r['sender_kind'] == k)}" for k in ("unknown", "contact", "brand")) +
      f". Written modern scams: " + ", ".join(f"{k} {c(written, lambda r, k=k: r['sender_kind'] == k)}" for k in ("unknown", "contact", "brand")) +
      ". False alarms on real normals per sender kind: table b(i), rows 'sender contact' / 'sender unknown'.")

    # b. false alarms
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
    mets = [("exact label, all rows", lambda m: acc(m, rows)),
            ("exact label, real old UK spam", lambda m: acc(m, real_spam)),
            ("exact label, written modern scams", lambda m: acc(m, written)),
            ("exact label, real normals", lambda m: acc(m, real_n)),
            ("exact label, written suspicious + normals", lambda m: acc(m, susp_w + wn))]
    for lg in sorted({r["lang"] for r in rows}):
        mets.append((f"exact label, lang {lg}", lambda m, lg=lg: acc(m, [r for r in rows if r["lang"] == lg])))
    for lab in LABELS:
        for origin, real in (("real", True), ("written", False)):
            rs = [r for r in rows if r["label"] == lab and (r["source"] == "mishra_soni_2022") == real]
            if rs:
                tag = {"real": "real old UK spam" if lab != "normal" else "real", "written": "written"}[origin]
                mets.append((f"gold {lab} ({tag}): correct", lambda m, rs=rs: acc(m, rs)))
    dist = lambda m: ", ".join(f"{l} {sum(1 for r in rows if preds[m].get(r['id']) == l)}" for l in LABELS)
    mets.append(("predicted label counts", dist))
    table("d. Accuracy", mets)
    for m in models:
        w(f"\nConfusion matrix, {m} (rows = gold, split real / written; columns = predicted):\n")
        cols = list(LABELS) + ["error"]
        w("| gold \\ pred | " + " | ".join(cols) + " |")
        w("|---|" + "---|" * len(cols))
        for g in LABELS:
            for origin, real in (("real", True), ("written", False)):
                cc = defaultdict(int)
                rs = [r for r in rows if r["label"] == g and (r["source"] == "mishra_soni_2022") == real]
                if not rs:
                    continue
                for r in rs:
                    p = preds[m].get(r["id"])
                    cc[p if p in LABELS else "error"] += 1
                tag = ("real old UK spam" if g != "normal" else "real") if real else "written"
                w(f"| {g} ({tag}) | " + " | ".join(str(cc[x]) for x in cols) + " |")
        w("\n" + FIDELITY)

    # e. latency / tokens
    w("\n### e. Latency and tokens per message\n")
    def lat_of(m):
        return sorted(x["latency_ms"] for x in recs[m] if x.get("latency_ms") is not None and x.get("pred"))

    def lat_stat(m, f):
        lat = lat_of(m)
        return f"{f(lat):.0f}" if lat else "-"

    def tok_mean(m, k):
        v = [x[k] for x in recs[m] if x.get("pred") and x.get(k) is not None]
        return f"{statistics.mean(v):.1f}" if v else "-"
    w("| Measure | " + " | ".join(models) + " |")
    w("|---|" + "---|" * len(models))
    for label, fn in (
            ("latency mean ms per message", lambda m: lat_stat(m, statistics.mean)),
            ("latency median ms per message", lambda m: lat_stat(m, statistics.median)),
            ("latency p95 ms per message", lambda m: lat_stat(m, lambda l: l[min(len(l) - 1, int(0.95 * len(l)))])),
            ("prompt tokens mean", lambda m: tok_mean(m, "prompt_tokens")),
            ("output tokens mean", lambda m: tok_mean(m, "completion_tokens")),
            ("thinking tokens mean", lambda m: tok_mean(m, "thought_tokens")),
            ("rows with error", lambda m: f"{sum(1 for x in recs[m] if x.get('error'))} of {len(recs[m])}"),
            ("retries", lambda m: str(sum(x.get("attempts", 1) - 1 for x in recs[m])) if any("attempts" in x for x in recs[m]) else "-")):
        w(f"| {label} | " + " | ".join(fn(m) for m in models) + " |")
    w("\nLatency over answered rows only; p95 = sorted[int(0.95 n)].")
    w("\nQwen latency = Mac llama-server (llama.cpp) wall clock (not the phone). Gemini latency = wall clock per request from the Mac, incl. network.")
    w("\n" + FIDELITY)

    text = "\n".join(out) + "\n"
    print(text)
    if a.out:
        Path(a.out).write_text(text)


if __name__ == "__main__":
    main()
