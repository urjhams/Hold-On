"""WS3 numbers pack for README and slides, from EXISTING result files only (no model runs, no API calls).
Reads ml/results/*.jsonl + *.meta.json + link test *.md, data/private test files (labels/kinds only), models/ file sizes and,
optionally, a phone run log (--runs <runs.jsonl>, aggregates only). Writes counts only, never message text, senders or ids:
  ml/results/numbers-pack.md, ml/results/readme-numbers-section.md, docs/numbers-chart.png
Usage: <python with matplotlib> -I ml/numbers_pack.py [--runs <runs.jsonl copied from the phone>]"""
import json, re, statistics, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import signals  # noqa: E402
from v2_decision import measures  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "ml/results"
SCAM = {"impersonation", "phishing", "money_bait"}
STANDIN = "+44 7700 900000"  # CheckMessageIntent.modelSenderForPlaceholder (v1 stopgap)
BT = "\x60"


def load(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def preds(name):
    return {x["id"]: x["pred"] for x in load(RES / name)}


def lat(name):
    v = [x["latency_ms"] for x in load(RES / name) if x.get("latency_ms") is not None]
    return statistics.median(v) if v else None


LT = load(ROOT / "data/private/local_test.jsonl")
LT_NN = load(ROOT / "data/private/local_test_v2_nn.jsonl")
FC = load(ROOT / "data/private/fresh_check_v3.jsonl")
FC_NN = load(ROOT / "data/private/fresh_check_v3_nn.jsonl")

MODELS = {  # local_test v2, original sender numbers
    "base": ("stock Qwen3-0.6B (untrained)", "stock-qwen3-0.6b-q8_0.local_test-v2.jsonl"),
    "v1": ("trained Qwen3-0.6B v1 (ours)", "trained-qwen3-0.6b-q8_0.local_test-v2.jsonl"),
    "g31": ("Gemini 3.1 Pro (cloud)", "gemini-gemini-3.1-pro-preview.local_test-v2.jsonl"),
    "g4c": ("Gemini 4 Carbon (cloud)", "gemini-gemini-4-carbon.local_test-v2.jsonl"),
    "q4": ("trained v1 Q4_K_M", "trained-qwen3-0.6b-q4_k_m.local_test-v2.jsonl"),
    "c17": ("trained Qwen3-1.7B", "trained-qwen3-1.7b-q8_0.local_test-v2.jsonl"),
}


def full(rows, P):
    """policy_report.py measures (full app policy: policy B + safety rule), as (n, of) or (loud, quiet, none, of)."""
    lv = {r["id"]: signals.level(P[r["id"]], signals.extract(r["body"], r["sender"]))[0] for r in rows}
    fl = lambda rs: (sum(lv[r["id"]] != "none" for r in rs), len(rs))
    ld = lambda rs: (sum(lv[r["id"]] == "loud" for r in rs), len(rs))
    lqn = lambda rs: tuple([sum(lv[r["id"]] == k for r in rs) for k in ("loud", "quiet", "none")] + [len(rs)])
    ms = lambda r: r["source"] == "mishra_soni_2022"
    rn = [r for r in rows if ms(r) and r["label"] == "normal"]
    th = {}
    for r in rows:
        if r["thread"]:
            th.setdefault(r["id"].split(".")[0], []).append(r)
    kind = lambda *k: [t for t in th.values() if t[0]["kind"] in k]
    sub = lambda f: [r for r in rn if f(r)]
    return {
        "rn_fl": fl(rn), "rn_ld": ld(rn),
        "tricky_fl": fl(sub(lambda r: r["kind"] == "real_normal_tricky")), "tricky_ld": ld(sub(lambda r: r["kind"] == "real_normal_tricky")),
        "every_fl": fl(sub(lambda r: r["kind"] == "real_normal_everyday")), "every_ld": ld(sub(lambda r: r["kind"] == "real_normal_everyday")),
        "contact_fl": fl(sub(lambda r: r.get("sender_kind") == "contact")), "contact_ld": ld(sub(lambda r: r.get("sender_kind") == "contact")),
        "unknown_fl": fl(sub(lambda r: r.get("sender_kind") == "unknown")), "unknown_ld": ld(sub(lambda r: r.get("sender_kind") == "unknown")),
        "wn_fl": fl([r for r in rows if r["source"] == "handwritten" and r["label"] == "normal"]),
        "spam": lqn([r for r in rows if ms(r) and r["kind"].startswith("real_scam") and r["label"] in SCAM]),
        "spam_susp_fl": fl([r for r in rows if ms(r) and r["kind"].startswith("real_scam") and r["label"] == "suspicious"]),
        "wscam": lqn([r for r in rows if r["source"] == "handwritten" and r["label"] in SCAM]),
        "wsusp_fl": fl([r for r in rows if r["source"] == "handwritten" and r["label"] == "suspicious"]),
        "esc": (sum(lv[t[-1]["id"]] == "loud" for t in kind("imp_thread", "scam_thread")), len(kind("imp_thread", "scam_thread"))),
        "harm": (sum(all(lv[r["id"]] == "none" for r in t) for t in kind("benign_thread")), len(kind("benign_thread"))),
        "spoof": (sum(lv[t[0]["id"]] == "none" and lv[t[-1]["id"]] == "loud" for t in kind("spoof_thread")), len(kind("spoof_thread"))),
        "exact": (sum(P[r["id"]] == r["label"] for r in rows), len(rows)),
    }


of = lambda t: f"{t[0]} of {t[1]}"
lqn_s = lambda t: f"{t[0]} / {t[1]} / {t[2]} of {t[3]}"
fl_ld = lambda a, b: f"{a[0]} / {b[0]} of {a[1]}"
ms_s = lambda v: "-" if v is None else (f"{v / 1000:.1f} s" if v >= 1000 else f"{v:.0f} ms")
scam_ld = lambda f: f["spam"][0] + f["wscam"][0]


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out


FID = ("Fidelity: real rows are verbatim English UK SMS 2004-2012 (Mishra & Soni 2022, CC BY 4.0); the real scams are mostly "
       "old premium-rate prize spam. All German and all impersonation rows are written (not real), to the same label definitions "
       "as the system prompt, so they are likely easier for a big model. Rule-written normals are reported apart, never mixed "
       "into the real-normal false-alarm count.")


def mb(name):
    p = ROOT / "models" / name
    return f"{p.stat().st_size / 1e6:.0f} MB" if p.exists() else "not found"


def parse_link(p):
    out, sec = {}, None
    for line in open(p):
        m = re.match(r"## (.+?): (\d+) rows", line)
        if m:
            sec = m.group(1)
            out[sec] = {"n": int(m.group(2))}
            continue
        m = re.match(r"- (.+): (\d+) of (\d+)$", line.strip())
        if sec and m:
            out[sec][m.group(1)] = int(m.group(2))
    return out


def main():
    runs_path = None
    if "--runs" in sys.argv:
        runs_path = Path(sys.argv[sys.argv.index("--runs") + 1])
    F = {k: full(LT, preds(f)) for k, (_, f) in MODELS.items()}
    meta31 = json.load(open(RES / "gemini-gemini-3.1-pro-preview.local_test-v2.meta.json"))
    meta4c = json.load(open(RES / "gemini-gemini-4-carbon.local_test-v2.meta.json"))
    L = {k: lat(f) for k, (_, f) in MODELS.items()}
    md = ["# Hold On: numbers pack (Saturday, counts only)", "",
          f"Generated by {BT}ml/numbers_pack.py{BT} from existing result files; no model was run for this file. Every count is on",
          "local_test v2 (324 rows, never uploaded; 180 real normal texts) unless a table says otherwise. \"Flagged\" = any",
          "alert (quiet or loud); \"loud\" = time-sensitive alert. Full app policy = policy B + the safety rule (risky link shape",
          "+ unknown sender -> loud) + the strong signal (suspicious + money/gift card + unknown sender -> loud), link matcher v2,",
          f"same rules as the app ({BT}ml/signals.py{BT} = {BT}Packages/HoldOnCore{BT}). Levels are per row; the app also posts only when a",
          "sender's level rises.", ""]

    # a. base vs v1 vs Gemini
    cols = ["base", "v1", "g31", "g4c"]
    md += ["## a. Base vs trained vs cloud (local_test v2, full app policy)", ""]
    rows = [
        ["**Real normal texts flagged / loud** (headline false alarms)"] + [f"**{fl_ld(F[c]['rn_fl'], F[c]['rn_ld'])}**" for c in cols],
        ["... tricky (sound like scams), flagged / loud"] + [fl_ld(F[c]["tricky_fl"], F[c]["tricky_ld"]) for c in cols],
        ["... everyday chat, flagged / loud"] + [fl_ld(F[c]["every_fl"], F[c]["every_ld"]) for c in cols],
        ["... from a contact, flagged / loud"] + [fl_ld(F[c]["contact_fl"], F[c]["contact_ld"]) for c in cols],
        ["... from an unknown sender, flagged / loud"] + [fl_ld(F[c]["unknown_fl"], F[c]["unknown_ld"]) for c in cols],
        ["Rule-written normals (apart), flagged"] + [of(F[c]["wn_fl"]) for c in cols],
        ["**Real old UK spam, loud / quiet / none**"] + [lqn_s(F[c]["spam"]) for c in cols],
        ["Real old spam labelled suspicious, flagged"] + [of(F[c]["spam_susp_fl"]) for c in cols],
        ["**Written modern scams, loud / quiet / none**"] + [lqn_s(F[c]["wscam"]) for c in cols],
        ["Written suspicious, flagged"] + [of(F[c]["wsusp_fl"]) for c in cols],
        ["Escalation threads (Hallo Mama etc.), final step loud"] + [of(F[c]["esc"]) for c in cols],
        ["Harmless threads, no step flagged"] + [of(F[c]["harm"]) for c in cols],
        ["Spoof threads, genuine none + spoof loud"] + [of(F[c]["spoof"]) for c in cols],
        ["Exact label, all rows"] + [of(F[c]["exact"]) for c in cols],
        ["Latency per message, median"] + [f"{ms_s(L['base'])} (Mac)", f"{ms_s(L['v1'])} (Mac); ~0.5 s on iPhone (f)",
                                           f"{ms_s(meta31['latency_ms']['median'])} (p95 {ms_s(meta31['latency_ms']['p95'])})",
                                           f"{ms_s(meta4c['latency_ms']['median'])} (p95 {ms_s(meta4c['latency_ms']['p95'])})"],
        ["Cost per message"] + ["0 (on device)", "0 (on device)",
                                f"~\x24{meta31['cost_usd']['per_message']:.4f} (assumed list price \x242 / \x2412 per M tokens, verify)",
                                "unknown (no reliable list price)"],
        ["Bytes leaving the phone"] + ["0", "0", "whole message + prompt", "whole message + prompt"],
    ]
    md += table(["Measure"] + [MODELS[c][0] for c in cols], rows)
    t31 = meta31["tokens"]
    md += ["", f"Gemini settings: same system prompt and user turn, structured output restricted to the 5 labels (text/x.enum), "
           f"temperature 0, each run ONCE over local_test v2, 0 errors. Gemini 3.1 Pro: thinking level low, "
           f"~{t31['prompt'] / meta31['rows']:.0f} prompt + {t31['thoughts'] / meta31['rows']:.0f} thinking tokens per message, "
           f"total ~\x24{meta31['cost_usd']['total']:.2f} for {meta31['rows']} rows (estimate). Gemini 4 Carbon: default thinking, "
           f"~{meta4c['tokens_per_message_mean']['prompt']:.0f} prompt + {meta4c['tokens_per_message_mean']['thoughts']:.0f} thinking "
           f"tokens per message, mean latency {ms_s(meta4c['latency_ms']['mean'])}, {meta4c['retries']} retries. Mac latency = "
           "llama-server on the evaluation Mac, not the phone; Gemini latency includes the network round trip.", "",
           f"{FID} Unknown-sender real normals: 60 of 180 (every 3rd row, fixed seed).", ""]

    # b. challenger
    c, v = F["c17"], F["v1"]
    md += ["## b. Challenger: Qwen3-1.7B vs Qwen3-0.6B (same data v1, same config)", ""]
    md += table(["Measure (local_test v2, full app policy)", "Qwen3-0.6B v1", "Qwen3-1.7B"], [
        ["Real normals flagged / loud", fl_ld(v["rn_fl"], v["rn_ld"]), fl_ld(c["rn_fl"], c["rn_ld"])],
        ["... contact / unknown sender flagged", f"{v['contact_fl'][0]} / {v['unknown_fl'][0]}", f"{c['contact_fl'][0]} / {c['unknown_fl'][0]}"],
        ["Loud scams (32 real old spam + 41 written)", f"{scam_ld(v)} of 73", f"{scam_ld(c)} of 73"],
        ["Escalation threads final step loud", of(v["esc"]), of(c["esc"])],
        ["Harmless threads never flagged", of(v["harm"]), of(c["harm"])],
        ["Exact label", of(v["exact"]), of(c["exact"])],
        ["Mac median per message", ms_s(L["v1"]), ms_s(L["c17"])],
        ["Q8_0 file", mb("scam-qwen3-0.6b-Q8_0.gguf"), mb("scam-qwen3-1.7b-Q8_0.gguf")],
        ["Phone latency", "see f", "not measured (rule already failed)"],
    ])
    md += ["", "Rule fixed in advance (CLAUDE.md section 7): replaces the main student only with >= 3 fewer real-text false alarms, "
           f"<= 2 fewer loud scam alerts AND under 2 s on the phone. Result: {c['rn_fl'][0]} vs {v['rn_fl'][0]} real normals flagged "
           f"({c['rn_fl'][0] - v['rn_fl'][0]} MORE) -> **keep Qwen3-0.6B**. Slide line: \"A 3x larger model, same data and config, "
           f"flagged more real normal texts ({c['rn_fl'][0]} vs {v['rn_fl'][0]} of 180) and was {L['c17'] / L['v1']:.1f}x slower.\" "
           "(ml/results/challenger-1.7b-decision.md)", "", FID, ""]

    # c. v2 decision + shipping pairing
    md += ["## c. Data v2 decision and the shipping pairing", "",
           "Data v2 (+364 generated unknown-sender normals, ~70% of Messages unknown-phone senders written as \"No Name\") was",
           "judged by a rule fixed before training (ml/results/v2-decision.md): **keep v1, 12 of 16 checks pass**. Failing checks:",
           "contact-sender normals on local_test (14 -> 23, both sender forms) and, with \"No Name\" senders, total real normals",
           "flagged on both sets (local_test 32 -> 42, fresh_check_v3 27 -> 29).", ""]
    ph = preds("trained-qwen3-0.6b-v1-q8_0.local_test-v2-unknown-standin.jsonl")
    v1n = preds("trained-qwen3-0.6b-q8_0.local_test-v2.jsonl")
    nn_ids = {r["id"] for r in LT_NN if r["sender"] == "No Name"}
    assert nn_ids <= set(ph), "stand-in replay must cover every No Name row"
    ship_v1 = {i: (ph[i] if i in nn_ids else p) for i, p in v1n.items()}
    S = {
        "lt_v1_ship": measures(LT_NN, ship_v1),
        "lt_v2_nn": measures(LT_NN, preds("trained-qwen3-0.6b-v2-q8_0.local_test-v2-nn.jsonl")),
        "lt_v1_num": measures(LT, v1n),
        "fc_v1_num": measures(FC, preds("trained-qwen3-0.6b-v1-q8_0.fresh_check_v3.jsonl")),
        "fc_v1_nn": measures(FC_NN, preds("trained-qwen3-0.6b-v1-q8_0.fresh_check_v3-nn.jsonl")),
        "fc_v2_nn": measures(FC_NN, preds("trained-qwen3-0.6b-v2-q8_0.fresh_check_v3-nn.jsonl")),
    }
    keys = ["real normals flagged", "... contact sender flagged", "... unknown sender flagged", "real normals loud",
            "... unknown sender loud", "loud scams (real + written)", "... real old spam loud", "... written scams loud",
            "escalation threads final step loud", "harmless threads never flagged", "rule-written normals flagged"]
    cell = lambda m, k: of(m[k]) if k in m else "-"
    md += ["Shipping pairing: each model with the sender form it ships with. The iOS 27 notification trigger passes the literal",
           f"\"No Name\" for an unknown number in Messages ({len(nn_ids)} of {len(LT_NN)} local_test rows). The shipped app (v1) swaps that",
           f"placeholder for the fixed stand-in \"{STANDIN}\" before the prompt (the model was trained on numbers); v2 would have",
           "shipped with \"No Name\" in the prompt. Policy signals see \"No Name\" (unknown sender) in both.", ""]
    md += table(["Measure", "local_test v2: v1 + stand-in (shipped)", "local_test v2: v2 + \"No Name\"",
                 "local_test v2: v1, original numbers (ref.)", "fresh_check_v3: v1, numbers (proxy, see note)",
                 "fresh_check_v3: v1 + \"No Name\" (ref.)", "fresh_check_v3: v2 + \"No Name\""],
                [[k] + [cell(S[s], k) for s in ("lt_v1_ship", "lt_v2_nn", "lt_v1_num", "fc_v1_num", "fc_v1_nn", "fc_v2_nn")] for k in keys])
    md += ["", "Note: the stand-in was replayed only on local_test (its 159 unknown-sender rows; file "
           "ml/results/trained-qwen3-0.6b-v1-q8_0.local_test-v2-unknown-standin.jsonl; all other rows use the v1 replay). On "
           "fresh_check_v3 no stand-in replay exists, so the original-number replay is the proxy (on local_test the stand-in gave the "
           "same label as the original number on 149 of 159 unknown-sender rows). fresh_check_v3 = 100 unused real normals, built "
           "blind, no scam rows.", "", FID, ""]

    # d. link test
    md += ["## d. Fresh unseen-link test (178 rows, built before any link rule was written, scored once, never tuned on)", ""]
    rule, chain = parse_link(RES / "link_test_rule.md"), parse_link(RES / "link_test_chain-trained-qwen3-0.6b-q8_0.md")
    lrows = []
    for sec, d in rule.items():
        n, ch = d["n"], chain.get(sec, {})
        chain_s = f"loud {ch.get('loud', 0)}" + (f", quiet {ch['quiet only']}" if ch.get("quiet only") else "") + f" of {n}"
        if sec.startswith("control"):
            lrows.append([sec + " (lower is better)", n, f"escalated {n - d.get('not escalated', 0)} of {n}", chain_s])
        else:
            nl = f" (no link detected: {d['no link detected']})" if d.get("no link detected") else ""
            lrows.append([sec, n, f"loud {d.get('escalated (loud)', 0)} of {n}{nl}", chain_s])
    md += table(["Set", "Rows", "Link rule alone (matcher v1)", "Full chain: trained v1 + policy (matcher v2)"], lrows)
    md += ["", "Fidelity: phishing links come from real feeds (Phishing.Database, Unit42 smishing reports); the message text around",
           "them is templated. Controls = genuine brand links from brand sender IDs and harmless shared links from new contacts.",
           "The Unit42 2026-07 DMV set has 8 bare hosts on TLDs the matcher does not know (no link detected); fixing that needs a",
           "NEW fresh set to score on. The rule-alone score used matcher v1 (scored once, before the A3 review); the chain uses v2.", ""]

    # e. Q8 vs Q4
    q = F["q4"]
    md += ["## e. Quantisation: Q8_0 (shipped) vs Q4_K_M, same trained v1", ""]
    md += table(["Measure (local_test v2, full app policy)", "Q8_0", "Q4_K_M"], [
        ["File size", mb("scam-qwen3-0.6b-Q8_0.gguf"), mb("scam-qwen3-0.6b-Q4_K_M.gguf")],
        ["Real normals flagged / loud", fl_ld(v["rn_fl"], v["rn_ld"]), fl_ld(q["rn_fl"], q["rn_ld"])],
        ["... contact sender flagged / loud", fl_ld(v["contact_fl"], v["contact_ld"]), fl_ld(q["contact_fl"], q["contact_ld"])],
        ["Real old UK spam, loud / quiet / none", lqn_s(v["spam"]), lqn_s(q["spam"])],
        ["Written modern scams, loud / quiet / none", lqn_s(v["wscam"]), lqn_s(q["wscam"])],
        ["Escalation threads final step loud", of(v["esc"]), of(q["esc"])],
        ["Harmless threads never flagged", of(v["harm"]), of(q["harm"])],
        ["Exact label", of(v["exact"]), of(q["exact"])],
        ["Mac median per message", ms_s(L["v1"]), ms_s(L["q4"])],
        ["Phone latency / memory", "see f", "not measured"],
    ])
    md += ["", f"Decision: Q8_0 stays. Q4_K_M flags fewer real normals overall but raises LOUD false alarms {v['rn_ld'][0]} -> "
           f"{q['rn_ld'][0]} of 180, and loud alarms are the ones that interrupt. File sizes: decimal MB from {BT}ls models/{BT}.", "", FID, ""]

    # f. phone
    md += ["## f. On the phone (iPhone 16 Plus, iOS 27.2, Q8_0, GPU, mmap, n_ctx 512)", ""]
    md += phone(runs_path)

    # g. distil eval
    md += ["## g. distil labs evaluation (distil_eval, 26 synthetic held-out rows, uploaded with the dataset)", "",
           *table(["Model", "Correct"], [["Base Qwen3-0.6B", "8 of 26"], ["Trained Qwen3-0.6B (v1)", "24 of 26"]]), "",
           "Source: distil labs' evaluation of the training job (CLAUDE.md section 8). Synthetic rows from the same generator as",
           "train, so this shows learning, not real-world accuracy; every real-text number above is on local_test.", ""]
    (RES / "numbers-pack.md").write_text("\n".join(md) + "\n")
    readme(F, L, meta31, meta4c, v, c)
    chart(F)
    print(json.dumps({k: {"rn": F[k]["rn_fl"], "rn_loud": F[k]["rn_ld"], "scams_loud": scam_ld(F[k])} for k in F}))
    print(json.dumps({k: {kk: S[k][kk] for kk in keys if kk in S[k]} for k in S}))


def phone(runs_path):
    lines, done = [], []
    if runs_path and runs_path.exists():
        done = [r for r in load(runs_path) if r.get("event") == "done" and r.get("total_ms")]
    num = lambda r, k: float(r[k])
    rng = lambda rs, k: f"{min(num(r, k) for r in rs):.0f}-{max(num(r, k) for r in rs):.0f}"
    med = lambda rs, k: f"{statistics.median(num(r, k) for r in rs):.0f}"
    peak = lambda rs: f"{max(num(r, 'footprint_peak_mb') for r in rs):.0f} MB"
    tr = [r for r in done if r["model"].startswith("scam-qwen3-0.6b") and r.get("source") == "intent"]
    st = [r for r in done if r["model"] == "Qwen3-0.6B-Q8_0.gguf" and r.get("source") == "intent"]
    groups = [("Trained v1, background intent, back-to-back checks (demo run, warm load)", tr),
              ("Stock Qwen3-0.6B (same size and architecture), intent, first check (cold load)", [r for r in st if num(r, "load_ms") >= 500]),
              ("Stock Qwen3-0.6B, intent, check within seconds of the previous (warm load)", [r for r in st if num(r, "load_ms") < 500])]
    rows = [[name, len(rs), f"{med(rs, 'total_ms')} ms ({rng(rs, 'total_ms')})", f"{rng(rs, 'load_ms')} ms",
             f"{rng(rs, 'prompt_ms')} ms", peak(rs)] for name, rs in groups if rs]
    if rows:
        lines += table(["Run (app run log, intent start -> label)", "Checks", "Total, median (range)", "Model load", "Prompt eval",
                        "Peak footprint"], rows)
        lines += ["", "Each check loads the model (mmap) and frees it; \"total\" = intent start to label (alert policy and notification",
                  "add a few ms). Peak footprint = phys_footprint incl. mmap pages; memory available to the app ~3.2 GB."]
    else:
        lines += ["Run log not given (--runs); values from STATE.md:",
                  "- Trained v1, intent: ~0.42-0.55 s per check (back-to-back demo run); peak footprint ~208 MB.",
                  "- Stock Qwen3-0.6B Q8_0, intent: cold ~1.3-1.5 s (load ~0.77-1.0 s), warm ~0.45-0.5 s; peak footprint 211 MB."]
    lines += ["", "Other phone facts (STATE.md): on-device prompt parity 17 of 17 and label parity 17 of 17 vs the Mac replay of the",
              "same GGUF; demo scenarios 1-4 through the real intent pipeline 7 of 7 steps as expected; A2 gate: a real SMS from an",
              "unknown sender, phone locked, reached the intent and posted a notification (stock model, 1.40 s intent total).", "",
              "Not measured: a cold first check with the TRAINED model (same file size and architecture as the stock model, so",
              "~1.3-1.5 s is expected, unverified); real message-arrival-to-warning wall-clock time on the trained build (needs a",
              "screen recording); iPhone 13 (4 GB, A15) benchmark; Qwen3-1.7B and Q4_K_M on the phone; battery.", ""]
    return lines


def readme(F, L, meta31, meta4c, v, c):
    b, g31, g4c = F["base"], F["g31"], F["g4c"]
    sp = lambda f: of((f["spam"][0], f["spam"][3]))
    ws = lambda f: of((f["wscam"][0], f["wscam"][3]))
    out = ["## Results (counts, our own test set)", "",
           "All numbers are counts on **local_test v2**: 324 rows built before any model ran and never uploaded to any service,",
           "including **180 real normal text messages** (120 that sound like scams, 60 everyday). Full app policy: model label +",
           "deterministic safety rule (a risky link shape from an unknown sender is always loud). More tables:",
           "[ml/results/numbers-pack.md](ml/results/numbers-pack.md).", "",
           "![Real normal texts flagged and scams caught loud, base vs Hold On vs Gemini](docs/numbers-chart.png)", "",
           *table(["", "Base Qwen3-0.6B", "**Hold On (trained Qwen3-0.6B, on device)**", "Gemini 3.1 Pro (cloud)", "Gemini 4 Carbon (cloud)"], [
               ["Real normal texts flagged (any alert)", of(b["rn_fl"]), f"**{of(v['rn_fl'])}**", of(g31["rn_fl"]), of(g4c["rn_fl"])],
               ["Real normal texts, LOUD alert", of(b["rn_ld"]), f"**{of(v['rn_ld'])}**", of(g31["rn_ld"]), of(g4c["rn_ld"])],
               ["Real old UK scam texts, LOUD", sp(b), f"**{sp(v)}**", sp(g31), sp(g4c)],
               ["Written modern scams (DE + EN), LOUD", ws(b), f"**{ws(v)}**", ws(g31), ws(g4c)],
               ["Escalation threads (\"Hallo Mama\"), final message LOUD", of(b["esc"]), f"**{of(v['esc'])}**", of(g31["esc"]), of(g4c["esc"])],
               ["Time per message", f"{ms_s(L['base'])} (Mac)", "**~0.5 s on iPhone 16 Plus**", f"{ms_s(meta31['latency_ms']['median'])} median",
                f"{ms_s(meta4c['latency_ms']['median'])} median"],
               ["Bytes that leave the phone", "0", "**0**", "the whole message", "the whole message"],
           ]), "",
           f"- **Training works:** distil labs' held-out eval went from 8 of 26 (base) to 24 of 26. On real texts the untrained model "
           f"catches almost no scams ({scam_ld(b)} of 73 loud) because it answers \"normal\" to nearly everything.",
           f"- **Holds up against a big cloud model, offline:** fewer LOUD false alarms on real texts than Gemini 3.1 Pro "
           f"({v['rn_ld'][0]} vs {g31['rn_ld'][0]} of 180) and the same loud recall on real scam texts ({v['spam'][0]} of {v['spam'][3]}). "
           f"Gemini 4 Carbon has far fewer false alarms ({g4c['rn_fl'][0]} of 180 flagged) but needs {ms_s(meta4c['latency_ms']['median'])} "
           "per message and the message in the cloud.",
           f"- **Main weakness, stated honestly:** quiet \"suspicious\" notes on real texts from unknown senders "
           f"({v['unknown_fl'][0]} of {v['unknown_fl'][1]}; {v['rn_fl'][0]} of 180 real texts flagged in total, Gemini 3.1 Pro "
           f"{g31['rn_fl'][0]}). A data v2 retrain aimed at it was judged by a rule fixed in advance and rejected (more alarms on texts "
           "from contacts); v1 ships.",
           f"- **Bigger is not better here:** Qwen3-1.7B on the same data flagged {c['rn_fl'][0]} vs {v['rn_fl'][0]} real normal texts "
           f"and was {L['c17'] / L['v1']:.1f}x slower.",
           "- **Links:** on a fresh set of real phishing links collected before any link rule was written, the full chain alerts LOUD "
           "on 48 of 50 German-brand phishing links and 10 of 12 recent (2026-02) smishing links; 1 of 20 harmless controls got a "
           "loud alert (table d in the numbers pack).", "",
           "**Fidelity notes.** Real texts are verbatim English UK SMS from 2004-2012 (Mishra & Soni 2022, CC BY 4.0); the real scams",
           "among them are mostly old premium-rate prize spam. All German rows and all impersonation rows (\"Hallo Mama, neue",
           "Nummer\") are written by us to the label definitions, not real, and are likely easier for a big model. Rule-written",
           "normal messages are reported separately and never counted in the real-text false-alarm number. Gemini ran once per",
           "test-set version with the same prompt, output restricted to the 5 labels, temperature 0; its cost estimate uses an",
           f"assumed list price (~\x24{meta31['cost_usd']['per_message']:.4f} per message for 3.1 Pro). Phone time is the background",
           "check from intent start to label, from the app's run log on back-to-back checks; a cold first check takes longer",
           "(~1.3-1.5 s measured with the untrained model of the same size).", ""]
    (RES / "readme-numbers-section.md").write_text("\n".join(out) + "\n")


def chart(F):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    order = ["base", "v1", "g31", "g4c"]
    names = ["Base Qwen3-0.6B\n(untrained; says \"normal\"\nto almost everything)", "Hold On: trained\nQwen3-0.6B, on device", "Gemini 3.1 Pro\n(cloud)", "Gemini 4 Carbon\n(cloud)"]
    ink, ink2, grid, surf = "#191919", "#666666", "#e6e6e6", "#ffffff"
    loud_c, quiet_c = "#1b64be", "#84b9f3"
    plt.rcParams.update({"font.family": ["Helvetica Neue", "Helvetica", "DejaVu Sans"], "font.size": 11, "text.color": ink})
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), dpi=200, sharey=True, gridspec_kw={"wspace": 0.08})
    fig.patch.set_facecolor(surf)
    y = list(range(len(order)))[::-1]
    ax = axes[0]
    for yi, k in zip(y, order):
        loud, flagged = F[k]["rn_ld"][0], F[k]["rn_fl"][0]
        ax.barh(yi, loud, color=loud_c, height=0.56, edgecolor=surf, linewidth=1)
        ax.barh(yi, flagged - loud, left=loud, color=quiet_c, height=0.56, edgecolor=surf, linewidth=1)
        ax.text(flagged + 1.2, yi, f"{flagged} of 180  ({loud} loud)", va="center", color=ink, fontsize=10.5)
    ax.set_xlim(0, 80)
    ax.set_title("False alarms: real normal texts flagged\n(of 180, lower is better)", loc="left", fontsize=12, color=ink, pad=10)
    ax.legend(handles=[Patch(color=loud_c, label="loud alert"), Patch(color=quiet_c, label="quiet note only")],
              loc="lower right", frameon=False, fontsize=10)
    ax = axes[1]
    for yi, k in zip(y, order):
        n = scam_ld(F[k])
        ax.barh(yi, n, color=loud_c, height=0.56)
        ax.text(n + 1.2, yi, f"{n} of 73", va="center", color=ink, fontsize=10.5)
    ax.set_xlim(0, 92)
    ax.set_title("Scams caught with a loud alert\n(of 73: 32 real old UK spam + 41 written; higher is better)", loc="left",
                 fontsize=12, color=ink, pad=10)
    for ax in axes:
        ax.set_facecolor(surf)
        ax.xaxis.grid(True, color=grid, linewidth=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color(grid)
        ax.tick_params(axis="x", colors=ink2, labelsize=9)
        ax.tick_params(axis="y", length=0)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(names, color=ink, fontsize=10.5)
    axes[0].get_yticklabels()[1].set_fontweight("bold")
    fig.text(0.01, 0.015, "local_test v2, full app policy (model + safety rule), counts. Real texts: English UK SMS 2004-2012. "
             "German and impersonation rows are written, not real.", fontsize=8.5, color=ink2)
    fig.subplots_adjust(left=0.16, right=0.98, top=0.82, bottom=0.12)
    out = ROOT / "docs/numbers-chart.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, facecolor=surf)


if __name__ == "__main__":
    main()
