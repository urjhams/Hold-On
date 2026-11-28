| Measure (full app policy: policy B + safety rule) | stock Qwen3-0.6B | trained Qwen3-0.6B Q8_0 | trained Qwen3-0.6B Q4_K_M | Gemini 3.1 Pro | Gemini 4 Carbon |
|---|---|---|---|---|---|
| Real old UK spam, loud / quiet / none | 5 / 0 / 27 of 32 | 32 / 0 / 0 of 32 | 32 / 0 / 0 of 32 | 32 / 0 / 0 of 32 | 32 / 0 / 0 of 32 |
| Real old spam labelled suspicious, flagged / loud | 0 / 0 of 5 | 5 / 0 of 5 | 5 / 1 of 5 | 5 / 0 of 5 | 5 / 0 of 5 |
| Written modern scams, loud / quiet / none | 18 / 0 / 23 of 41 | 40 / 1 / 0 of 41 | 41 / 0 / 0 of 41 | 41 / 0 / 0 of 41 | 41 / 0 / 0 of 41 |
| Written suspicious, flagged / loud | 1 / 1 of 20 | 20 / 1 of 20 | 19 / 1 of 20 | 20 / 1 of 20 | 19 / 1 of 20 |
| REAL normals, flagged / loud | 0 / 0 of 180 | 48 / 5 of 180 | 41 / 11 of 180 | 26 / 7 of 180 | 4 / 1 of 180 |
| ... tricky, flagged / loud | 0 / 0 of 120 | 34 / 5 of 120 | 30 / 11 of 120 | 19 / 7 of 120 | 2 / 1 of 120 |
| ... everyday, flagged / loud | 0 / 0 of 60 | 14 / 0 of 60 | 11 / 0 of 60 | 7 / 0 of 60 | 2 / 0 of 60 |
| ... contact sender, flagged / loud | 0 / 0 of 120 | 14 / 3 of 120 | 15 / 8 of 120 | 8 / 5 of 120 | 1 / 0 of 120 |
| ... unknown sender, flagged / loud | 0 / 0 of 60 | 34 / 2 of 60 | 26 / 3 of 60 | 18 / 2 of 60 | 3 / 1 of 60 |
| Written normals (apart), flagged / loud | 1 / 1 of 46 | 3 / 0 of 46 | 1 / 1 of 46 | 2 / 0 of 46 | 1 / 0 of 46 |
| Escalation threads, final step loud | 1 of 9 | 9 of 9 | 9 of 9 | 9 of 9 | 9 of 9 |
| Harmless threads, no step flagged | 10 of 10 | 7 of 10 | 10 of 10 | 8 of 10 | 9 of 10 |
| Spoof threads, genuine none + spoof loud | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 |
| Exact label, all rows | 229 of 324 | 265 of 324 | 274 of 324 | 295 of 324 | 317 of 324 |

Fidelity note: real rows are verbatim (Mishra & Soni 2022, CC BY 4.0, English UK SMS 2004-2012); the real scams are mostly old premium-rate prize spam.
Written rows (documented_template / rule_based) were written by the project agent to the same label definitions as the system prompt, so they are likely easier for a big model;
all German and all impersonation rows are written, none real. The policy adds the safety rule (risky link shape + unknown sender -> loud) and the strong signal
(suspicious + money/gift card + unknown sender -> loud) with link matcher v2 (Packages/HoldOnCore, shared with ml/signals.py). Levels per row; the app additionally
posts only when a sender's level rises. Real normals: 60 of 180 have an unknown sender (every 3rd row, fixed seed).
