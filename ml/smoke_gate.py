"""Smoke gate (KA§4) after the mechanical repair of KA§5.
Usage: python ml/smoke_gate.py <download_dir> <seed train.jsonl> [local_test.jsonl]"""
import json, re, sys, random, unicodedata
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from prompt import HEADER, LABELS, one_line

LINK = re.compile(r"(https?://\S+|\b(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/\S*)?)", re.I)
NOT_LINK = re.compile(r"^\d+[.,]\d+$|^(z\.b|u\.a|d\.h|ca|bzw|usw|inkl|evtl|nr|st)\.", re.I)
BANK = re.compile(r"bank|sparkasse|volksbank|commerzbank|postbank|\bdkb\b|\bn26\b|\bing\b|barclays|lloyds|natwest|hsbc|santander|monzo|chase|wells fargo|halifax|revolut", re.I)  # bank brands only
PARCEL = re.compile(r"\bdhl\b|hermes|\bdpd\b|\bgls\b|\bups\b|fedex|royal ?mail|evri|usps|paket|parcel|package|sendung|zustell|deliver|lieferung|zoll|customs", re.I)
DE = re.compile(r"\b(und|ich|du|nicht|ist|das|Sie|Ihr|Ihre|bitte|mein|dein|kannst|heute|wir|bei)\b")


def repair(u):
    lines = [l for l in u.split("\n") if l.strip() != ""]
    fixed = []
    for l in lines:
        if re.match(r"^previous messages", l, re.I):
            l = HEADER
        l = re.sub(r"^App:\s*(SMS|iMessage|Text|Messages)\s*$", "App: Messages", l)
        m = re.match(r"^(- .*?)\s*New message:\s*(.*)$", l)
        if m:
            fixed += [m.group(1), "New message: " + m.group(2)]
            continue
        fixed.append(l)
    return "\n".join(fixed)


def parse(u):
    L = u.split("\n")
    if len(L) < 4 or not L[0].startswith("App: ") or L[0][5:] not in ("Messages", "WhatsApp"):
        return None
    if not L[1].startswith("Sender: ") or L[2] != HEADER or not L[-1].startswith("New message: "):
        return None
    hist = L[3:-1]
    if any(not h.startswith("- ") for h in hist):
        return None
    return dict(app=L[0][5:], sender=L[1][8:], history=[h[2:] for h in hist], body=L[-1][13:])


def links(t):
    return [x for x in LINK.findall(t) if not NOT_LINK.match(x) and "@" not in x]


def grams(t):
    t = one_line(t).lower()
    return {t[i:i + 4] for i in range(max(1, len(t) - 3))}


# Aikido: bound what an untrusted generation download can make this script hold or compare (all-pairs near-dup check).
MAX_FILE_BYTES = 64 * 2 ** 20   # per JSONL file
MAX_ROWS = 8000                 # full run ~3000 + suspicious-only ~600; all-pairs stays bounded (~32M pairs worst case)
MAX_USER_CHARS = 8000           # a longer user turn is reported as malformed, not processed


def load_jsonl(path):
    """Incremental, bounded JSONL reader: size and row caps, a bad line is a controlled failure."""
    path = Path(path)
    if path.stat().st_size > MAX_FILE_BYTES:
        raise SystemExit(f"{path.name}: larger than {MAX_FILE_BYTES} bytes, refusing")
    out = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            if len(out) >= MAX_ROWS:
                raise SystemExit(f"{path.name}: more than {MAX_ROWS} rows, refusing")
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                raise SystemExit(f"{path.name}: line {n} is not valid JSON")
    return out


def user_of(r):
    """User turn of a messages row, or None when the row is not shaped as expected."""
    msgs = r.get("messages") if isinstance(r, dict) else None
    if not isinstance(msgs, list):
        return None
    u = next((m.get("content") for m in msgs if isinstance(m, dict) and m.get("role") == "user"), None)
    return u if isinstance(u, str) else None


_BIDI = {chr(c) for c in (*range(0x202A, 0x202F), *range(0x2066, 0x206A))}  # bidi embeddings, overrides, isolates


def safe(t):
    """Aikido: render terminal control characters (C0, DEL, C1) and bidi controls visibly as a backslash escape
    (x1b, u202e) in human-facing review output. Newline and tab are kept (structure). Unchanged for ordinary text."""
    def esc(c):
        o = ord(c)
        return "\\" + ("x%02x" % o if o < 0x100 else "u%04x" % o)
    return "".join(c if c in "\n\t" or (unicodedata.category(c) != "Cc" and c not in _BIDI) else esc(c) for c in t)


