# Size sweep: is bigger better? (Qwen3-0.6B vs Qwen3-1.7B at 2 / 4 / 6 epochs)

Overnight experiment, Sunday 02:26-05:01. Same cleaned dataset v1 (2364 train rows), same distil config and job description.
Only `base.student_model_name` and `tuning.num_train_epochs` change. The 4-epoch rows are the Saturday models (v1 ships in the app).
Every model: LoRA merged with its OWN base (adapter base checked), Q8_0, prompt parity 324/324 (local_test) and 100/100 (fresh_check_v3),
replayed with the app's settings (GBNF label grammar, greedy, n_ctx 512, llama-server on the Mac).
Policy: the exact shipping policy (safety rule + policy B + confidence gate 6d + SAFE contact rule), original sender numbers.
Sets: local_test v2 (324 rows, never uploaded; 180 real normals, 32 real old UK spam, 41 written scams, 9 escalation threads) and
the blind fresh_check_v3 (100 unused real normals). Counts, never percentages. Table: `python -I ml/size_sweep.py <gate dumps>`.

| Model | Epochs | local_test real normals flagged / loud (of 180) | fresh_check_v3 real normals flagged / loud (of 100) | Real old spam loud (of 32) | Written scams loud (of 41) | Escalation threads final step loud (of 9) | Exact label (of 324) | Mac ms/msg (median) |
|---|---|---|---|---|---|---|---|---|
| Qwen3-0.6B | 2 | 48 / 10 | 28 / 7 | 32 | 40 | 9 | 242 | 121 |
| Qwen3-0.6B (v1, ships) | 4 | 37 / 5 | 24 / 5 | 32 | 40 | 9 | 265 | 136 |
| Qwen3-0.6B | 6 | 36 / 11 | 28 / 8 | 32 | 41 | 9 | 269 | 123 |
| Qwen3-1.7B | 2 | 48 / 12 | 29 / 11 | 32 | 38 | 8 | 231 | 304 |
| Qwen3-1.7B | 4 | 34 / 8 | 19 / 10 | 32 | 40 | 8 | 266 | 327 |
| Qwen3-1.7B | 6 | 48 / 15 | 30 / 12 | 32 | 40 | 9 | 241 | 313 |

Noise: a same-config retrain moved 1 real-text false alarm (11 labels changed, both directions; Friday PoC). One run per cell here,
so a gap under 3 is a tie.

What the data says:
- **Loud false alarms on real normal texts (the alarm that interrupts you): 1.7B is worse at every epoch count.**
  Both sets together, 0.6B vs 1.7B: 2 epochs 17 vs 23, 4 epochs 10 vs 18, 6 epochs 19 vs 27.
  The shipped 0.6B at 4 epochs has the fewest loud false alarms of all six models on both sets.
- Total flagged (quiet + loud) is mixed: 1.7B at 4 epochs flags fewer on fresh_check_v3 (19 vs 24), tied on local_test (34 vs 37);
  at 2 epochs tied; at 6 epochs 1.7B flags 12 more on local_test.
- Scams: real old spam loud 32/32 everywhere; written scams 40-41/41 except 1.7B at 2 epochs (38). Escalation threads 9/9 for every
  0.6B; the 1.7B misses one at 2 and 4 epochs.
- Epochs: 4 is the best 0.6B setting. 2 epochs is undertrained (48 flagged, 10 loud); 6 epochs gets the best exact label (269) and 41/41
  written scams but doubles loud false alarms (11 vs 5 on local_test).
- Speed: 1.7B takes about 2.4x longer per message on the Mac (304-327 ms vs 121-136 ms); Q8_0 file 1834 MB vs 639 MB.
- Policy note: the Saturday decision (challenger-1.7b-decision.md: flagged 52 vs 48) used the decision-time policy; these numbers use
  the shipping policy, so the 4-epoch rows differ.

Not run: learning-rate variants. `tuning.learning_rate` IS settable (distil default 5e-5, with `learning_rate_scheduler` linear and
`warmup_ratio` 0.05); not swept, as agreed.

Cost: distil dry-run prices $0.10 (1.7B, 2 ep) + $0.28 (1.7B, 6 ep, approved separately) + $0.04 (0.6B, 2 ep) + $0.12 (0.6B, 6 ep) = $0.54.
distil refused parallel jobs on this account ("already running as many jobs as it can at once"), so they ran one at a time.

**Pitch sentence:** "Trained on the same data for 2, 4 and 6 epochs, the 3x larger Qwen3-1.7B raised more loud false alarms than our 0.6B every time (18 vs 10 at 4 epochs) and ran 2.4x slower, so we ship the small one."
