"""Blind fresh check v3 (data v2 iteration, step a): 100 REAL normal messages (ham) from Mishra & Soni 2022 never used before.
Fixed seed 20261130. Same structure as local_test real normals (ml/build_data.py): 2/3 tricky + 1/3 everyday, every 3rd row an
unknown fictional sender. Excludes every CSV row in data/private/splits.json and anything near-duplicate (char 4-gram Jaccard >= 0.6)
to local_test, ml/job train/test, data/private/cleaned-1/train.jsonl, the full-1/susp-1 generated rows and each other.
No model runs here.

The output is a fixed blind test set: it is built ONCE and never rebuilt. Its SHA-256 was recorded at build time
(fresh_check_v3.README.md, 2026-11-28T16:09:58+01:00) and is pinned below as EXPECTED_SHA256, so a digest computed from the
file itself is never the authority. Every replay should call verified_rows() (or run --verify) and stop on failure.

Run:
  python -I ml/build_fresh_check_v3.py                   build (refuses if the output or manifest already exists)
  python -I ml/build_fresh_check_v3.py --verify          fail closed unless the file matches the pinned digest, passes the
                                                         schema/source checks, and (when present) matches the manifest;
                                                         also rebuilds in memory from the seed and reports if it reproduces
  python -I ml/build_fresh_check_v3.py --write-manifest  verify the EXISTING file, then write the manifest (exclusive create)"""
import argparse, hashlib, json, os, random, re, stat, sys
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
MANIFEST = PRIV / "fresh_check_v3.manifest.json"
README = PRIV / "fresh_check_v3.README.md"
N_TRICKY, N_EVERYDAY, UNKNOWN_EVERY = 67, 33, 3
# Trusted digest of the one and only build (recorded at build time, before any model saw the file). Never edit to match a file.
EXPECTED_SHA256 = "6cc78abc0f8da3b8abb6c83053befcc809e5fc7edf524b97eb0919590796f16c"
EXPECTED_CREATED = "2026-11-28T16:09:58+01:00"
CSV_PATH = PRIV / "raw/Dataset_5971.csv"
SPLITS = PRIV / "splits.json"
LOCAL_TEST = PRIV / "local_test.jsonl"
REF_FILES = (ROOT / "ml/job/train.jsonl", ROOT / "ml/job/test.jsonl", PRIV / "cleaned-1/train.jsonl",
             PRIV / "full-1/train.jsonl", PRIV / "susp-1/train.jsonl")
SOURCES = (CSV_PATH, SPLITS, LOCAL_TEST) + REF_FILES
ROW_KEYS = {"id", "split", "kind", "lang", "fidelity", "app", "sender", "sender_kind", "history", "body", "label", "thread",
            "source", "tricky_cats", "user"}
UNKNOWN_RE = re.compile(r"\+44 7700 900\d{3}|\+1 \((?:202|206|305|312|415|512|617|713)\) 555-01\d{2}")


def cats(t):
    return [k for k, p in TRICKY.items() if re.search(p, t.lower())]


def parse_user(u):
    L = u.split("\n")
    hist = [h[2:] for h in L[3:-1] if h.startswith("- ")]
    body = L[-1][13:] if L[-1].startswith("New message: ") else L[-1]
    sender = L[1][8:] if len(L) > 1 and L[1].startswith("Sender: ") else ""
    return sender, " ".join(hist + [body])


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def source_hashes():
    return {str(p.relative_to(ROOT)): sha256_file(p) for p in SOURCES}


def used_csv_rows():
    splits = json.loads(SPLITS.read_text())
    return set(splits["local_test_csv_rows"]) | set(splits["seed_csv_rows"])


def serialize(rows):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")


def read_regular(p):
    """Read a file only if it is a regular file and not a symlink (O_NOFOLLOW); fail closed otherwise."""
    st = os.lstat(p)
    if not stat.S_ISREG(st.st_mode):
        raise SystemExit(f"{p} is not a regular file (symlink or special file): refusing")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        return f.read()


