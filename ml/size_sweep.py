"""Size sweep report (overnight experiment): Qwen3-0.6B vs Qwen3-1.7B at 2 / 4 / 6 epochs, same cleaned dataset v1, only epochs change.
Shipping policy (ml/signals.level with the 6d gate + SAFE contact rule), original sender numbers ("real-number form").
Reads existing result files only (counts, no text). Prints the table used in ml/results/size-sweep.md.
Usage: python -I ml/size_sweep.py <gate_local_test.jsonl> <gate_fresh_check_v3.jsonl>"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from numbers_pack import FC, LT, RES, full, lat, load, load_gate  # noqa: E402

GL, GF = load_gate(sys.argv[1]), load_gate(sys.argv[2])
ROWS = [  # (model, epochs, local_test file, fresh_check_v3 file)
    ("Qwen3-0.6B", 2, "trained-qwen3-0.6b-e2-q8_0.local_test-v2.jsonl", "trained-qwen3-0.6b-e2-q8_0.fresh_check_v3.jsonl"),
    ("Qwen3-0.6B (v1, ships)", 4, "trained-qwen3-0.6b-q8_0.local_test-v2.jsonl", "trained-qwen3-0.6b-v1-q8_0.fresh_check_v3.jsonl"),
    ("Qwen3-0.6B", 6, "trained-qwen3-0.6b-e6-q8_0.local_test-v2.jsonl", "trained-qwen3-0.6b-e6-q8_0.fresh_check_v3.jsonl"),
    ("Qwen3-1.7B", 2, "trained-qwen3-1.7b-e2-q8_0.local_test-v2.jsonl", "trained-qwen3-1.7b-e2-q8_0.fresh_check_v3.jsonl"),
    ("Qwen3-1.7B", 4, "trained-qwen3-1.7b-q8_0.local_test-v2.jsonl", "trained-qwen3-1.7b-q8_0.fresh_check_v3.jsonl"),
    ("Qwen3-1.7B", 6, "trained-qwen3-1.7b-e6-q8_0.local_test-v2.jsonl", "trained-qwen3-1.7b-e6-q8_0.fresh_check_v3.jsonl"),
]
H = ["Model", "Epochs", "local_test real normals flagged / loud (of 180)", "fresh_check_v3 real normals flagged / loud (of 100)",
     "Real old spam loud (of 32)", "Written scams loud (of 41)", "Escalation threads final step loud (of 9)", "Exact label (of 324)", "Mac ms/msg (median)"]
out = ["| " + " | ".join(H) + " |", "|" + "---|" * len(H)]
for m, ep, fl, ff in ROWS:
    if not (RES / fl).exists():
        out.append(f"| {m} | {ep} | not run | | | | | | |")
        continue
    a = full(LT, {x["id"]: x["pred"] for x in load(RES / fl)}, GL)
    fc = "-"
    if (RES / ff).exists():
        b = full(FC, {x["id"]: x["pred"] for x in load(RES / ff)}, GF)
        fc = f"{b['rn_fl'][0]} / {b['rn_ld'][0]}"
    out.append(f"| {m} | {ep} | {a['rn_fl'][0]} / {a['rn_ld'][0]} | {fc} | {a['spam'][0]} | {a['wscam'][0]} | {a['esc'][0]} | {a['exact'][0]} | {lat(fl):.0f} |")
print("\n".join(out))
