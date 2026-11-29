"""WS3 numbers pack for README and slides, from EXISTING result files only (no model runs, no API calls).
Reads ml/results/*.jsonl + *.meta.json + link test *.md, data/private test files (labels/kinds only), models/ file sizes and,
optionally, a phone run log (--runs <runs.jsonl>, aggregates only). Writes counts only, never message text, senders or ids:
  ml/results/numbers-pack.md, ml/results/readme-numbers-section.md, docs/numbers-chart.png (only if matplotlib imports)
SHIPPING POLICY on every column (base, v1, Gemini, 1.7B, Q4): ml/signals.level(label, signals, trusted, contact_needs_signal=True)
= safety rule + policy B + confidence gate (section 6d) + SAFE contact rule. The gate verdict per row comes from the Mac
NaturalLanguage dumps (same logic as ConfidenceGate.swift; trusted = reason != "too_short" and share >= 0.6, as ml/gate_report.py).
Usage: python -I ml/numbers_pack.py --gates <gate_local_test.jsonl> <gate_fresh_check_v3.jsonl> [--runs <runs.jsonl>]"""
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
MIN_SHARE = 0.6  # ConfidenceGate.swift / gate_report.py default


def load_gate(p):
    """id -> trusted, exactly like ml/gate_report.py (reason != too_short and share >= MIN_SHARE)."""
    return {g["id"]: (g["reason"] != "too_short" and g["share"] >= MIN_SHARE) for g in load(p)}


def ship_levels(rows, P, G):
    """Per-row level under the shipping policy. G=None: decision-time policy (B + safety rule, no gate, no contact rule)."""
    if G is None:
        return {r["id"]: signals.level(P[r["id"]], signals.extract(r["body"], r["sender"]))[0] for r in rows}
    return {r["id"]: signals.level(P[r["id"]], signals.extract(r["body"], r["sender"]), G[r["id"]], True)[0] for r in rows}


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


def full(rows, P, G):
    """Measures as (n, of) or (loud, quiet, none, of). G = gate verdicts -> shipping policy; G=None -> decision-time policy."""
    lv = ship_levels(rows, P, G)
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


# v1 phone latency for slides (STATE.md, iPhone 16 Plus, trained v1 Q8_0): COLD per check, because each notification trigger
# loads the model. Not the warm back-to-back 0.42-0.55 s.
PHONE_COLD = "1.29-1.47 s"        # intent start -> label, first check after a pause, n=5 (model load ~1.0-1.1 s)
PHONE_E2E = "1.65 s"              # scenario 2, real SMS, phone locked: intent start -> warning posted
PHONE_STOCK_COLD = "1.3-1.5 s"    # stock Qwen3-0.6B Q8_0 (same size), intent, cold
POLICY = ("Shipping policy (what the app does): safety rule (risky link shape + unknown sender -> loud) + policy B (scam label "
          "-> loud; suspicious -> quiet, loud with money/gift card from an unknown sender) + confidence gate (section 6d: not "
          "German/English or under 3 words -> the label alone never raises an alert) + SAFE contact rule (a saved contact's "
          "suspicious label needs a deterministic signal). Gate verdicts from Apple NaturalLanguage on the Mac, same logic as "
          "the app (ConfidenceGate.swift).")
NOT_RECOMPUTED = "**Not recomputed on the shipping policy**"


