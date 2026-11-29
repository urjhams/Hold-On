"""Data v2 step c: relabel the 4 role-sender rows where the grandparent relays a "bank" caller's code or money instruction
(the grandparent is the victim, the sender is not impersonated) from impersonation to phishing. Works on a COPY of
data/private/cleaned-1/train.jsonl (v1 stays untouched). Row indices are file line indices (0-based, the 63 seeds first).
Run: python -I ml/relabel_v2.py"""
import json, os, stat, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data/private/cleaned-1/train.jsonl"
OUT = ROOT / "data/private/v2-work/cleaned-1-relabelled.jsonl"
# read by hand among the 12 kept bare-role impersonation rows (ml/fix_role_senders.py logic)
RELABEL = {615: "Oma: bank called, send money to a safe account",
           980: "Oma: bank man says forward the SMS code",
           1529: "Grandma: bank caller wants the cancel code",
           1666: "Oma: bank wants a code, forward to that number"}
BARE = {"mama", "mom", "mum", "dad", "papa", "oma", "opa", "grandma", "grandpa", "nan", "nana", "granny"}

rows = [json.loads(l) for l in open(SRC)]
log = []
for i, why in RELABEL.items():
    u, a = rows[i]["messages"][0]["content"], rows[i]["messages"][1]
    sender = u.split("\n")[1][8:].strip().lower()
    if not (sender in BARE and a["content"] == "impersonation"):
        raise ValueError((i, sender, a["content"]))
    a["content"] = "phishing"
    log.append({"row": i, "old": "impersonation", "new": "phishing", "why": why})


def safe_write(out: Path, text: str):
    """Aikido: no symlink-following write. Refuse a symlinked output or any symlinked / foreign-owned / group- or
    world-writable directory between ROOT and the output; write a private temp file in the same directory, then
    atomically os.replace it into place (replaces a path entry, never follows a link at the destination)."""
    out = ROOT / out.relative_to(ROOT)          # must lie inside the repo
    d = ROOT
    for part in out.parent.relative_to(ROOT).parts:
        d = d / part
        if d.is_symlink():
            raise SystemExit(f"refusing: symlinked directory {d.relative_to(ROOT)}")
        d.mkdir(mode=0o700, exist_ok=True)
        st = os.lstat(d)
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o022:
            raise SystemExit(f"refusing: {d.relative_to(ROOT)} is not a private directory owned by this user")
    if out.is_symlink() or (out.exists() and not out.is_file()):
        raise SystemExit(f"refusing: {out.relative_to(ROOT)} is a symlink or not a regular file")
    fd, tmp = tempfile.mkstemp(dir=out.parent, prefix=".relabel_v2.", suffix=".tmp")  # O_CREAT|O_EXCL, mode 0600
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.replace(tmp, out)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


safe_write(OUT, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
print(json.dumps(log, ensure_ascii=False, indent=1))
