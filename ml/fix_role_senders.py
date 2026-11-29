"""Quân's rule (away list, item 1): impersonation rows whose SENDER is a bare family role: keep at most 15 (hacked-account cases);
the rest (saved contact claiming a new/friend's number, which contradicts a saved contact) get a unique fictional unknown number.
Rewrites data/private/cleaned-1/train.jsonl in place (backup kept), logs counts before/after."""
import json, random, re, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from prompt import user_turn, HEADER

ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "data/private/cleaned-1/train.jsonl"
ROLES = {"mama", "mom", "mum", "mommy", "mummy", "dad", "daddy", "papa", "mutti", "vati", "oma", "opa", "grandma", "grandpa",
         "nan", "nana", "granny", "mother", "father", "mutter", "vater"}
NEWNUM = re.compile(r"neue[n]? nummer|new (phone )?number|friend'?s (phone|number)|mate'?s number|nummer (von )?(einem|einer|nem) (freund|kumpel|freundin)|handy (von|eines) (freund|kumpel)|anderes handy|borrowed (a )?phone|nummer eines freundes", re.I)
DE = re.compile(r"\b(und|ich|du|nicht|ist|das|bitte|mein|dein|kannst|heute|hab|neue)\b", re.I)


def parse(u):
    L = u.split("\n")
    return dict(app=L[0][5:], sender=L[1][8:], history=[h[2:] for h in L[3:-1]], body=L[-1][13:])


rows = [json.loads(l) for l in open(P)]
used = {parse(r["messages"][0]["content"])["sender"] for r in rows}
role_imp = [i for i, r in enumerate(rows)
            if parse(r["messages"][0]["content"])["sender"].strip().lower() in ROLES and r["messages"][1]["content"] == "impersonation"]
newnum = [i for i in role_imp if NEWNUM.search(" ".join(parse(rows[i]["messages"][0]["content"])["history"] + [parse(rows[i]["messages"][0]["content"])["body"]]))]
change = set(newnum)
keep = [i for i in role_imp if i not in change]
if len(keep) > 15:  # still over the cap: change the extra ones too (deterministic)
    rng = random.Random(20261128)
    extra = sorted(keep); rng.shuffle(extra)
    change |= set(extra[: len(keep) - 15])
rng = random.Random(20261129)


def fresh(german):
    while True:
        n = f"+49 15{rng.choice('34')} {rng.randrange(10**7, 10**8)}" if german else f"+44 7700 900{rng.randrange(1000):03d}"
        if n not in used:
            used.add(n); return n


log = []
for i in sorted(change):
    p = parse(rows[i]["messages"][0]["content"])
    german = bool(DE.search(" ".join(p["history"] + [p["body"]])))
    new = fresh(german)
    log.append({"row": i, "old_sender": p["sender"], "new_sender_kind": "+49 15x" if german else "+44 7700 900xxx"})
    rows[i]["messages"][0]["content"] = user_turn(p["app"], new, p["history"], p["body"])
    if not (rows[i]["messages"][0]["content"].split("\n")[2] == HEADER):
        raise RuntimeError("rewritten user turn lost the history header")

shutil.copy(P, P.with_suffix(".before_role_fix.jsonl"))
P.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
after = sum(1 for r in rows if parse(r["messages"][0]["content"])["sender"].strip().lower() in ROLES and r["messages"][1]["content"] == "impersonation")
role_all = sum(1 for r in rows if parse(r["messages"][0]["content"])["sender"].strip().lower() in ROLES)
print(json.dumps({"role_sender_impersonation_before": len(role_imp), "new_number_claims": len(newnum), "changed": len(change),
                  "role_sender_impersonation_after": after, "role_sender_rows_after": role_all, "changes": log}, ensure_ascii=False, indent=1))