def write_exclusive(p, data):
    """Create p exclusively (fails if anything, including a dangling symlink, exists there), never follows symlinks."""
    if os.path.lexists(p):
        raise SystemExit(f"{p} exists: refusing to overwrite")
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def build_rows():
    """Deterministic draw from SEED and the source files. Returns (rows, stats). Writes nothing."""
    rng = random.Random(SEED)
    used_idx = used_csv_rows()

    ref_texts, senders_used = [], set()
    for r in map(json.loads, open(LOCAL_TEST)):
        ref_texts.append(" ".join(r["history"] + [r["body"]])); senders_used.add(r["sender"])
    U = lambda r: next(m["content"] for m in r["messages"] if m["role"] == "user")
    for p in REF_FILES:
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
    stats = {"rows": len(rows), "kind": dict(Counter(r["kind"] for r in rows)),
             "sender_kind_by_kind": dict(Counter(f"{r['kind']}/{r['sender_kind']}" for r in rows)),
             "reference_texts": len(ref_texts), "skipped": dict(skipped)}
    return rows, stats


def validate_rows(rows):
    """Independent schema / namespace / source checks on the parsed rows. Returns a list of problems (empty = valid)."""
    bad = []
    if len(rows) != N_TRICKY + N_EVERYDAY:
        bad.append(f"row count {len(rows)} != {N_TRICKY + N_EVERYDAY}")
    csv_rows = {r["idx"]: r for r in load_csv()}
    used_idx = used_csv_rows()
    ids, senders = set(), set()
    for i, r in enumerate(rows):
        if set(r) != ROW_KEYS:
            bad.append(f"row {i}: keys differ from schema"); continue
        m = re.fullmatch(r"f3-(\d+)", str(r["id"]))
        if not m:
            bad.append(f"row {i}: id outside the f3-<csv idx> namespace"); continue
        idx = int(m.group(1))
        ids.add(r["id"]); senders.add(r["sender"])
        src_row = csv_rows.get(idx)
        if src_row is None or src_row["LABEL"].strip().lower() != "ham" or src_row["TEXT"] != r["body"]:
            bad.append(f"row {i}: body is not the verbatim ham CSV row it names")
        if idx in used_idx:
            bad.append(f"row {i}: CSV row already used by local_test/seeds")
        want_kind = "real_normal_tricky" if i < N_TRICKY else "real_normal_everyday"
        fixed = dict(split="fresh_check_v3", kind=want_kind, lang="en", fidelity="verbatim", app="Messages", history=[],
                     label="normal", thread=False, source="mishra_soni_2022")
        if any(r[k] != v for k, v in fixed.items()):
            bad.append(f"row {i}: fixed fields differ")
        if r["tricky_cats"] != cats(r["body"]) or bool(r["tricky_cats"]) != (want_kind == "real_normal_tricky"):
            bad.append(f"row {i}: tricky_cats inconsistent")
        want_sk = "unknown" if i % UNKNOWN_EVERY == 0 else "contact"
        if r["sender_kind"] != want_sk:
            bad.append(f"row {i}: sender_kind != {want_sk}")
        elif want_sk == "unknown" and not UNKNOWN_RE.fullmatch(r["sender"] or ""):
            bad.append(f"row {i}: unknown sender outside the fictional ranges")
        elif want_sk == "contact" and not (isinstance(r["sender"], str) and len(r["sender"].split(" ")) == 2
                                           and r["sender"].split(" ")[0] in FIRST and r["sender"].split(" ")[1] in LAST):
            bad.append(f"row {i}: contact sender not a FIRST LAST name")
        if r["user"] != user_turn(r["app"], r["sender"], r["history"], r["body"]):
            bad.append(f"row {i}: user turn differs from prompt.user_turn")
    if len(ids) != len(rows):
        bad.append("ids not unique")
    if len(senders) != len(rows):
        bad.append("senders not unique")
    return bad


def check_existing(require_manifest):
    """Fail closed unless OUT is the exact pinned artifact and passes validation. Returns (data bytes, rows)."""
    data = read_regular(OUT)
    sha = hashlib.sha256(data).hexdigest()
    if sha != EXPECTED_SHA256:
        raise SystemExit(f"{OUT.name}: sha256 {sha} != pinned {EXPECTED_SHA256}: NOT the blind set, do not replay")
    rows = [json.loads(l) for l in data.decode("utf-8").splitlines()]
    if serialize(rows) != data:
        raise SystemExit(f"{OUT.name}: not in canonical serialization")
    bad = validate_rows(rows)
    if bad:
        raise SystemExit(f"{OUT.name}: {len(bad)} validation problems, first: {bad[:3]}")
    if require_manifest or os.path.lexists(MANIFEST):
        man = json.loads(read_regular(MANIFEST))
        if man.get("output_sha256") != EXPECTED_SHA256 or man.get("seed") != SEED:
            raise SystemExit(f"{MANIFEST.name}: output digest or seed differs from the pinned values")
    return data, rows