def main():
    a = sys.argv[1:]
    runs_path = Path(a[a.index("--runs") + 1]) if "--runs" in a else None
    if "--gates" not in a:
        sys.exit("--gates <gate_local_test.jsonl> <gate_fresh_check_v3.jsonl> is required (shipping policy needs the 6d gate)")
    GL, GF = load_gate(a[a.index("--gates") + 1]), load_gate(a[a.index("--gates") + 2])
    if not ({r["id"] for r in LT} <= set(GL) and {r["id"] for r in FC} <= set(GF)):
        raise ValueError("gate dump must cover every row")
    F = {k: full(LT, preds(f), GL) for k, (_, f) in MODELS.items()}
    D = {k: full(LT, preds(f), None) for k, (_, f) in MODELS.items()}  # decision-time policy, for the decision lines only
    LT_SI = load(ROOT / "data/private/local_test_v2_standin.jsonl")
    FC_SI = load(ROOT / "data/private/fresh_check_v3_standin.jsonl")
    V = {"lt_num": F["v1"],
         "lt_si": full(LT_SI, preds("trained-qwen3-0.6b-v1-q8_0.local_test-v2-standin.jsonl"), GL),
         "fc_num": full(FC, preds("trained-qwen3-0.6b-v1-q8_0.fresh_check_v3.jsonl"), GF),
         "fc_si": full(FC_SI, preds("trained-qwen3-0.6b-v1-q8_0.fresh_check_v3-standin.jsonl"), GF)}
    untrusted = {"lt": sum(not GL[r["id"]] for r in LT), "fc": sum(not GF[r["id"]] for r in FC),
                 "lt_scam": sum(not GL[r["id"]] for r in LT if r["label"] in SCAM)}
    meta31 = json.load(open(RES / "gemini-gemini-3.1-pro-preview.local_test-v2.meta.json"))
    meta4c = json.load(open(RES / "gemini-gemini-4-carbon.local_test-v2.meta.json"))
    L = {k: lat(f) for k, (_, f) in MODELS.items()}
    md = ["# Hold On: numbers pack (Saturday 21:00, counts only, final shipping policy)", "",
          f"Generated by {BT}ml/numbers_pack.py{BT} from existing result files; no model was run for this file. Every count is on",
          "local_test v2 (324 rows, never uploaded; 180 real normal texts: 120 from contacts, 60 from unknown senders) unless a",
          "table says otherwise. \"Flagged\" = any alert (quiet or loud); \"loud\" = time-sensitive alert.", "",
          POLICY, f"The SAME policy is applied to every column, the cloud models included. Same rules as the app ({BT}ml/signals.py{BT} = "
          f"{BT}Packages/HoldOnCore{BT}). Rows the gate marks untrusted: {untrusted['lt']} of {len(LT)} on local_test v2 "
          f"({untrusted['lt_scam']} of them scam rows), {untrusted['fc']} of {len(FC)} on fresh_check_v3. Levels are per row; the app "
          "also posts only when a sender's level rises.", "",
          "Sender form: v1 is scored with the REAL sender numbers (what the phone does now: the number comes from the notification "
          f"Title). The \"{STANDIN}\" stand-in applies only when iOS passes \"No Name\" with no number in the Title (footnote, table c1).", ""]

    # a. base vs v1 vs Gemini
    cols = ["base", "v1", "g31", "g4c"]
    md += ["## a. Base vs trained vs cloud (local_test v2, shipping policy on every column)", ""]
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
        ["Exact label, all rows (model only, no policy)"] + [of(F[c]["exact"]) for c in cols],
        ["Time per check"] + [f"{PHONE_STOCK_COLD} cold on iPhone (stock, same size)",
                              f"{PHONE_COLD} cold on iPhone 16 Plus (intent start to label); {PHONE_E2E} real SMS to warning posted (f)",
                              f"{ms_s(meta31['latency_ms']['median'])} median (p95 {ms_s(meta31['latency_ms']['p95'])}), network incl.",
                              f"{ms_s(meta4c['latency_ms']['median'])} median (p95 {ms_s(meta4c['latency_ms']['p95'])}), network incl."],
        ["Mac replay median (reference, not the phone)"] + [ms_s(L["base"]), ms_s(L["v1"]), "-", "-"],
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
           f"tokens per message, mean latency {ms_s(meta4c['latency_ms']['mean'])}, {meta4c['retries']} retries. Gemini latency "
           "includes the network round trip.", "",
           "For reference, real normals flagged / loud under the decision-time policy (policy B + safety rule only, no gate, no "
           "contact rule): " + ", ".join(f"{MODELS[c][0]} {fl_ld(D[c]['rn_fl'], D[c]['rn_ld'])}" for c in cols) + ". Loud scam counts and "
           "escalation threads are identical under both policies for these four columns (the gate turned 0 scam rows untrusted); "
           "only quiet notes on normal texts move (for v1 also harmless threads "
           f"{of(D['v1']['harm'])} -> {of(F['v1']['harm'])} and rule-written normals {of(D['v1']['wn_fl'])} -> {of(F['v1']['wn_fl'])}).", "",
           f"{FID} Unknown-sender real normals: 60 of 180 (every 3rd row, fixed seed).", ""]

    # b. challenger
    c, v = F["c17"], F["v1"]
    dc, dv = D["c17"], D["v1"]
    md += ["## b. Challenger: Qwen3-1.7B vs Qwen3-0.6B (same data v1, same config)", ""]
    md += table(["Measure (local_test v2, shipping policy)", "Qwen3-0.6B v1", "Qwen3-1.7B"], [
        ["Real normals flagged / loud", fl_ld(v["rn_fl"], v["rn_ld"]), fl_ld(c["rn_fl"], c["rn_ld"])],
        ["... contact / unknown sender flagged", f"{v['contact_fl'][0]} / {v['unknown_fl'][0]}", f"{c['contact_fl'][0]} / {c['unknown_fl'][0]}"],
        ["Loud scams (32 real old spam + 41 written)", f"{scam_ld(v)} of 73", f"{scam_ld(c)} of 73"],
        ["Escalation threads final step loud", of(v["esc"]), of(c["esc"])],
        ["Harmless threads never flagged", of(v["harm"]), of(c["harm"])],
        ["Exact label (model only)", of(v["exact"]), of(c["exact"])],
        ["Mac median per message", ms_s(L["v1"]), ms_s(L["c17"])],
        ["Q8_0 file", mb("scam-qwen3-0.6b-Q8_0.gguf"), mb("scam-qwen3-1.7b-Q8_0.gguf")],
        ["Phone latency", f"{PHONE_COLD} cold (f)", "not measured (rule already failed)"],
    ])
    md += ["", "Rule fixed in advance (CLAUDE.md section 7): replaces the main student only with >= 3 fewer real-text false alarms, "
           "<= 2 fewer loud scam alerts AND under 2 s on the phone. The decision was taken under the decision-time policy (policy B + "
           f"safety rule, {NOT_RECOMPUTED.lower().strip('*')} for the decision itself): {dc['rn_fl'][0]} vs {dv['rn_fl'][0]} real normals "
           f"flagged ({dc['rn_fl'][0] - dv['rn_fl'][0]} MORE), loud {dc['rn_ld'][0]} vs {dv['rn_ld'][0]} -> **keep Qwen3-0.6B** "
           "(ml/results/challenger-1.7b-decision.md).",
           f"On the shipping policy (table above) the flagged gap reverses: 1.7B flags {c['rn_fl'][0]} vs {v['rn_fl'][0]} "
           f"({v['rn_fl'][0] - c['rn_fl'][0]} fewer) because the SAFE contact rule removes its contact-sender quiet notes, but it still "
           f"has more LOUD false alarms ({c['rn_ld'][0]} vs {v['rn_ld'][0]}), misses an escalation thread ({of(c['esc'])} vs "
           f"{of(v['esc'])}) and is {L['c17'] / L['v1']:.1f}x slower on the Mac (phone latency never measured). Safe slide line: "
           f"\"A 3x larger model, same data and config, gave more loud false alarms ({c['rn_ld'][0]} vs {v['rn_ld'][0]} of 180), missed "
           f"a 'Hallo Mama' escalation and was {L['c17'] / L['v1']:.1f}x slower.\"", "", FID, ""]

    # c1. v1 on the shipping policy, by sender form
    vk = [("Real normals flagged", "rn_fl"), ("... contact sender flagged", "contact_fl"), ("... unknown sender flagged", "unknown_fl"),
          ("Real normals loud", "rn_ld"), ("... unknown sender loud", "unknown_ld")]
    lk = [("Real old UK spam loud", lambda f: (f["spam"][0], f["spam"][3])), ("Written scams loud", lambda f: (f["wscam"][0], f["wscam"][3])),
          ("Escalation threads final step loud", lambda f: f["esc"]), ("Harmless threads never flagged", lambda f: f["harm"]),
          ("Rule-written normals flagged", lambda f: f["wn_fl"])]
    vrows = [[n] + [of(V[s][k]) for s in ("lt_num", "lt_si", "fc_num", "fc_si")] for n, k in vk]
    vrows += [[n] + [of(g(V[s])) for s in ("lt_num", "lt_si")] + ["-", "-"] for n, g in lk]
    md += ["## c1. Shipped v1 on the shipping policy, by sender form", ""]
    md += table(["Measure", "local_test v2: real numbers (slides)", f"local_test v2: \"{STANDIN}\" stand-in (footnote)",
                 "fresh_check_v3: real numbers", "fresh_check_v3: stand-in"], vrows)
    md += ["", "Real numbers = what the phone does now (sender_source = title_number: the notification Title carries the number). "
           f"Stand-in = iOS passes \"No Name\" and no Title number; the app then gives the model \"{STANDIN}\" (v1 was trained on "
           "numbers). fresh_check_v3 = 100 unused real normals (66 contact, 34 unknown senders), built blind after the unknown-sender "
           "weakness was found, no scam rows.", ""]

    # c2. v2 decision + shipping pairing (decision-time policy)
    md += ["## c2. Data v2 decision and the shipping pairing (" + NOT_RECOMPUTED + ")", "",
           "These numbers are the decision-time policy (policy B + safety rule, NO confidence gate, NO SAFE contact rule), exactly",
           "as the rule fixed before training was applied. They are kept as the record of that decision, not as shipping numbers.", "",
           "Data v2 (+364 generated unknown-sender normals, ~70% of Messages unknown-phone senders written as \"No Name\") was",
           "judged by a rule fixed before training (ml/results/v2-decision.md): **keep v1, 12 of 16 checks pass**. Failing checks:",
           "contact-sender normals on local_test (14 -> 23, both sender forms) and, with \"No Name\" senders, total real normals",
           "flagged on both sets (local_test 32 -> 42, fresh_check_v3 27 -> 29).", ""]
    ph = preds("trained-qwen3-0.6b-v1-q8_0.local_test-v2-unknown-standin.jsonl")
    v1n = preds("trained-qwen3-0.6b-q8_0.local_test-v2.jsonl")
    nn_ids = {r["id"] for r in LT_NN if r["sender"] == "No Name"}
    if not (nn_ids <= set(ph)):
        raise ValueError("stand-in replay must cover every No Name row")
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
    md += ["Shipping pairing at decision time: each model with the sender form it would ship with when iOS passes \"No Name\"",
           f"({len(nn_ids)} of {len(LT_NN)} local_test rows in that form). v1 swaps the placeholder for \"{STANDIN}\"; v2 would have",
           "shipped with \"No Name\" in the prompt. Policy signals see an unknown sender in both.", ""]
    md += table(["Measure (decision-time policy)", "local_test v2: v1 + stand-in", "local_test v2: v2 + \"No Name\"",
                 "local_test v2: v1, original numbers (ref.)", "fresh_check_v3: v1, numbers",
                 "fresh_check_v3: v1 + \"No Name\" (ref.)", "fresh_check_v3: v2 + \"No Name\""],
                [[k] + [cell(S[s], k) for s in ("lt_v1_ship", "lt_v2_nn", "lt_v1_num", "fc_v1_num", "fc_v1_nn", "fc_v2_nn")] for k in keys])
    md += ["", "Note: the stand-in column here uses the unknown-sender-only stand-in replay (159 rows) merged with the v1 replay; "
           "table c1 uses the later full stand-in replay of every row. fresh_check_v3 = 100 unused real normals, built blind, no scam "
           "rows.", "", FID, ""]

    # d. link test
    md += ["## d. Fresh unseen-link test (178 rows, built before any link rule was written, scored once, never tuned on)", "",
           NOT_RECOMPUTED + ": scored once with the policy of that time (policy B + safety rule, no gate, no contact rule); "
           "the link set is never re-scored, by design.", ""]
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
           "NEW fresh set to score on. The rule-alone score used matcher v1 (scored once, before the A3 review); the chain uses v2.",
           "Expected effect of the gate and contact rule: none on the loud link alerts (the safety rule runs first and is never gated).", ""]

    # e. Q8 vs Q4
    q, dq = F["q4"], D["q4"]
    md += ["## e. Quantisation: Q8_0 (shipped) vs Q4_K_M, same trained v1", ""]
    md += table(["Measure (local_test v2, shipping policy)", "Q8_0", "Q4_K_M"], [
        ["File size", mb("scam-qwen3-0.6b-Q8_0.gguf"), mb("scam-qwen3-0.6b-Q4_K_M.gguf")],
        ["Real normals flagged / loud", fl_ld(v["rn_fl"], v["rn_ld"]), fl_ld(q["rn_fl"], q["rn_ld"])],
        ["... contact sender flagged / loud", fl_ld(v["contact_fl"], v["contact_ld"]), fl_ld(q["contact_fl"], q["contact_ld"])],
        ["Real old UK spam, loud / quiet / none", lqn_s(v["spam"]), lqn_s(q["spam"])],
        ["Written modern scams, loud / quiet / none", lqn_s(v["wscam"]), lqn_s(q["wscam"])],
        ["Escalation threads final step loud", of(v["esc"]), of(q["esc"])],
        ["Harmless threads never flagged", of(v["harm"]), of(q["harm"])],
        ["Exact label (model only)", of(v["exact"]), of(q["exact"])],
        ["Mac median per message", ms_s(L["v1"]), ms_s(L["q4"])],
        ["Phone latency / memory", f"{PHONE_COLD} cold (f)", "not measured"],
    ])
    md += ["", f"Decision: Q8_0 stays. Q4_K_M flags fewer real normals overall ({q['rn_fl'][0]} vs {v['rn_fl'][0]}) but raises LOUD "
           f"false alarms {v['rn_ld'][0]} -> {q['rn_ld'][0]} of 180, and loud alarms are the ones that interrupt (same direction under the "
           f"decision-time policy: {dv['rn_fl'][0]} vs {dq['rn_fl'][0]} flagged, loud {dv['rn_ld'][0]} vs {dq['rn_ld'][0]}). File sizes: "
           f"decimal MB from {BT}ls models/{BT}.", "", FID, ""]

    # f. phone
    md += ["## f. On the phone (iPhone 16 Plus, iOS 27.2, Q8_0, GPU, mmap, n_ctx 512)", ""]
    md += phone(runs_path)

    # g. distil eval
    md += ["## g. distil labs evaluation (distil_eval, 26 synthetic held-out rows, uploaded with the dataset)", "",
           *table(["Model", "Correct"], [["Base Qwen3-0.6B", "8 of 26"], ["Trained Qwen3-0.6B (v1)", "24 of 26"]]), "",
           "Model-only label accuracy from distil labs' evaluation of the training job (CLAUDE.md section 8); no app policy is",
           "involved, so nothing to recompute. Synthetic rows from the same generator as train, so this shows learning, not",
           "real-world accuracy; every real-text number above is on local_test.", ""]
    has_chart = chart(F)
    if not has_chart:
        md += ["## Chart", "", "Not regenerated: matplotlib is not installed in the evaluation venv (and is not installed for this).",
               f"{BT}docs/numbers-chart.png{BT} in the repo is from the EARLIER policy (no gate, no contact rule): do not use it.", ""]
    (RES / "numbers-pack.md").write_text("\n".join(md) + "\n")
    readme(F, L, meta31, meta4c, v, c, V, has_chart)
    print(json.dumps({"chart": has_chart, "untrusted": untrusted}))
    print(json.dumps({k: {kk: F[k][kk] for kk in ("rn_fl", "rn_ld", "contact_fl", "contact_ld", "unknown_fl", "unknown_ld", "spam",
                                                   "wscam", "esc", "harm", "wn_fl")} for k in F}))
    print(json.dumps({k: {kk: V[k][kk] for kk in ("rn_fl", "rn_ld", "contact_fl", "unknown_fl")} for k in V}))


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
    cold = lambda rs: [r for r in rs if num(r, "load_ms") >= 500]
    warm = lambda rs: [r for r in rs if num(r, "load_ms") < 500]
    groups = [("Trained v1, background intent, cold load (first check after a pause; what one incoming message costs)", cold(tr)),
              ("Trained v1, background intent, warm load (back-to-back checks within seconds)", warm(tr)),
              ("Stock Qwen3-0.6B (same size and architecture), intent, cold load", cold(st)),
              ("Stock Qwen3-0.6B, intent, warm load", warm(st))]
    rows = [[name, len(rs), f"{med(rs, 'total_ms')} ms ({rng(rs, 'total_ms')})", f"{rng(rs, 'load_ms')} ms",
             f"{rng(rs, 'prompt_ms')} ms", peak(rs)] for name, rs in groups if rs]
    lines += [f"**Slide value: {PHONE_COLD} per check, cold** (trained v1, intent start to label, first check after a pause, n=5,",
              f"model load ~1.0-1.1 s; STATE.md). **Real end-to-end: {PHONE_E2E}** from intent start to warning posted (scenario 2,",
              "real SMS from an unknown number, phone locked: pre-filter 43 ms incl. contacts 7 ms, model load 1.02 s, prompt",
              "0.28 s, classify total 1.44 s, notification +14 ms). Carrier delivery before the trigger fires is not ours (4.9-11.9 s",
              "measured, depends on the network and SMS parts). Each notification trigger loads the model, so cold is the honest",
              "number; the warm 0.42-0.55 s only applies to checks seconds apart.", ""]
    if rows:
        lines += table(["Run (app run log, intent start -> label)", "Checks", "Total, median (range)", "Model load", "Prompt eval",
                        "Peak footprint"], rows)
        lines += ["", "Every row of the phone run log copied today (aggregates only). Cold = model load >= 500 ms. Cold totals above",
                  "1.5 s are checks with conversation history in the prompt (longer prompt eval). Peak footprint = phys_footprint",
                  "incl. mmap pages; memory available to the app ~3.2 GB."]
    lines += ["", "Other phone facts (STATE.md): on-device prompt parity 17 of 17 and label parity 17 of 17 vs the Mac replay of the",
              "same GGUF; contacts readable in the locked background intent (contacts probe passed).", "",
              "Not measured: iPhone 13 (4 GB, A15) benchmark; Qwen3-1.7B and Q4_K_M on the phone; battery.", ""]
    return lines


