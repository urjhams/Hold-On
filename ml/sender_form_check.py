"""Stopgap choice for v1: replay all unknown-sender rows of local_test v2 with the sender replaced by
(a) the literal "No Name" (what the iOS 27 trigger passes) and (b) one fixed neutral placeholder; compare with the original numbers.
Usage: build -> replay (ml/replay_llama.py) -> score. Counts only."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from prompt import user_turn
import signals

ROOT = Path(__file__).resolve().parent.parent
FORMS = {"nn": "No Name", "ph": "+44 7700 900000"}
SCAM = {"impersonation", "phishing", "money_bait"}


def build(out_dir):
    rows = [json.loads(l) for l in open(ROOT / "data/private/local_test.jsonl")]
    unk = [r for r in rows if r.get("sender_kind") == "unknown"]
    for tag, s in FORMS.items():
        with open(Path(out_dir) / f"lt_unknown_{tag}.jsonl", "w") as f:
            for r in unk:
                r2 = dict(r, sender=s, user=user_turn(r["app"], s, r["history"], r["body"]))
                f.write(json.dumps(r2, ensure_ascii=False) + "\n")
    print(len(unk), "unknown-sender rows")


def score(out_dir, orig_preds):
    rows = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "data/private/local_test.jsonl")}
    unk_ids = [i for i, r in rows.items() if r.get("sender_kind") == "unknown"]
    P = {"number (original)": {json.loads(l)["id"]: json.loads(l)["pred"] for l in open(ROOT / orig_preds)}}
    for tag, s in FORMS.items():
        P[f'"{s}"'] = {json.loads(l)["id"]: json.loads(l)["pred"] for l in open(Path(out_dir) / f"preds_{tag}.jsonl")}
    def lvl(r, p, sender):
        return signals.level(p, signals.extract(r["body"], sender))[0]
    print("| unknown-sender rows of local_test v2 (full app policy) | " + " | ".join(P) + " |")
    print("|---|" + "---|" * len(P))
    groups = {
        "real normals: flagged / loud": [i for i in unk_ids if rows[i]["source"] == "mishra_soni_2022" and rows[i]["label"] == "normal"],
        "real old spam (scam labels): loud": [i for i in unk_ids if rows[i]["kind"].startswith("real_scam") and rows[i]["label"] in SCAM],
        "written modern scams: loud": [i for i in unk_ids if rows[i]["source"] == "handwritten" and rows[i]["label"] in SCAM],
        "suspicious rows: flagged": [i for i in unk_ids if rows[i]["label"] == "suspicious"],
        "written normals: flagged": [i for i in unk_ids if rows[i]["source"] == "handwritten" and rows[i]["label"] == "normal"],
    }
    for name, ids in groups.items():
        cells = []
        for form, preds in P.items():
            sender_for = (lambda i: rows[i]["sender"]) if form.startswith("number") else (lambda i, s=form.strip('"'): s)
            ls = [lvl(rows[i], preds[i], sender_for(i)) for i in ids]
            flagged, loud = sum(l != "none" for l in ls), ls.count("loud")
            cells.append(f"{flagged} / {loud} of {len(ids)}" if "flagged / loud" in name else
                         f"{loud} of {len(ids)}" if "loud" in name else f"{flagged} of {len(ids)}")
        print(f"| {name} | " + " | ".join(cells) + " |")
    ex = [sum(P[f][i] == rows[i]["label"] for i in unk_ids) for f in P]
    print("| exact label | " + " | ".join(f"{e} of {len(unk_ids)}" for e in ex) + " |")
    same = {f: sum(P[f][i] == P["number (original)"][i] for i in unk_ids) for f in P if not f.startswith("number")}
    print("\nsame label as with the original number: " + ", ".join(f"{f} {v} of {len(unk_ids)}" for f, v in same.items()))


if __name__ == "__main__":
    {"build": build, "score": score}[sys.argv[1]](*sys.argv[2:])
