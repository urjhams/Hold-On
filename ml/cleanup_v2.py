"""Data v2 step d: cleanup of the unknown-sender normal generation (KA§5 via ml/cleanup.py logic), merge with the relabelled
v1 cleaned set, rebalance, write data/private/cleaned-2/ (only the 4 dataset files) and private sidecars in data/private/cleaned-2-meta/.

Usage: python -I ml/cleanup_v2.py [--run data/private/gen-normal-unknown-1 | --run none]
Deterministic (seed 20261128). Counts only on stdout, no message text."""
import argparse, json, random, re, shutil, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from prompt import LABELS, one_line, user_turn, history_lines  # noqa: E402
from smoke_gate import repair, parse, grams  # noqa: E402
from normal_class import normal_class  # noqa: E402
from cleanup import (PrefixIndex, SenderShuffler, language, dedup_text, has_link, repair_ok, SHORT, SHORT_MAX,  # noqa: E402
                     phone_kind, render_phone, PHONE_RE, ROLE_W, BARE_ROLES, INITIAL, DESC_STEM, BRAND_RE, KNOWN_NAMES)
import signals  # noqa: E402
from sender_forms import eligible, NO_NAME  # noqa: E402

SEED = 20261128
ROOT = Path(__file__).resolve().parent.parent
PRIV = ROOT / "data/private"
TARGET = dict(impersonation=0.20, phishing=0.20, money_bait=0.13, suspicious=0.15, normal=0.32)
NORMAL_MAX = 0.38      # Quân's changed rule: the normal share may rise to at most 38% to keep every hard negative + the new rows
EVERYDAY_MIN = 150     # never fewer v1 everyday normals than this
NN_SHARE = 0.70        # share of Messages unknown-phone train rows whose sender becomes "No Name"
U = lambda r: next(m["content"] for m in r["messages"] if m["role"] == "user")
SYS = lambda r: next((m["content"] for m in r["messages"] if m["role"] == "system"), None)
A = lambda r: r["messages"][-1]["content"]
digits = lambda s: re.sub(r"\D", "", s)


def text_of(p):
    return " ".join(p["history"] + [p["body"]])


def canonical(p):
    """(sender, history, body) exactly as user_turn() writes them (whitespace collapsed, control tokens stripped, history
    capped). Every deterministic check runs on this form, so a tab or odd Unicode space cannot hide a phrase (Aikido)."""
    c = parse(user_turn(p["app"], p["sender"], p["history"], p["body"]))
    if c is None:
        raise RuntimeError("canonical user turn does not parse")
    return c["sender"], c["history"], c["body"]


def bad_signals(p):
    """Deterministic signals that keep a generated row out of the normal class (same set as the drop rules)."""
    s = [signals.extract(t, p["sender"]) for t in p["history"] + [p["body"]]]
    for key, why in (("risky_link", "risky_link"), ("money", "money_or_gift_card_signal"),
                     ("gift_card", "money_or_gift_card_signal"), ("code_request", "code_request_signal")):
        if any(x[key] for x in s):
            return why
    return None


def name_tokens(sender):
    """Person-name tokens of a sender ("~Anna Weber (neu)" -> ["Anna", "Weber"]): no role words, initials, brands, descriptors."""
    core = re.sub(r"<([^<>]+)>", r"\1", re.sub(r"\s*\(.*\)\s*$", "", sender.strip().lstrip("~").strip()))
    out = []
    for t in re.split(r"[\s_\-]+", core):
        b = re.sub(r"('s|[?!.,:;]+)$", "", t)
        if (len(b) >= 2 and b[:1].isupper() and b.lower() not in ROLE_W and b.lower() not in BARE_ROLES
                and not INITIAL.fullmatch(b) and not DESC_STEM.search(b) and not BRAND_RE.search(b) and b not in out):
            out.append(b)
    return out


def name_forms(tok):
    """Spellings of a name token looked for in the text: as written, ALL CAPS, and lower case for curated first/last names."""
    forms = {tok, tok.upper()}
    if tok.lower() in KNOWN_NAMES:
        forms.add(tok.lower())
    return forms


def name_re(form):
    return re.compile(r"(?<!\w)" + re.escape(form) + r"(?!\w)")


