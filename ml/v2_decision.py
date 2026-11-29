"""Model promotion rule (Quân's rule, fixed in advance; first used for data v2 vs v1). A candidate replaces the base model only if,
on BOTH sender forms (original numbers and the "No Name" variants): (1) real normals flagged on local_test v2 AND fresh_check_v3
lower than base by >= 3; on local_test v2: (2) loud scams (real old spam + written scams) not lower than base by more than 1;
(3) escalation threads final step loud 9/9; (4) rule-written normals flagged at most base + 1; (5) harmless threads never flagged
>= base; on local_test v2 AND fresh_check_v3: (6) real normals from CONTACT senders flagged at most base + 2 (training dropped
everyday contact chats 301 -> 150; a better total does not excuse more alarms on friends and family); and, deployed policy only,
on local_test v2: (7) real scam rows labelled "suspicious" flagged (quiet or loud) >= base, so a candidate cannot win by
dropping the quiet warnings on suspicious real scams (Aikido).

POLICY. Default = the DEPLOYED app policy: ml/signals.level(label, signals, trusted, contact_needs_signal=True) = safety rule +
policy B + confidence gate (CLAUDE.md section 6d) + SAFE contact rule, exactly as ml/numbers_pack.py ship_levels. The per-row gate
verdict comes from the Mac NaturalLanguage dumps (trusted = reason != "too_short" and share >= 0.6, as ConfidenceGate.swift and
ml/gate_report.py). The gate looks at text only, so the "No Name" variants (same ids, same bodies) reuse their set's dump. Missing
gate data or a dump that does not cover every row is an error (fail closed), never a silent fallback.
--decision-time reproduces the archived Saturday decision (policy B + safety rule only, checks 1-6) byte for byte; it is an
archive replay and can never promote a model.

Reusable: compare(base_preds, cand_preds) -> {"measures", "checks", "verdict", "policy"} for any new model.
Output: counts only, to stdout or --out PATH. Never overwrites the archived ml/results/v2-decision.md.
Usage: python -I ml/v2_decision.py [--decision-time] [--gates LT.jsonl FC.jsonl] [--cand LT LT_NN FC FC_NN] [--out PATH]
       python -I ml/v2_decision.py --selftest"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import signals  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "ml/results"
ARCHIVE = RES / "v2-decision.md"  # the pre-registered Saturday decision; never rewritten by this script
SCAM = {"impersonation", "phishing", "money_bait"}
MIN_SHARE = 0.6  # ConfidenceGate.swift / gate_report.py / numbers_pack.py default
DEPLOYED, DECISION_TIME = "deployed", "decision-time"
GATES = {"local_test v2": ROOT / "data/private/size-sweep/gate_local_test.jsonl",
         "fresh_check_v3": ROOT / "data/private/size-sweep/gate_fresh_check_v3.jsonl"}
TESTS = {("local_test v2", "numbers"): "data/private/local_test.jsonl",
         ("local_test v2", "No Name"): "data/private/local_test_v2_nn.jsonl",
         ("fresh_check_v3", "numbers"): "data/private/fresh_check_v3.jsonl",
         ("fresh_check_v3", "No Name"): "data/private/fresh_check_v3_nn.jsonl"}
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


def load_gate(p):
    """id -> trusted, exactly like ml/gate_report.py and ml/numbers_pack.py (reason != too_short and share >= MIN_SHARE)."""
    return {g["id"]: (g["reason"] != "too_short" and g["share"] >= MIN_SHARE) for g in load(p)}


def levels(rows, P, G=None):
    """Per-row alert level. G = {id: trusted} -> deployed policy (gate + SAFE contact rule); G=None -> decision-time policy."""
    if G is None:
        return {r["id"]: signals.level(P[r["id"]], signals.extract(r["body"], r["sender"]))[0] for r in rows}
    return {r["id"]: signals.level(P[r["id"]], signals.extract(r["body"], r["sender"]), G[r["id"]], True)[0] for r in rows}


def measures(rows, P, G=None):
    """Counts as (n, of). G=None keeps the decision-time policy (ml/numbers_pack.py archive tables call it that way)."""
    lv = levels(rows, P, G)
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
    real_susp = [r for r in rows if r["source"] == "mishra_soni_2022" and r["kind"].startswith("real_scam") and r["label"] == "suspicious"]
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
    if G is not None and real_susp:  # deployed-policy reports only; the archived decision-time table stays byte-identical
        m["real suspicious scams flagged"] = (fl(real_susp), len(real_susp))
    m["exact label"] = (sum(P[r["id"]] == r["label"] for r in rows), len(rows))
    return m


def _preds(v):
    """A prediction set: {id: label} as is, or a results file name / path ({"id", "pred"} jsonl)."""
    if isinstance(v, dict):
        return v
    p = Path(v)
    return {x["id"]: x["pred"] for x in load(p if p.is_absolute() else RES / p)}


def selftest():
    """Policy parity guard: signals.level under the deployed arguments must give the app's section 6d answers. compare() runs
    this first and refuses to judge if it fails (a promotion is never decided on a policy that drifted from the app)."""
    lv = lambda label, body, sender, trusted: signals.level(label, signals.extract(body, sender), trusted, True)[0]
    cases = [  # (label, body, sender, trusted) -> level; trusted=False = gate verdict for short / unsupported-language text
        (("phishing", "ok", "No Name", False), "quiet"),              # unknown sender, too short: a guessed scam label is capped
        (("impersonation", "Mi h via", "+44 7700 900000", False), "quiet"),  # unknown sender, unsupported language: capped
        (("normal", "Mi h via", "No Name", False), "none"),
        (("phishing", "Mi h via", "Mama", False), "none"),             # contact + untrusted + no deterministic signal: no alert
        (("suspicious", "hast du kurz Zeit heute Abend", "Mama", True), "none"),  # SAFE contact rule: suspicious needs a signal
        (("phishing", "hast du kurz Zeit heute Abend", "Mama", True), "loud"),    # trusted contact scam label stays loud
        (("suspicious", "hi is this Sarah?", "+1 555", True), "quiet"),
        (("suspicious", "buy 4 Apple gift cards", "+1 555", True), "loud"),
        (("normal", "dhl.de-x.top/a", "No Name", False), "loud"),      # safety rule is never gated
    ]
    bad = [(i, want, lv(*c)) for i, (c, want) in enumerate(cases) if lv(*c) != want]
    if bad:
        raise AssertionError(f"deployed policy drifted from section 6d expectations (case, want, got): {bad}")
    return len(cases)


def compare(base_preds, cand_preds, gates=None, policy=DEPLOYED, tests=None):
    """Judge a candidate against the base under the promotion rule.
    base_preds / cand_preds: {(set, form): {id: label} or results file name}, one entry per key of TESTS (or of tests).
    gates: {set: {id: trusted}}; default = the gate dumps in GATES. Missing or partial gate data raises (fail closed).
    policy: DEPLOYED (default, can promote) or DECISION_TIME (archive replay of the Saturday rule, never promotes)."""
    if policy not in (DEPLOYED, DECISION_TIME):
        raise ValueError(policy)
    tests = tests or TESTS
    deployed = policy == DEPLOYED
    if deployed:
        selftest()
        gates = gates if gates is not None else {s: load_gate(p) for s, p in GATES.items()}  # FileNotFoundError = fail closed
    M = {}
    for key, test in tests.items():
        rows = load(ROOT / test)
        ids = {r["id"] for r in rows}
        p1, p2 = _preds(base_preds[key]), _preds(cand_preds[key])
        if not (set(p1) == set(p2) == ids):
            raise ValueError(f"predictions must cover exactly the rows of {key}")
        G = None
        if deployed:
            G = gates.get(key[0])
            if G is None or not ids <= set(G):
                raise ValueError(f"gate verdicts must cover every row of {key} (fail closed)")
        M[key] = (measures(rows, p1, G), measures(rows, p2, G))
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
        if deployed:
            k = "real suspicious scams flagged"
            if k not in a:
                raise ValueError("local_test v2 has no real suspicious scam rows: check (7) cannot run (fail closed)")
            checks.append((form, "(7) local_test v2: real suspicious scams flagged (quiet or loud), v2 >= v1", a[k][0], b[k][0], b[k][0] >= a[k][0]))
    passed = all(c[4] for c in checks)
    return {"measures": M, "checks": checks, "policy": policy, "passed": passed, "verdict": passed and deployed}


def report(res, base_name="v1", cand_name="v2"):
    M, checks, deployed = res["measures"], res["checks"], res["policy"] == DEPLOYED
    pol = ("deployed app policy: safety rule + policy B + section 6d confidence gate + SAFE contact rule" if deployed
           else "full app policy")
    title = (f"# Promotion decision: {cand_name} vs {base_name} (Q8_0, {pol})" if deployed or (base_name, cand_name) != ("v1", "v2")
             else f"# Data v2 decision: trained Qwen3-0.6B v2 vs v1 (Q8_0, {pol})")
    out = [title, "",
           "Counts only, no message text. Sets: local_test v2 (324 rows, never uploaded) and the blind fresh_check_v3 (100 unused real",
           "normals, built before any model saw it). Each set in two sender forms: the original fictional numbers, and \"No Name\" (every",
           "Messages row from an unknown phone number gets the literal sender \"No Name\", which the iOS 27 trigger passes; ids unchanged).", ""]
    if deployed:
        out += ["Gate verdicts per row from the Mac NaturalLanguage dumps (trusted = not too short and German/English share >= 0.6);",
                "the \"No Name\" variants reuse their set's verdicts (the gate reads the text only). Columns below: v1 = base, v2 = candidate.", ""]
    keys = list(M[("local_test v2", "numbers")][0])
    hdr = [f"{st} / {form}" for (st, form) in M]
    out += ["| Measure | " + " | ".join(f"{h}: v1 | v2" for h in hdr) + " |", "|---|" + "---|---|" * len(M)]
    for k in keys:
        cells = []
        for key in M:
            a, b = M[key]
            cells += [f"{a[k][0]} of {a[k][1]}" if k in a else "-", f"{b[k][0]} of {b[k][1]}" if k in b else "-"]
        out.append(f"| {k} | " + " | ".join(cells) + " |")
    out += ["", "## Rule (fixed in advance) and checks", "",
            "v2 replaces v1 only if every check passes on BOTH sender forms; otherwise v1 stays.", "",
            "| Form | Check | v1 | v2 | Pass |", "|---|---|---|---|---|"]
    out += [f"| {f} | {c} | {x} | {y} | {'PASS' if ok else 'FAIL'} |" for f, c, x, y, ok in checks]
    n = f"({sum(c[4] for c in checks)} of {len(checks)} checks pass)."
    if deployed:
        out += ["", f"**Verdict: {f'{cand_name} replaces {base_name}' if res['verdict'] else f'keep {base_name}'}** {n}"]
    else:
        out += ["", f"**Verdict: {'v2 replaces v1' if res['passed'] else 'keep v1'}** {n}"]
        if (base_name, cand_name) != ("v1", "v2"):
            out += ["", "Decision-time archive replay: cannot promote a model; rerun without --decision-time."]
    return "\n".join(out) + "\n"


def main(a):
    if "--selftest" in a:
        print(f"v2_decision selftest: {selftest()} policy cases OK")
        return
    policy = DECISION_TIME if "--decision-time" in a else DEPLOYED
    gates = None
    if "--gates" in a:
        i = a.index("--gates")
        gates = {"local_test v2": load_gate(a[i + 1]), "fresh_check_v3": load_gate(a[i + 2])}
    base = {k: v[1] for k, v in SETS.items()}
    cand = {k: v[2] for k, v in SETS.items()}
    names = ("v1", "v2")
    if "--cand" in a:
        i = a.index("--cand")
        cand = dict(zip(SETS, a[i + 1:i + 5]))
        if len(cand) != len(SETS):
            sys.exit("--cand needs 4 result files: local_test, local_test No Name, fresh_check_v3, fresh_check_v3 No Name")
        names = ("v1", "candidate")
    text = report(compare(base, cand, gates, policy), *names)
    if "--out" in a:
        out = Path(a[a.index("--out") + 1]).resolve()
        if out == ARCHIVE.resolve():
            sys.exit(f"refusing to overwrite the archived decision {ARCHIVE.relative_to(ROOT)}; pick another --out")
        out.write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main(sys.argv[1:])
