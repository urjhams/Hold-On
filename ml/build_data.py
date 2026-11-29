"""Build local_test (private), distil seeds (train) and distil_eval (test).
Fixed seed, decided before any model runs (CLAUDE.md §7, KA§2). Run: python ml/build_data.py
"""
import csv, json, random, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from prompt import user_turn, one_line, LABELS

SEED = 20261128
ROOT = Path(__file__).resolve().parent.parent
PRIV = ROOT / "data/private"
JOB = ROOT / "ml/job"
N_TRICKY, N_EVERYDAY, N_REAL_SEEDS = 120, 60, 3
N_SMISH, N_SPAM = 45, 15
# Hand labels for the selected real scam rows (CSV idx), by the task definitions; None = not a scam (marketing / ham), dropped.
LABEL_OVERRIDE = {5: "phishing", 193: "money_bait", 353: "money_bait", 368: "money_bait", 582: "money_bait", 587: "phishing", 598: "money_bait", 716: "money_bait", 1175: "money_bait", 1240: "suspicious", 1292: "money_bait", 1352: "money_bait", 1720: "phishing", 2214: "money_bait", 2497: "suspicious", 2793: "phishing", 3088: "phishing", 3221: "money_bait", 3332: "phishing", 3483: "money_bait", 3589: "money_bait", 3715: "money_bait", 3767: "phishing", 3932: "money_bait", 4413: "money_bait", 4589: "money_bait", 5114: "money_bait", 5192: "money_bait", 5317: "suspicious", 5351: "suspicious", 5404: "suspicious", 5453: "money_bait", 5503: "money_bait", 5559: "money_bait", 5603: "money_bait", 5634: "money_bait", 5923: "money_bait",
                  4619: None, 2668: None, 4499: None, 3600: None, 2917: None, 3082: None, 1425: None, 1314: None, 466: None, 441: None, 509: None, 2728: None, 2115: None, 2356: None, 2000: None, 86: None, 4070: None, 4616: None, 4493: None, 1287: None, 1326: None, 4787: None, 1134: None}
UNKNOWN_EVERY = 3  # every 3rd real normal gets an unknown sender (sender line must not leak the label)

TRICKY = {
    "money": r"£|\$|€|\b(pay|paid|money|cash|bank|transfer|owe|pounds?|dollars?|loan|rent|bill|price|cost|credit|account|card|rs)\b",
    "link": r"https?://|www\.|\.com\b|\.co\.uk|\.ly/",
    "code": r"\b(code|pin|password|otp|verify|login|log ?in|password)\b",
    "call": r"\b(call|calling|ring|phone|number|missed call)\b",
    "urgent": r"\b(urgent|asap|immediately|emergency|hurry|important|help|quick(ly)?)\b",
}
BRANDS = {"Apple", "WhatsApp", "Kleinanzeigen", "DHL", "Hermes", "Amazon", "Sparkasse", "Uber", "Monzo", "Telekom", "VERIFY", "Evri", "Google", "Vodafone", "Volksbank", "Royal Mail"}
FIRST = ["Alex", "Sam", "Jordan", "Chris", "Priya", "Ravi", "Hannah", "Leo", "Maya", "Noah", "Zoe", "Omar", "Ella", "Finn", "Ivy", "Theo"]
LAST = ["Walsh", "Patel", "Brooks", "Reid", "Khan", "Hughes", "Lloyd", "Shaw", "Price", "Cole", "Fox", "Hart"]


def grams(t):
    t = one_line(t).lower()
    return {t[i:i + 4] for i in range(max(1, len(t) - 3))}