def verified_rows():
    """For replay scripts: the blind rows, only after the pinned-digest and schema checks pass."""
    return check_existing(require_manifest=False)[1]


def cmd_verify():
    data, rows = check_existing(require_manifest=True)
    man = json.loads(read_regular(MANIFEST))
    now = source_hashes()
    drift = sorted(k for k, v in man.get("source_sha256", {}).items() if now.get(k) != v)
    rebuilt, _ = build_rows()
    reproduced = serialize(rebuilt) == data
    report = {"output_sha256_ok": True, "rows": len(rows), "schema_ok": True, "seed": SEED,
              "source_drift_since_manifest": drift, "rebuild_reproduces_output": reproduced}
    print(json.dumps(report, indent=1))
    if drift:
        raise SystemExit("FAIL: source files changed since the manifest was recorded")
    if man.get("rebuild_reproduces_output") and not reproduced:
        raise SystemExit("FAIL: same seed and sources no longer reproduce the output (code drift)")
    print("OK: fresh_check_v3 verified")


def cmd_write_manifest():
    if os.path.lexists(MANIFEST):
        raise SystemExit(f"{MANIFEST} exists: refusing to overwrite")
    data, rows = check_existing(require_manifest=False)
    rebuilt, stats = build_rows()
    reproduced = serialize(rebuilt) == data
    man = {"file": str(OUT.relative_to(ROOT)), "seed": SEED, "output_sha256": EXPECTED_SHA256,
           "output_created": EXPECTED_CREATED, "output_bytes": len(data), "rows": len(rows),
           "kind": dict(Counter(r["kind"] for r in rows)),
           "sender_kind_by_kind": dict(Counter(f"{r['kind']}/{r['sender_kind']}" for r in rows)),
           "source_sha256": source_hashes(), "rebuild_reproduces_output": reproduced,
           "manifest_created": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
           "note": ("output digest pinned at build time (README + EXPECTED_SHA256); source digests recorded when this manifest "
                    "was written; rebuild_reproduces_output = an in-memory rebuild from the seed and these sources gives the "
                    "same bytes")}
    write_exclusive(MANIFEST, (json.dumps(man, indent=1) + "\n").encode("utf-8"))
    print(json.dumps({k: man[k] for k in ("seed", "rows", "rebuild_reproduces_output")}, indent=1))


def cmd_build():
    for p in (OUT, MANIFEST, README):
        if os.path.lexists(p):
            raise SystemExit(f"{p} exists: built once, never rebuilt")
    rows, stats = build_rows()
    data = serialize(rows)
    sha = hashlib.sha256(data).hexdigest()
    ts = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    write_exclusive(OUT, data)
    if hashlib.sha256(read_regular(OUT)).hexdigest() != sha:
        raise SystemExit("written file does not match the built bytes")
    stats.update(sha256=sha, created=ts)
    man = {"file": str(OUT.relative_to(ROOT)), "seed": SEED, "output_sha256": sha, "output_created": ts,
           "output_bytes": len(data), "rows": len(rows), "kind": stats["kind"],
           "sender_kind_by_kind": stats["sender_kind_by_kind"], "source_sha256": source_hashes(),
           "rebuild_reproduces_output": True, "manifest_created": ts,
           "note": "written by the build itself; pin output_sha256 as EXPECTED_SHA256 in this script and commit it"}
    write_exclusive(MANIFEST, (json.dumps(man, indent=1) + "\n").encode("utf-8"))
    skipped = stats["skipped"]
    write_exclusive(README, f"""# fresh_check_v3 (private, never uploaded, never committed)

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
""".encode("utf-8"))
    print(json.dumps(stats, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--verify", action="store_true")
    g.add_argument("--write-manifest", action="store_true")
    a = ap.parse_args()
    if a.verify:
        cmd_verify()
    elif a.write_manifest:
        cmd_write_manifest()
    else:
        cmd_build()


if __name__ == "__main__":
    main()