def rename_in_text(old_sender, new_sender, history, body):
    """Replace the old sender's person-name tokens inside the conversation with the new sender's (Aikido: a shuffled name
    must not survive in the uploaded text). Returns (history, body, replacements)."""
    o, n = name_tokens(old_sender), name_tokens(new_sender)
    common = set(o) & set(n)                       # unchanged tokens ("Maybe:" prefix etc.) are not identities
    o, n = [t for t in o if t not in common], [t for t in n if t not in common]
    if not o or not n:
        return history, body, 0
    pairs = list(zip(o, n)) if len(o) == len(n) else [(o[0], n[0])] + [(t, n[-1]) for t in o[1:]]
    count = 0

    def sub(text):
        nonlocal count
        for ot, nt in pairs:
            for form in name_forms(ot):
                rep = nt.upper() if form == ot.upper() and form != ot else nt.lower() if form == ot.lower() and form != ot else nt
                text, k = name_re(form).subn(lambda _m, r=rep: r, text)
                count += k
        return text
    return [sub(h) for h in history], sub(body), count


def stale_names(p):
    """True when a person-name token of the pre-shuffle sender is still in the conversation text."""
    if p["sender"] == p["old_sender"] or p["sender_kind_shuffle"].startswith(("phone", "email")):
        return False
    keep = set(name_tokens(p["sender"]))
    text = text_of(p)
    return any(name_re(f).search(text) for t in name_tokens(p["old_sender"]) if t not in keep for f in name_forms(t))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(PRIV / "gen-normal-unknown-1"))
    ap.add_argument("--v1", default=str(PRIV / "v2-work/cleaned-1-relabelled.jsonl"))
    ap.add_argument("--v1-meta", default=str(PRIV / "cleaned-1/cleaned_meta.jsonl"))
    ap.add_argument("--out", default=str(PRIV / "cleaned-2"))
    ap.add_argument("--meta-out", default=str(PRIV / "cleaned-2-meta"))
    args = ap.parse_args()
    rep = {}
    rng = random.Random(SEED)

    seed_rows = [json.loads(l) for l in open(ROOT / "ml/job/train.jsonl")]
    seeds = {U(r) for r in seed_rows}
    sysprompt = json.load(open(ROOT / "ml/job/job_description.json"))["task_description"]
    lt = [json.loads(l) for l in open(PRIV / "local_test.jsonl")]
    fc = [json.loads(l) for l in open(PRIV / "fresh_check_v3.jsonl")]
    ev_rows = [json.loads(l) for l in open(PRIV / "cleaned-1/test.jsonl")]
    ev = [parse(U(r)) for r in ev_rows]

    # v1 cleaned set (relabelled copy), seeds first in the file
    v1_rows = [json.loads(l) for l in open(args.v1)]
    v1_meta = [json.loads(l) for l in open(args.v1_meta)]
    if not ([U(r) for r in v1_rows[:len(seed_rows)]] == [U(r) for r in seed_rows]):
        raise ValueError("v1 file must start with the seeds")
    v1 = []
    for k, (r, m) in enumerate(zip(v1_rows[len(seed_rows):], v1_meta)):
        p = parse(U(r))
        if p is None:
            raise ValueError("unparseable v1 row")
        p.update(label=A(r), lang=m["lang"], src="v1", order=k)
        v1.append(p)
    if not (len(v1) == len(v1_meta)):
        raise ValueError("v1 rows and v1 meta differ in length")

    # 1-3. generated rows: repair, drops
    # --run none: no generated rows (generation not run), v1 relabelled + "No Name" shuffle + rebalance only
    gen_rows = [] if args.run == "none" else [json.loads(l) for l in open(Path(args.run) / "train.jsonl")]
    gen = [r for r in gen_rows if U(r) not in seeds]
    rep["rows_in"] = {"total": len(gen_rows), "seed_rows": len(gen_rows) - len(gen), "generated": len(gen)}
    drops, kept, repaired, bad_repair = Counter(), [], 0, 0
    for r in gen:
        u, a = U(r), A(r).strip()
        if SYS(r) != sysprompt:
            drops["different_system_prompt"] += 1; continue
        ru = repair(u)
        if ru != u:
            repaired += 1; bad_repair += not repair_ok(u, ru)
        p = parse(ru)
        if p is None:
            drops["does_not_parse"] += 1; continue
        if a not in LABELS:
            drops["answer_not_a_label"] += 1; continue
        p["sender"], p["history"], p["body"] = canonical(p)   # checks below see exactly the text that will be written
        if not p["body"]:
            drops["empty_new_message"] += 1; continue
        p["lang"] = language(p)
        if p["lang"] == "other":
            drops["out_of_scope_language"] += 1; continue
        if a != "normal":
            drops[f"label_{a}"] += 1; continue
        kind = signals.sender_kind(p["sender"])
        if kind != "unknown":
            drops[f"sender_{kind}"] += 1; continue
        why = bad_signals(p)
        if why:
            drops[why] += 1; continue
        p.update(label="normal", src="gen-normal-unknown", order=10 ** 6 + len(kept))
        kept.append(p)
    rep.update(repaired=repaired, repairs_touching_other_lines=bad_repair, dropped=dict(drops), valid_after_drop=len(kept),
               lang_after_drop=dict(Counter(p["lang"] for p in kept)))

    # 4. near-dup removal: within new rows, and vs local_test, fresh_check_v3, distil_eval, seeds, every v1 cleaned row
    gs = lambda xs: [grams(text_of(x)) for x in xs]
    refs = {"local_test": gs(lt), "fresh_check_v3": gs(fc), "distil_eval": gs(ev), "seeds": gs(parse(u) for u in seeds), "v1_cleaned": gs(v1)}
    G = gs(kept)
    order = Counter(g for s in G + [s for v in refs.values() for s in v] for g in s)
    idx = {}
    for k, v in refs.items():
        idx[k] = PrefixIndex(order)
        for s in v:
            idx[k].add(s)
    I_gen = PrefixIndex(order)
    removed, new, short_count = Counter(), [], Counter()
    for p, s in zip(kept, G):
        hit = next((k for k in refs if idx[k].match(s) is not None), None)
        if hit:
            removed[f"vs_{hit}"] += 1; continue
        t = one_line(dedup_text(p)).lower()
        if len(t) <= SHORT:
            short_count[t] += 1
            if short_count[t] > SHORT_MAX:
                removed["within_new_short_over_3"] += 1; continue
        else:
            if I_gen.match(s) is not None:
                removed["within_new"] += 1; continue
            I_gen.add(s)
        new.append(p)
    rep.update(near_dups_removed=dict(removed), new_after_dedup=len(new))

    # 5. sender shuffle of the new rows into reserved fictional ranges, unique, not used anywhere else
    reserved = ({parse(u)["sender"] for u in seeds} | {x["sender"] for x in ev} | {x["sender"] for x in lt} | {x["sender"] for x in fc}
                | {p["sender"] for p in v1} | {p["sender"] for p in new})
    res_digits = {digits(s) for s in reserved if len(digits(s)) >= 7}
    sh = SenderShuffler(rng, reserved)
    smap, kinds, renamed, quarantined, kept_new = [], Counter(), Counter(), Counter(), []
    for p in new:
        old = p["sender"]
        for _ in range(200):
            nv, kind, pe = sh.shuffle(old, p["lang"])
            if kind.startswith("phone_") and (nv == old or kind in ("phone_shortcode", "phone_other_cc", "phone_other_nat")):
                # outside our reserved ranges: map to a fictional mobile of the row's language
                k2 = "de_mobile" if p["lang"] == "de" else "uk_mobile"
                nv = sh._unique(lambda: render_phone(k2, "spaced", "intl", rng)); kind = f"phone_{k2}_from_other"; pe = True
            if not (kind.startswith("phone_") and digits(nv) in res_digits):
                break
        res_digits.add(digits(nv)) if kind.startswith("phone_") else None
        kinds[kind] += 1
        p["old_sender"], p["sender_kind_shuffle"] = old, kind
        if nv != old:
            p["sender"] = nv
            if pe:
                p["history"] = [h.replace(old, nv) for h in p["history"]]
                p["body"] = p["body"].replace(old, nv)
            else:   # person / role name: the old name tokens inside the conversation follow the sender
                h2, b2, k = rename_in_text(old, nv, p["history"], p["body"])
                if k:
                    renamed["rows"] += 1; renamed["tokens"] += k
                    p["history"], p["body"] = history_lines(h2), one_line(b2)
        if not (signals.sender_kind(p["sender"]) == "unknown"):
            raise RuntimeError(kind)
        if stale_names(p):          # an old identity token survived the rename: quarantine, never upload
            quarantined["old_name_still_in_text"] += 1; continue
        if bad_signals(p):          # the rename / phone swap must not create a signal in a normal row
            quarantined["signal_after_shuffle"] += 1; continue
        smap.append((kind, old, p["sender"]))
        kept_new.append(p)
    new = kept_new
    all_other = reserved - {p["old_sender"] for p in new}
    new_vals = [p["sender"] for p in new]
    rep["sender_shuffle"] = {"kinds": dict(kinds), "new_values_unique": len(new_vals) == len(set(new_vals)),
                             "new_values_used_elsewhere": len(set(new_vals) & all_other),
                             "kept_unchanged": sum(p["sender"] == p["old_sender"] for p in new),
                             "names_renamed_in_text": dict(renamed), "quarantined": dict(quarantined)}

    # 6. merge + rebalance (Quân's changed rule): non-normal labels at their v1 shares relative to each other; every v1 hard
    # negative kept; all new unknown-sender normals; v1 normals dropped ONLY from the everyday class to reach 32% normal; if that
    # leaves < 150 everyday rows, the normal share rises up to 38%; if still short, the new rows are capped.
    by = {l: [p for p in v1 if p["label"] == l] for l in LABELS}
    for l in LABELS:
        random.Random(SEED).shuffle(by[l])
    by["phishing"].sort(key=lambda p: p["order"] not in RELABELLED)   # the 4 relabelled rows always kept (stable sort)
    for p in by["normal"]:
        p["ncls"], p["nwhy"] = normal_class(p["sender"], p["history"], p["body"])
    hard = [p for p in by["normal"] if p["ncls"] == "hard_negative"]
    every = [p for p in by["normal"] if p["ncls"] == "everyday"]
    NN_T = 1 - TARGET["normal"]
    K = sum(len(by[l]) for l in LABELS if l != "normal")
    while any(round(K * TARGET[l] / NN_T) > len(by[l]) for l in LABELS if l != "normal"):
        K -= 1
    want = {l: round(K * TARGET[l] / NN_T) for l in LABELS if l != "normal"}
    nn = sum(want.values())
    budget32 = round(nn * TARGET["normal"] / NN_T)
    budget38 = int(nn * NORMAL_MAX / (1 - NORMAL_MAX))
    n_new = len(new)
    if budget32 - len(hard) - n_new >= EVERYDAY_MIN:
        n_norm, mode = budget32, "32%"
        n_every = min(len(every), n_norm - len(hard) - n_new)
        n_norm = len(hard) + n_new + n_every
    elif len(hard) + n_new + EVERYDAY_MIN <= budget38:
        n_every, mode = EVERYDAY_MIN, "raised share (<= 38%)"
        n_norm = len(hard) + n_new + n_every
    else:
        n_every, n_norm, mode = EVERYDAY_MIN, budget38, "38% cap reached, new rows capped"
        n_new = max(0, n_norm - len(hard) - n_every)
    want["normal"] = n_norm
    nrng = random.Random(SEED)
    new_pick = nrng.sample(new, n_new) if n_new < len(new) else new[:]
    every_pick = nrng.sample(every, n_every) if n_every < len(every) else every[:]
    pick = {l: by[l][:want[l]] for l in LABELS if l != "normal"}
    pick["normal"] = hard + new_pick + every_pick
    final = [p for l in LABELS for p in pick[l]]
    random.Random(SEED).shuffle(final)
    rep["rebalance"] = {"mode": mode, "per_label": want, "normal_share": f"{100 * n_norm / len(final):.1f}%",
                        "hard_negatives": {"v1": len(hard), "v2": len(hard), "by_reason_v1": dict(Counter(p["nwhy"] for p in hard))},
                        "everyday_normals": {"v1": len(every), "v2": n_every},
                        "new_unknown_normals": {"available_after_cleanup": len(new), "in": n_new, "capped": len(new) - n_new},
                        "v1_normal_total": len(by["normal"]),
                        "pools_non_normal": {l: len(by[l]) for l in LABELS if l != "normal"}}

    # 6b. TRAIN-SERVE CONSISTENCY (verified on the phone: the iOS 27 trigger passes the literal "No Name" for an unknown number
    # in Messages): in ALL train rows (seeds, v1 rows, new rows) with App Messages and an unknown PHONE-NUMBER sender, a
    # deterministic 70% (seed 20261128) get the sender "No Name"; ~30% keep the number (in case the number route works later).
    # A row whose new user turn would equal an existing one keeps its number. Seeds reported separately.
    seed_ps = []
    for r in seed_rows:
        p = parse(U(r))
        if p is None:
            raise ValueError("unparseable seed row")
        p.update(label=A(r), src="seed", user_orig=U(r))
        seed_ps.append(p)
    taken = {U(r) for r in seed_rows} | {user_turn(p["app"], p["sender"], p["history"], p["body"]) for p in final}
    nn_rep = {}
    for tag, ps in (("seeds", seed_ps), ("v1_rows", [p for p in final if p["src"] == "v1"]),
                    ("new_rows", [p for p in final if p["src"] != "v1"])):
        el = [p for p in ps if eligible(p["app"], p["sender"])]
        chosen = random.Random(SEED).sample(range(len(el)), round(NN_SHARE * len(el)))
        done, coll = 0, 0
        for i in sorted(chosen):
            p = el[i]
            u_new = user_turn(p["app"], NO_NAME, p["history"], p["body"])
            if u_new in taken:
                coll += 1; continue
            taken.add(u_new)
            p["sender_before_nn"], p["sender"] = p["sender"], NO_NAME
            done += 1
        nn_rep[tag] = {"messages_unknown_phone_rows": len(el), "to_no_name": done, "kept_as_number": len(el) - done,
                       "kept_because_duplicate_turn": coll}
    nn_rep["train_rows_total_excl_seeds"] = {k: sum(nn_rep[t][k] for t in ("v1_rows", "new_rows"))
                                             for k in ("messages_unknown_phone_rows", "to_no_name", "kept_as_number")}
    rep["no_name_shuffle"] = nn_rep

    # 7. write
    out, meta_out = Path(args.out), Path(args.meta_out)
    out.mkdir(parents=True, exist_ok=True); meta_out.mkdir(parents=True, exist_ok=True)
    seed_users = [p["user_orig"] if p["sender"] != NO_NAME else user_turn(p["app"], p["sender"], p["history"], p["body"]) for p in seed_ps]
    lines = [json.dumps({"messages": [{"role": "user", "content": u}, {"role": "assistant", "content": p["label"]}]}, ensure_ascii=False)
             for u, p in zip(seed_users, seed_ps)]
    users = []
    for p in final:
        u = user_turn(p["app"], p["sender"], p["history"], p["body"])
        q = parse(u)
        if not (q is not None and q["sender"] == p["sender"] and q["history"] == p["history"]):
            raise RuntimeError("user turn does not round-trip through parse()")
        if p["src"] != "v1":
            # hard validation on the exact written text (Aikido): no signal, no stale person name in a generated normal row
            w = dict(q, old_sender=p["old_sender"], sender_kind_shuffle=p["sender_kind_shuffle"])
            if q["body"] != p["body"] or bad_signals(w) or stale_names(w):
                raise RuntimeError("generated row fails the written-text validation")
        users.append(u)
        lines.append(json.dumps({"messages": [{"role": "user", "content": u}, {"role": "assistant", "content": p["label"]}]}, ensure_ascii=False))
    (out / "train.jsonl").write_text("\n".join(lines) + "\n")
    for f in ("test.jsonl", "config.yaml", "job_description.json"):
        shutil.copy(PRIV / "cleaned-1" / f, out / f)
    with open(meta_out / "cleaned_meta.jsonl", "w") as f:
        for p, u in zip(final, users):
            f.write(json.dumps({"label": p["label"], "lang": p["lang"], "src": p["src"], "thread": bool(p["history"]),
                                "sender": p["sender"], "sender_before_nn": p.get("sender_before_nn"), "ncls": p.get("ncls", "new_unknown" if p["src"] != "v1" else None), "user": u}, ensure_ascii=False) + "\n")
    with open(meta_out / "sender_map_new.tsv", "w") as f:
        f.write("kind\told\tnew\n")
        for k, o, n in smap:
            f.write(f"{k}\t{o}\t{n}\n")

    # 8. checks
    n = len(final)
    dist = Counter(p["label"] for p in final)
    test_users = {U(r) for r in ev_rows}
    all_users = set(users) | set(seed_users)
    G_tr = [grams(text_of(p)) for p in final] + gs(parse(u) for u in seeds)
    order2 = Counter(g for s in G_tr + refs["local_test"] + refs["fresh_check_v3"] for g in s)
    ov = {}
    for name, rows_ in (("local_test", lt), ("fresh_check_v3", fc)):
        I = PrefixIndex(order2)
        for s in G_tr:
            I.add(s)
        exact = len({one_line(text_of(x)).lower() for x in rows_} & {one_line(text_of(p)).lower() for p in final})
        ov[name] = {"exact": exact, "near": sum(I.match(grams(text_of(x))) is not None for x in rows_)}
    ph = [p for p in final if p["label"] == "phishing"]
    checks = {
        "every label >= 8%": all(dist[l] / n >= 0.08 for l in LABELS),
        "threads >= 30%": sum(bool(p["history"]) for p in final) / n >= 0.30,
        "0 exact/near overlap local_test": ov["local_test"] == {"exact": 0, "near": 0},
        "0 exact/near overlap fresh_check_v3": ov["fresh_check_v3"] == {"exact": 0, "near": 0},
        "no train row == test row": not (all_users & test_users),
        "no duplicate train user turns": len(users) + len(seed_users) == len(all_users),
    }
    pc = lambda k: f"{k} ({100 * k / n:.1f}%)"
    rep["final"] = {
        "train_rows": {"seeds": len(seed_rows), "cleaned": n, "total": len(lines)},
        "labels": {l: pc(dist[l]) for l in LABELS},
        "threads": pc(sum(bool(p["history"]) for p in final)),
        "german": pc(sum(p["lang"] == "de" for p in final)),
        "new_unknown_sender_normals": n_new,
        "new_normals_threads": f"{sum(bool(p['history']) for p in new_pick)}/{n_new}",
        "new_normals_german": f"{sum(p['lang'] == 'de' for p in new_pick)}/{n_new}",
        "normals_unknown_sender_all": f"{sum(signals.sender_kind(p['sender']) == 'unknown' for p in final if p['label'] == 'normal')}/{dist['normal']}",
        "phishing_without_link": f"{sum(not has_link(p) for p in ph)}/{len(ph)} ({100 * sum(not has_link(p) for p in ph) / max(1, len(ph)):.1f}%)",
        "relabelled_v1_rows_in_final_phishing": sum(1 for p in final if p["src"] == "v1" and p["label"] == "phishing" and p["order"] in RELABELLED),
        "overlap": ov, "checks": checks, "ALL_CHECKS_PASS": all(checks.values()),
    }
    (meta_out / "cleanup_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(json.dumps(rep, ensure_ascii=False, indent=1))


RELABELLED = {i - 63 for i in (615, 980, 1529, 1666)}   # v1 meta order (file index minus the 63 seeds)

def self_test():
    """Regression tests for the two Aikido findings (synthetic strings only, no private data)."""
    # 1. whitespace: tabs, CR, Unicode spaces and separators between protected phrases are collapsed before the checks
    seps = ("\t", "\r", "\u00a0", "\u2003", "\u3000", "\u2028", "\x1f", "  ")
    for sep in seps:
        p = dict(app="Messages", sender="+44 7700 900123", history=[f"hi{sep}there"], body=f"please buy a gift{sep}card for 100{sep}EUR")
        s, h, b = canonical(p)
        if "  " in b or any(c in b + h[0] for c in seps if c != "  ") or not bad_signals(dict(p, sender=s, history=h, body=b)):
            raise AssertionError(f"whitespace bypass with {sep!r}")
    # 2. names: full, first, tilde, role, punctuation, history and body
    cases = [("Anna Weber", "Julia Schmidt", ["Hi, Anna here", "WEBER again"], "Anna's phone. anna?"),
             ("~Lena", "~Mia", ["Lena hier!"], "Gruß, Lena."),
             ("Onkel Klaus", "Onkel Peter", ["Klaus here"], "Onkel Klaus, ok?"),
             ("~Tom (new number)", "~Ben (new number)", [], "It's Tom, new number")]
    for old, new, hist, body in cases:
        h, b, k = rename_in_text(old, new, hist, body)
        p = dict(sender=new, old_sender=old, sender_kind_shuffle="person", history=h, body=b)
        if not k or stale_names(p):
            raise AssertionError(f"stale name left for {old!r}")
        if "Onkel" in old and "Onkel" not in b:
            raise AssertionError("role word must stay")
    if not stale_names(dict(sender="~Mia", old_sender="~Lena", sender_kind_shuffle="person", history=[], body="Lena here")):
        raise AssertionError("stale check misses a name")
    print("self-test ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        main()