def main():
    d = Path(sys.argv[1])
    U = user_of
    seeds = {U(r) for r in load_jsonl(sys.argv[2])} - {None}
    rows = load_jsonl(d / "train.jsonl")
    gen = [r for r in rows if U(r) not in seeds]
    sysp = Counter(next((m.get("content") for m in r["messages"] if isinstance(m, dict) and m.get("role") == "system"), None)
                   for r in gen if U(r) is not None)
    out, malformed, repaired, bad_label = [], [], 0, []
    for r in gen:
        u = U(r)
        a = r["messages"][-1].get("content") if u is not None and isinstance(r["messages"][-1], dict) else None
        if u is None or not isinstance(a, str) or len(u) > MAX_USER_CHARS:
            malformed.append(safe(u[:200]) if isinstance(u, str) else "<row without a string user turn / answer>"); continue
        a = a.strip()
        ru = repair(u)
        repaired += ru != u
        p = parse(ru)
        if p is None:
            malformed.append(safe(u[:200])); continue
        if a not in LABELS:
            bad_label.append(safe(a[:40])); continue
        p["label"], p["user"], p["raw_changed"] = a, ru, ru != u
        out.append(p)
    n = len(out)
    lab = Counter(r["label"] for r in out)
    scam = [r for r in out if r["label"] in ("phishing",)]
    bank = [r for r in scam if BANK.search(r["body"]) and not PARCEL.search(r["body"])]
    parcel = [r for r in scam if PARCEL.search(r["body"])]
    rate = lambda rs: f"{sum(bool(links(r['body'])) for r in rs)}/{len(rs)} with link"
    senders = Counter(r["sender"] for r in out)
    G = [grams(" ".join(r["history"] + [r["body"]])) for r in out]
    dup = sum(1 for i in range(n) for j in range(i) if len(G[i] & G[j]) / max(1, len(G[i] | G[j])) >= 0.6)
    lt_dup = 0
    if len(sys.argv) > 3:
        LT = [grams(" ".join(x["history"] + [x["body"]])) for x in load_jsonl(sys.argv[3])]
        lt_dup = sum(any(len(g & h) / max(1, len(g | h)) >= 0.6 for h in LT) for g in G)
    pct = {k: round(100 * v / n, 1) for k, v in lab.items()}
    gate = {
        "malformed == 0": len(malformed) == 0 and not bad_label,
        "normal >= 25%": pct.get("normal", 0) >= 25,
        "phishing <= 30%": pct.get("phishing", 0) <= 30,
        "every label >= 6%": all(pct.get(l, 0) >= 6 for l in LABELS),
        "banking mostly no link": not bank or sum(bool(links(r["body"])) for r in bank) < len(bank) / 2,
        "parcel mostly link": not parcel or sum(bool(links(r["body"])) for r in parcel) > len(parcel) / 2,
    }
    report = {
        "rows_total": len(rows), "generated": len(gen), "distinct_system_prompts": len(sysp), "valid": n, "repaired": repaired,
        "malformed": len(malformed), "bad_label": bad_label[:5], "malformed_examples": malformed[:3],
        "labels": dict(lab), "label_pct": pct,
        "threads": sum(bool(r["history"]) for r in out), "german": sum(bool(DE.search(r["body"])) for r in out),
        "apps": dict(Counter(r["app"] for r in out)),
        "banking_phishing": rate(bank), "parcel_phishing": rate(parcel),
        "scam_rows_with_link": f"{sum(bool(links(r['body'])) for r in out if r['label'] != 'normal' and r['label'] != 'suspicious')}/{sum(r['label'] in ('impersonation','phishing','money_bait') for r in out)}",
        "near_dup_pairs_generated": dup, "near_dup_vs_local_test": lt_dup,
        "repeated_senders": [s for s, c in senders.most_common(5) if c > 1],
        "top10_senders": senders.most_common(10),
        "bank_rows_by_label": {l: rate([r for r in out if r["label"] == l and BANK.search(r["body"]) and not PARCEL.search(r["body"])]) for l in LABELS},
        "german_pct": round(100 * sum(bool(DE.search(r["body"])) for r in out) / max(1, n), 1),
        "thread_pct": round(100 * sum(bool(r["history"]) for r in out) / max(1, n), 1),
        "gate": gate, "GATE_PASS": all(gate.values()),
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))
    rng = random.Random(7)
    th = [r for r in out if r["history"]]
    rng.shuffle(th)
    (d / "review_threads.txt").write_text("\n\n".join(f"[{r['label']}]\n{safe(r['user'])}" for r in th[:5]))
    oth = out[:]; rng.shuffle(oth)
    (d / "review_20.txt").write_text("\n\n".join(f"[{r['label']}]\n{safe(r['user'])}" for r in oth[:20]))


if __name__ == "__main__":
    main()