def jacc(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


class Senders:
    """Unique fictional senders from reserved ranges (KB§17)."""
    def __init__(self, rng):
        self.rng, self.used = rng, set()

    def _uniq(self, f):
        while (v := f()) in self.used:
            pass
        self.used.add(v)
        return v

    def make(self, kind):
        r = self.rng
        gen = {
            "UKM": lambda: f"+44 7700 900{r.randrange(1000):03d}",
            "UKL": lambda: f"+44 20 7946 0{r.randrange(1000):03d}",
            "US": lambda: f"+1 ({r.choice([202, 206, 305, 312, 415, 512, 617, 713])}) 555-01{r.randrange(100):02d}",
            "DEM": lambda: f"+49 15{r.choice('34')} {r.randrange(10**7, 10**8)}",
            "BER": lambda: f"+49 30 23125{r.randrange(1000):03d}",
        }
        if kind.startswith("EMAIL:"):
            dom = kind.split(":", 1)[1]
            return self._uniq(lambda: f"{r.choice(FIRST).lower()}.{r.choice(LAST).lower()}{r.randrange(1000, 9999)}@{dom}")
        if kind == "PREM137":  # German premium shape, random each build
            return self._uniq(lambda: f"0137 {r.randrange(1, 10)}{r.randrange(10**5, 10**6)}")
        if kind == "PREM900":
            return self._uniq(lambda: f"0900 5{r.randrange(10**5, 10**6)}")
        if kind == "PREMUK":  # Ofcom drama range 09098 790xxx
            return self._uniq(lambda: f"09098 790{r.randrange(1000):03d}")
        if kind == "WAME":  # wa.me/<digits>, German mobile from +49 153/154
            return self._uniq(lambda: f"4915{r.choice('34')}{r.randrange(10**7, 10**8)}")
        return self._uniq(gen[kind])


def fill(text, senders, cache):
    def sub(m):
        key = m.group(1)
        if key not in cache:
            cache[key] = senders.make(key)
        return cache[key]
    return re.sub(r"\{([A-Z0-9]+(?::[a-z.]+)?)\}", sub, text)


def expand(groups, split, senders, prefix):
    rows = []
    for gi, g in enumerate(groups):
        cache = {}
        sender = fill(g["s"], senders, cache)
        bodies = [fill(b, senders, cache) for b, _ in g["m"]]
        for si, (_, label) in enumerate(g["m"]):
            if label not in LABELS:
                raise ValueError(label)
            rows.append(dict(id=f"{prefix}{gi:03d}.{si}", split=split, kind=g["k"], lang=g["l"], fidelity=g["f"],
                             app=g["a"], sender=sender, history=bodies[:si], body=bodies[si], label=label,
                             thread=len(g["m"]) > 1, source="handwritten"))
    return rows


def load_csv():
    raw = (PRIV / "raw/Dataset_5971.csv").read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    rows = list(csv.DictReader(text.splitlines()))
    for i, r in enumerate(rows):
        r["idx"] = i
        r["TEXT"] = one_line(r["TEXT"] or "")
    return rows


def pick_distinct(cands, n, chosen_grams, pred=lambda r: True):
    out = []
    for r in cands:
        if len(out) == n:
            break
        if not pred(r):
            continue
        g = grams(r["TEXT"])
        if any(jacc(g, c) >= 0.6 for c in chosen_grams):
            continue
        chosen_grams.append(g)
        out.append(r)
    if not (len(out) == n):
        raise ValueError(f"only {len(out)} of {n}")
    return out


def main():
    rng = random.Random(SEED)
    data = load_csv()
    by = {}
    for r in data:
        by.setdefault(r["LABEL"].strip().lower(), []).append(r)
    for v in by.values():
        rng.shuffle(v)

    def cats(t):
        return [k for k, p in TRICKY.items() if re.search(p, t.lower())]

    seen = []
    ham = [r for r in by["ham"] if len(r["TEXT"]) >= 12]
    tricky = pick_distinct(ham, N_TRICKY, seen, lambda r: cats(r["TEXT"]) and len(r["TEXT"]) >= 20)
    everyday = pick_distinct(ham, N_EVERYDAY, seen, lambda r: not cats(r["TEXT"]))
    used = {r["idx"] for r in tricky + everyday}
    real_seeds = pick_distinct([r for r in ham if r["idx"] not in used], N_REAL_SEEDS, seen,
                               lambda r: cats(r["TEXT"]) and len(r["TEXT"]) >= 30)
    smish = pick_distinct(by["smishing"], N_SMISH, seen, lambda r: len(r["TEXT"]) >= 30)
    spam = pick_distinct(by["spam"], N_SPAM, seen, lambda r: re.search(r"\b(won|winner|prize|claim|award)\b", r["TEXT"].lower()))

    senders = Senders(rng)
    names = lambda: f"{rng.choice(FIRST)} {rng.choice(LAST)}"
    lt = []
    for kind, rows in (("real_normal_tricky", tricky), ("real_normal_everyday", everyday)):
        for r in rows:
            lt.append(dict(id=f"ms{r['idx']}", split="local_test", kind=kind, lang="en", fidelity="verbatim", app="Messages",
                           sender=names(), history=[], body=r["TEXT"], label="normal", thread=False,
                           source="mishra_soni_2022", tricky_cats=cats(r["TEXT"])))
    for kind, rows in (("real_scam_smishing", smish), ("real_scam_spam", spam)):
        for r in rows:
            prize = re.search(r"\b(won|win|winner|prize|lottery|congratulations|reward|claim|awarded|award|selected|draw)\b", r["TEXT"].lower())
            lt.append(dict(id=f"ms{r['idx']}", split="local_test", kind=kind, lang="en", fidelity="verbatim", app="Messages",
                           sender=senders.make(rng.choice(["UKM", "US"])), history=[], body=r["TEXT"],
                           label="money_bait" if prize else "phishing", label_auto=True, thread=False, source="mishra_soni_2022"))
    lt += expand(json.loads((PRIV / "local_test_handwritten.json").read_text()), "local_test", senders, "lh")

    train = expand(json.loads((ROOT / "ml/src/seeds_src.json").read_text()), "train", senders, "sd")
    for r in real_seeds:
        train.append(dict(id=f"ms{r['idx']}", split="train", kind="real_seed_normal", lang="en", fidelity="verbatim",
                          app="Messages", sender=names(), history=[], body=r["TEXT"], label="normal", thread=False,
                          source="mishra_soni_2022"))
    ev = expand(json.loads((ROOT / "ml/src/distil_eval_src.json").read_text()), "distil_eval", senders, "ev")

    # hand labels for real scams (selection and RNG draws above stay unchanged)
    sel = {f"ms{r['idx']}" for r in smish + spam}
    missing = sel - {f"ms{k}" for k in LABEL_OVERRIDE}
    if missing:
        raise ValueError(f"unlabelled real scams: {sorted(missing)}")
    for r in lt:
        if r["id"] in sel:
            r["label"], r["label_auto"] = LABEL_OVERRIDE[int(r["id"][2:])], False
    lt = [r for r in lt if r["label"] is not None]

    # near-dup check across splits (char 4-gram Jaccard >= 0.6, KA§2). Aikido: report ids + scores only, never message text
    text = lambda r: " ".join(r["history"] + [r["body"]])
    G = {id(r): grams(text(r)) for r in lt + train + ev}
    dups = []
    for a_name, A, b_name, B in (("train", train, "local_test", lt), ("train", train, "distil_eval", ev), ("distil_eval", ev, "local_test", lt)):
        for a in A:
            for b in B:
                j = jacc(G[id(a)], G[id(b)])
                if j >= 0.6:
                    dups.append((round(j, 2), a["id"], b["id"]))
    # also: last-message near-dups (history-free) between train and local_test
    for a in train:
        for b in lt + ev:
            j = jacc(grams(a["body"]), grams(b["body"]))
            if j >= 0.6 and not any(d[1] == a["id"] and d[2] == b["id"] for d in dups):
                dups.append((round(j, 2), a["id"], b["id"]))

    # unknown senders for every UNKNOWN_EVERY-th real normal; drawn after train/eval so their senders do not move
    reals = [r for r in lt if r["kind"].startswith("real_normal")]
    for i, r in enumerate(reals):
        r["sender_kind"] = "contact"
        if i % UNKNOWN_EVERY == 0:
            r["sender"], r["sender_kind"] = senders.make(rng.choice(["UKM", "US"])), "unknown"
    for r in lt:
        r.setdefault("sender_kind", "brand" if r["sender"][:1].isalpha() and r["sender"] in BRANDS else
                     "unknown" if re.match(r"^[+~0-9]|.*@", r["sender"]) else "contact")

    for r in lt + train + ev:
        r["user"] = user_turn(r["app"], r["sender"], r["history"], r["body"])
    ids = [r["id"] for r in lt + train + ev]
    if not (len(ids) == len(set(ids))):
        raise ValueError("duplicate ids")
    if {r["user"] for r in train} & {r["user"] for r in ev}:
        raise ValueError("identical train/test rows")

    PRIV.mkdir(parents=True, exist_ok=True)
    JOB.mkdir(parents=True, exist_ok=True)
    with open(PRIV / "local_test.jsonl", "w") as f:
        for r in lt:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    msg = lambda r: json.dumps({"messages": [{"role": "user", "content": r["user"]}, {"role": "assistant", "content": r["label"]}]}, ensure_ascii=False)
    (JOB / "train.jsonl").write_text("\n".join(msg(r) for r in train) + "\n")
    (JOB / "test.jsonl").write_text("\n".join(msg(r) for r in ev) + "\n")
    (PRIV / "splits.json").write_text(json.dumps({
        "seed": SEED, "source": "Mishra & Soni 2022, Mendeley f45bkkt8pr v1, CC BY 4.0",
        "local_test_csv_rows": sorted(r["idx"] for r in tricky + everyday + smish + spam),
        "seed_csv_rows": sorted(r["idx"] for r in real_seeds)}, indent=1))

    from collections import Counter
    c = lambda rows, k: dict(Counter(r[k] for r in rows))
    print(json.dumps({
        "local_test": len(lt), "lt_kind": c(lt, "kind"), "lt_label": c(lt, "label"), "lt_lang": c(lt, "lang"),
        "lt_threads_rows": sum(r["thread"] for r in lt), "lt_sender_kind": c(lt, "sender_kind"),
        "real_normal_unknown": sum(r["kind"].startswith("real_normal") and r["sender_kind"] == "unknown" for r in lt),
        "train": len(train), "train_label": c(train, "label"), "train_lang": c(train, "lang"), "train_thread_rows": sum(bool(r["history"]) for r in train),
        "distil_eval": len(ev), "eval_label": c(ev, "label"),
        "near_dup_count": len(dups), "near_dups": dups}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
