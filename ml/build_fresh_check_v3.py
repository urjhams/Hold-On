"""Blind fresh check v3 (data v2 iteration, step a): 100 REAL normal messages (ham) from Mishra & Soni 2022 never used before.
Fixed seed 20261130. Same structure as local_test real normals (ml/build_data.py): 2/3 tricky + 1/3 everyday, every 3rd row an
unknown fictional sender. Excludes every CSV row in data/private/splits.json and anything near-duplicate (char 4-gram Jaccard >= 0.6)
to local_test, ml/job train/test, data/private/cleaned-1/train.jsonl, the full-1/susp-1 generated rows and each other.
No model runs here. Run: python -I ml/build_fresh_check_v3.py"""
import hashlib, json, random, re, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from prompt import user_turn
from build_data import TRICKY, FIRST, LAST, grams, load_csv
from cleanup import PrefixIndex
from collections import Counter

SEED = 20261130
ROOT = Path(__file__).resolve().parent.parent
PRIV = ROOT / "data/private"
OUT = PRIV / "fresh_check_v3.jsonl"
N_TRICKY, N_EVERYDAY, UNKNOWN_EVERY = 67, 33, 3


def cats(t):
    return [k for k, p in TRICKY.items() if re.search(p, t.lower())]


def parse_user(u):
    L = u.split("\n")
    hist = [h[2:] for h in L[3:-1] if h.startswith("- ")]
    body = L[-1][13:] if L[-1].startswith("New message: ") else L[-1]
    sender = L[1][8:] if len(L) > 1 and L[1].startswith("Sender: ") else ""
    return sender, " ".join(hist + [body])


def main():
    if OUT.exists():
        raise SystemExit(f"{OUT} exists: built once, never rebuilt")
    rng = random.Random(SEED)
    splits = json.loads((PRIV / "splits.json").read_text())
    used_idx = set(splits["local_test_csv_rows"]) | set(splits["seed_csv_rows"])

    ref_texts, senders_used = [], set()
    for r in map(json.loads, open(PRIV / "local_test.jsonl")):
        ref_texts.append(" ".join(r["history"] + [r["body"]])); senders_used.add(r["sender"])
    U = lambda r: next(m["content"] for m in r["messages"] if m["role"] == "user")
    for p in (ROOT / "ml/job/train.jsonl", ROOT / "ml/job/test.jsonl", PRIV / "cleaned-1/train.jsonl",
              PRIV / "full-1/train.jsonl", PRIV / "susp-1/train.jsonl"):
        for l in open(p):
            s, t = parse_user(U(json.loads(l)))
            ref_texts.append(t); senders_used.add(s)
    ref_g = [grams(t) for t in ref_texts]

    data = load_csv()
    ham = [r for r in data if r["LABEL"].strip().lower() == "ham" and len(r["TEXT"]) >= 12 and r["idx"] not in used_idx]
    rng.shuffle(ham)
    cand_g = {r["idx"]: grams(r["TEXT"]) for r in ham}
    order = Counter(g for s in ref_g + list(cand_g.values()) for g in s)
    I_ref, I_pick = PrefixIndex(order), PrefixIndex(order)
    for s in ref_g:
        I_ref.add(s)

    skipped = Counter()

    def pick(n, pred):
        out = []
        for r in ham:
            if len(out) == n:
                break
            if r.get("_taken") or not pred(r):
                continue
            g = cand_g[r["idx"]]
            if I_ref.match(g) is not None:
                skipped["near_dup_vs_reference"] += 1; continue
            if I_pick.match(g) is not None:
                skipped["near_dup_within_fresh"] += 1; continue
            I_pick.add(g); r["_taken"] = True; out.append(r)
        if not (len(out) == n):
            raise ValueError(f"only {len(out)} of {n}")
        return out

    tricky = pick(N_TRICKY, lambda r: cats(r["TEXT"]) and len(r["TEXT"]) >= 20)
    everyday = pick(N_EVERYDAY, lambda r: not cats(r["TEXT"]))

    def uniq(f):
        while (v := f()) in senders_used:
            pass
        senders_used.add(v)
        return v
    rows = []
    for kind, rs in (("real_normal_tricky", tricky), ("real_normal_everyday", everyday)):
        for r in rs:
            rows.append(dict(id=f"f3-{r['idx']}", split="fresh_check_v3", kind=kind, lang="en", fidelity="verbatim", app="Messages",
                             sender=None, sender_kind=None, history=[], body=r["TEXT"], label="normal", thread=False,
                             source="mishra_soni_2022", tricky_cats=cats(r["TEXT"])))
    for i, r in enumerate(rows):
        if i % UNKNOWN_EVERY == 0:
            r["sender"] = uniq(lambda: rng.choice([
                lambda: f"+44 7700 900{rng.randrange(1000):03d}",
                lambda: f"+1 ({rng.choice([202, 206, 305, 312, 415, 512, 617, 713])}) 555-01{rng.randrange(100):02d}"])())
            r["sender_kind"] = "unknown"
        else:
            r["sender"] = uniq(lambda: f"{rng.choice(FIRST)} {rng.choice(LAST)}")
            r["sender_kind"] = "contact"
        r["user"] = user_turn(r["app"], r["sender"], r["history"], r["body"])
    if not (len({r["id"] for r in rows}) == len(rows) == 100):
        raise ValueError("expected 100 rows with unique ids")
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    sha = hashlib.sha256(OUT.read_bytes()).hexdigest()
    ts = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    stats = {"rows": len(rows), "kind": dict(Counter(r["kind"] for r in rows)),
             "sender_kind_by_kind": dict(Counter(f"{r['kind']}/{r['sender_kind']}" for r in rows)),
             "reference_texts": len(ref_texts), "skipped": dict(skipped), "sha256": sha, "created": ts}
    (PRIV / "fresh_check_v3.README.md").write_text(f"""# fresh_check_v3 (private, never uploaded, never committed)

Blind check for the data v2 iteration (CLAUDE.md §8 Saturday v1 paragraph). 100 REAL normal SMS (ham) from Mishra & Soni 2022
(Mendeley f45bkkt8pr v1, CC BY 4.0), never used before: no CSV row of data/private/splits.json (local_test + seed rows), no near-duplicate
(char 4-gram Jaccard >= 0.6) of local_test, ml/job train/test, data/private/cleaned-1/train.jsonl, the full-1 and susp-1 generated rows,
or of each other. Built by ml/build_fresh_check_v3.py, seed {SEED}, before any model saw it.

- File: data/private/fresh_check_v3.jsonl
- sha256: {sha}
- created: {ts}
- rows: {len(rows)} ({stats['kind']}), senders: {stats['sender_kind_by_kind']}
- every 3rd row an unknown fictional sender (UK +44 7700 900xxx or US +1 (xxx) 555-01xx), the rest "First Last" contact names
- near-dup skips while drawing: {dict(skipped)}

Rule: no model runs on this file until the v2 model exists (step e); v1 and v2 are then replayed once each.
""")
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
