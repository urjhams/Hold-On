# Security retrain: Qwen3-0.6B on the security-fixed training set (v1s)

Why: Aikido flagged the training pipeline (ml/cleanup.py: no input provenance, repaired seed clones, raw identifiers
in uploadable text). The fixed cleanup rebuilt the v1 set from the same generated runs (data/private/full-1 + susp-1):
same 2364 rows per label, 172 rows de-identified (170 phone numbers, 4 IBANs, 2 emails -> fictional values of the same
shape), 3 seed near-duplicates removed, 6 sender values that v1 kept now replaced. Same config, same job description,
same student (Qwen3-0.6B, 4 epochs). One distil training ($0.08 dry-run).

## Rule, written BEFORE the result (11:00, model still training)

Shipping policy (safety rule + policy B + confidence gate + SAFE contact rule + the PR #7 rule), original sender
numbers, local_test v2 and fresh_check_v3. Retrain noise: a same-config retrain moved 1 real-text false alarm, so a
gap under 3 is a tie. v1s REPLACES v1 in the app only if ALL hold:
1. prompt parity 324/324 and 100/100;
2. real normals flagged: v1s <= v1 + 2 on local_test v2 AND on fresh_check_v3;
3. real normals LOUD: v1s <= v1 + 1 on both sets;
4. loud scams (real old spam + written): v1s >= v1 - 1;
5. escalation threads final step loud: 9 of 9;
6. contact-sender real normals flagged: v1s <= v1 + 2 on both sets.
Otherwise the app keeps v1 and this file records the result. Either way the numbers below are reported as they come.
(11:15, before the result: Quân decided the retrain is evidence only. The app keeps v1 either way, so no headline number,
Gemini comparison or phone measurement has to be redone before the deadline.)

## Result

merge_convert.py verified every pinned input (7 base-model files, 149 converter files, 10 quantizer files) and recorded
the model.tar SHA-256. Prompt parity 324/324 (local_test v2) and 100/100 (fresh_check_v3).

| Model | local_test real normals flagged / loud (of 180) | fresh_check_v3 flagged / loud (of 100) | contact normals flagged / loud, local_test (of 120) | contact normals flagged / loud, fresh (of 66) | real old spam loud (of 32) | written scams loud (of 41) | escalation threads (of 9) | exact label (of 324) | Mac ms/msg |
|---|---|---|---|---|---|---|---|---|---|
| v1 (ships) | 39 / 5 | 24 / 5 | 4 / 3 | 5 / 5 | 32 | 40 | 9 | 265 | 136 |
| v1s (security retrain) | 41 / 4 | 25 / 6 | 3 / 1 | 5 / 5 | 32 | 40 | 9 | 260 | 128 |

Rule check: 1 pass; 2 pass (41 vs 39, 25 vs 24); 3 pass (4 vs 5, 6 vs 5); 4 pass (72 vs 72); 5 pass (9 of 9); 6 pass
(3 vs 4, 5 vs 5). **Verdict: tie with v1** (every gap under 3). The security-fixed pipeline trains a model as good as v1;
the app keeps v1 (decided before the result).