def readme(F, L, meta31, meta4c, v, c, V, has_chart):
    b, g31, g4c = F["base"], F["g31"], F["g4c"]
    sp = lambda f: of((f["spam"][0], f["spam"][3]))
    ws = lambda f: of((f["wscam"][0], f["wscam"][3]))
    fcv, si = V["fc_num"], V["lt_si"]
    fewer_loud = "fewer" if v["rn_ld"][0] < g31["rn_ld"][0] else ("as many" if v["rn_ld"][0] == g31["rn_ld"][0] else "more")
    out = ["## Results (counts, our own test set)", "",
           "All numbers are counts on **local_test v2**: 324 rows built before any model ran and never uploaded to any service,",
           "including **180 real normal text messages** (120 that sound like scams, 60 everyday; 120 from saved contacts, 60 from",
           "unknown senders). Every column goes through **the exact policy the app ships**: model label + deterministic safety rule",
           "(a risky link shape from an unknown sender is always loud) + confidence gate (a label on text that is not German or",
           "English, or under 3 words, never raises an alert alone) + contact rule (a saved contact's \"suspicious\" label needs a",
           "deterministic signal such as money, a code request or a risky link). Hold On is scored with real sender numbers, as the",
           "phone sees them. More tables: [ml/results/numbers-pack.md](ml/results/numbers-pack.md).", ""]
    if has_chart:
        out += ["![Real normal texts flagged and scams caught loud, base vs Hold On vs Gemini](docs/numbers-chart.png)", ""]
    out += [*table(["", "Base Qwen3-0.6B", "**Hold On (trained Qwen3-0.6B, on device)**", "Gemini 3.1 Pro (cloud)", "Gemini 4 Carbon (cloud)"], [
               ["Real normal texts flagged (any alert)", of(b["rn_fl"]), f"**{of(v['rn_fl'])}**", of(g31["rn_fl"]), of(g4c["rn_fl"])],
               ["... from saved contacts", of(b["contact_fl"]), f"**{of(v['contact_fl'])}**", of(g31["contact_fl"]), of(g4c["contact_fl"])],
               ["... from unknown senders", of(b["unknown_fl"]), f"**{of(v['unknown_fl'])}**", of(g31["unknown_fl"]), of(g4c["unknown_fl"])],
               ["Real normal texts, LOUD alert", of(b["rn_ld"]), f"**{of(v['rn_ld'])}**", of(g31["rn_ld"]), of(g4c["rn_ld"])],
               ["Real old UK scam texts, LOUD", sp(b), f"**{sp(v)}**", sp(g31), sp(g4c)],
               ["Written modern scams (DE + EN), LOUD", ws(b), f"**{ws(v)}**", ws(g31), ws(g4c)],
               ["Escalation threads (\"Hallo Mama\"), money step LOUD", of(b["esc"]), f"**{of(v['esc'])}**", of(g31["esc"]), of(g4c["esc"])],
               ["Harmless threads, never flagged", of(b["harm"]), f"**{of(v['harm'])}**", of(g31["harm"]), of(g4c["harm"])],
               ["Time per check", f"{PHONE_STOCK_COLD} on iPhone", f"**{PHONE_COLD} on iPhone 16 Plus (cold)**",
                f"{ms_s(meta31['latency_ms']['median'])} median", f"{ms_s(meta4c['latency_ms']['median'])} median"],
               ["Message data that leaves the phone", "0 bytes", "**0 bytes**", "every message", "every message"],
           ]), "",
           f"- **Training works:** distil labs' held-out eval went from 8 of 26 (base) to 24 of 26. On real texts the untrained model "
           f"catches almost no scams ({scam_ld(b)} of 73 loud) because it answers \"normal\" to nearly everything (hence 0 false alarms).",
           f"- **Holds up against a big cloud model, offline:** {fewer_loud} LOUD false alarms on real texts than Gemini 3.1 Pro "
           f"({v['rn_ld'][0]} vs {g31['rn_ld'][0]} of 180), the same loud recall on real scam texts ({v['spam'][0]} of {v['spam'][3]}) "
           f"and on escalation threads ({v['esc'][0]} of {v['esc'][1]}). Gemini 4 Carbon has far fewer false alarms ({g4c['rn_fl'][0]} "
           f"of 180 flagged) but needs {ms_s(meta4c['latency_ms']['median'])} per message and the message in the cloud.",
           f"- **Main weakness, stated honestly:** quiet \"suspicious\" notes on real texts from unknown senders "
           f"({v['unknown_fl'][0]} of {v['unknown_fl'][1]}, of which {v['unknown_ld'][0]} loud; saved contacts: {v['contact_fl'][0]} of "
           f"{v['contact_fl'][1]}). On a second, blind set of 100 unused real texts (fresh_check_v3) Hold On flags {of(fcv['rn_fl'])} "
           f"({fcv['rn_ld'][0]} loud; contacts {of(fcv['contact_fl'])}, unknown {of(fcv['unknown_fl'])}). A data v2 retrain aimed at the "
           "weakness was judged by a rule fixed in advance and rejected (more alarms on texts from contacts); v1 ships.",
           f"- **Bigger is not better here:** Qwen3-1.7B on the same data gave more loud false alarms ({c['rn_ld'][0]} vs {v['rn_ld'][0]} "
           f"of 180), missed one escalation thread ({of(c['esc'])}) and was {L['c17'] / L['v1']:.1f}x slower on the Mac.",
           "- **Links:** on a fresh set of real phishing links collected before any link rule was written, the full chain alerts LOUD "
           "on 48 of 50 German-brand phishing links and 10 of 12 recent (2026-02) smishing links; 1 of 20 harmless controls got a "
           "loud alert (table d in the numbers pack; scored once with the earlier policy, never re-scored).", "",
           f"**Footnote: when iOS hides the number.** If the notification passes \"No Name\" and no number, the app gives the model the "
           f"fictional stand-in \"{STANDIN}\" (v1 was trained on numbers). Scored that way: {of(si['rn_fl'])} real normal texts flagged "
           f"({si['rn_ld'][0]} loud; unknown senders {of(si['unknown_fl'])}), real scams loud {sp(si)}, written scams loud {ws(si)}, "
           f"escalation threads {of(si['esc'])}, harmless threads {of(si['harm'])}.", "",
           f"**Time.** Each incoming message wakes the app and loads the model: {PHONE_COLD} from the trigger to the label on an iPhone "
           f"16 Plus (model load ~1.0-1.1 s), {PHONE_E2E} to the warning on the lock screen in a real SMS test. Carrier delivery before "
           "the trigger is not included. Gemini times include the network round trip.", "",
           "**Fidelity notes.** Real texts are verbatim English UK SMS from 2004-2012 (Mishra & Soni 2022, CC BY 4.0); the real scams",
           "among them are mostly old premium-rate prize spam. All German rows and all impersonation rows (\"Hallo Mama, neue",
           "Nummer\") are written by us to the label definitions, not real, and are likely easier for a big model. Rule-written",
           f"normal messages are reported separately ({of(v['wn_fl'])} flagged for Hold On) and never counted in the real-text",
           "false-alarm number. Gemini ran once per test-set version with the same prompt, output restricted to the 5 labels,",
           f"temperature 0; its cost estimate uses an assumed list price (~\x24{meta31['cost_usd']['per_message']:.4f} per message for",
           "3.1 Pro). Gate verdicts come from Apple's NaturalLanguage framework run on the Mac with the app's thresholds.", ""]
    (RES / "readme-numbers-section.md").write_text("\n".join(out) + "\n")


def chart(F):
    """Returns True when the chart was written; False when matplotlib is missing (it is not installed on purpose)."""
    try:
        import matplotlib
    except ImportError:
        print("chart skipped: matplotlib not installed (docs/numbers-chart.png NOT regenerated)", file=sys.stderr)
        return False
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
    fig.text(0.01, 0.015, "local_test v2, shipping policy (model + safety rule + 6d gate + contact rule), counts. Real texts: English UK SMS 2004-2012. "
             "German and impersonation rows are written, not real.", fontsize=8.5, color=ink2)
    fig.subplots_adjust(left=0.16, right=0.98, top=0.82, bottom=0.12)
    out = ROOT / "docs/numbers-chart.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, facecolor=surf)
    return True


if __name__ == "__main__":
    main()
