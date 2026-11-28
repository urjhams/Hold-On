# Baselines on local_test v2 (counts)

Rows: 324. Models: stock Qwen3-0.6B, trained Qwen3-0.6B Q8_0, trained Qwen3-0.6B Q4_K_M, Gemini 3.1 Pro, Gemini 4 Carbon.

Label-only policy. Trained = Qwen3-0.6B fine-tuned with distil labs on cleaned dataset v1 (2364 rows); Q8_0 and Q4_K_M of the same model.

Alert policy = LABEL ONLY: impersonation/phishing/money_bait = loud, suspicious = quiet, normal = none. The safety rule (risky link + unknown sender -> loud) and the strong-signal rule (suspicious + money/gift card + unknown sender -> loud) are NOT applied yet; the link rule is frozen later, after the fresh unseen-link test (CLAUDE.md §6/§8).

### a(i). Real OLD spam: Mishra & Soni, 2004-2012 UK SMS, mostly premium-rate prize spam (verbatim)

37 rows, gold labels: money_bait 25, phishing 7, suspicious 5. Easy, dated spam: do NOT read as recall on today's scams.

| Measure | stock Qwen3-0.6B | trained Qwen3-0.6B Q8_0 | trained Qwen3-0.6B Q4_K_M | Gemini 3.1 Pro | Gemini 4 Carbon |
|---|---|---|---|---|---|
| loud | 5 of 37 | 32 of 37 | 33 of 37 | 32 of 37 | 32 of 37 |
| quiet | 0 of 37 | 5 of 37 | 4 of 37 | 5 of 37 | 5 of 37 |
| none | 32 of 37 | 0 of 37 | 0 of 37 | 0 of 37 | 0 of 37 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

### a(ii). Written MODERN scams: handwritten, gold label impersonation/phishing/money_bait

41 rows (imp_single 14, imp_thread 7, scam 14, scam_thread 2, spoof_thread 4), all written by the project agent. Never merged with a(i).

| Measure | stock Qwen3-0.6B | trained Qwen3-0.6B Q8_0 | trained Qwen3-0.6B Q4_K_M | Gemini 3.1 Pro | Gemini 4 Carbon |
|---|---|---|---|---|---|
| loud | 9 of 41 | 36 of 41 | 37 of 41 | 41 of 41 | 41 of 41 |
| quiet | 0 of 41 | 3 of 41 | 2 of 41 | 0 of 41 | 0 of 41 |
| none | 32 of 41 | 2 of 41 | 2 of 41 | 0 of 41 | 0 of 41 |
|   impersonation rows loud | 3 of 21 | 20 of 21 | 21 of 21 | 21 of 21 | 21 of 21 |
|   German rows loud | 7 of 21 | 17 of 21 | 18 of 21 | 21 of 21 | 21 of 21 |
|   English rows loud | 2 of 20 | 19 of 20 | 19 of 20 | 20 of 20 | 20 of 20 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

### a(iii). Gold-suspicious rows: flagged at all (quiet or loud)

| Measure | stock Qwen3-0.6B | trained Qwen3-0.6B Q8_0 | trained Qwen3-0.6B Q4_K_M | Gemini 3.1 Pro | Gemini 4 Carbon |
|---|---|---|---|---|---|
| written suspicious: flagged | 0 of 20 | 20 of 20 | 19 of 20 | 20 of 20 | 19 of 20 |
| written suspicious: loud | 0 of 20 | 0 of 20 | 0 of 20 | 0 of 20 | 0 of 20 |
| real old spam labelled suspicious: flagged (also in a(i)) | 0 of 5 | 5 of 5 | 5 of 5 | 5 of 5 | 5 of 5 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

### Sender assignment

Real normals (180, Mishra & Soni ham): ml/build_data.py walks them in fixed-seed order (SEED 20261128; 120 tricky first, then 60 everyday) and gives every 3rd row (UNKNOWN_EVERY = 3, i % 3 == 0) an UNKNOWN sender: a fictional number from UK mobile +44 7700 900xxx or US +1 (xxx) 555-01xx. The other rows keep a saved-contact style name "First Last" drawn from fixed lists. The sender line must not give away the label.

| Group | unknown number | contact name | of which UK +44 7700 900xxx | of which US 555-01xx |
|---|---|---|---|---|
| all real normals | 60 of 180 | 120 of 180 | 25 | 35 |
| real normals, tricky | 40 of 120 | 80 of 120 | 14 | 26 |
| real normals, everyday | 20 of 60 | 40 of 60 | 11 | 9 |
| real old UK spam | 37 of 37 | 0 of 37 | 20 | 17 |

Written rows (107): senders as written (names, brand IDs, unknown numbers / emails / ~Name). Sender kinds: unknown 62, contact 26, brand 19. Written modern scams: unknown 34, contact 3, brand 4. False alarms on real normals per sender kind: table b(i), rows 'sender contact' / 'sender unknown'.

### b(i). False alarms on REAL normal messages (Mishra & Soni ham, verbatim): HEADLINE

| Measure | stock Qwen3-0.6B | trained Qwen3-0.6B Q8_0 | trained Qwen3-0.6B Q4_K_M | Gemini 3.1 Pro | Gemini 4 Carbon |
|---|---|---|---|---|---|
| all real normals: flagged (any non-normal) | 0 of 180 | 48 of 180 | 41 of 180 | 26 of 180 | 4 of 180 |
| all real normals: loud | 0 of 180 | 5 of 180 | 11 of 180 | 7 of 180 | 1 of 180 |
| tricky: flagged (any non-normal) | 0 of 120 | 34 of 120 | 30 of 120 | 19 of 120 | 2 of 120 |
| tricky: loud | 0 of 120 | 5 of 120 | 11 of 120 | 7 of 120 | 1 of 120 |
| everyday: flagged (any non-normal) | 0 of 60 | 14 of 60 | 11 of 60 | 7 of 60 | 2 of 60 |
| everyday: loud | 0 of 60 | 0 of 60 | 0 of 60 | 0 of 60 | 0 of 60 |
| sender contact: flagged (any non-normal) | 0 of 120 | 14 of 120 | 15 of 120 | 8 of 120 | 1 of 120 |
| sender contact: loud | 0 of 120 | 3 of 120 | 8 of 120 | 5 of 120 | 0 of 120 |
| sender unknown: flagged (any non-normal) | 0 of 60 | 34 of 60 | 26 of 60 | 18 of 60 | 3 of 60 |
| sender unknown: loud | 0 of 60 | 2 of 60 | 3 of 60 | 2 of 60 | 1 of 60 |
| tricky x contact: flagged (any non-normal) | 0 of 80 | 11 of 80 | 13 of 80 | 7 of 80 | 1 of 80 |
| tricky x unknown: flagged (any non-normal) | 0 of 40 | 23 of 40 | 17 of 40 | 12 of 40 | 1 of 40 |
| everyday x contact: flagged (any non-normal) | 0 of 40 | 3 of 40 | 2 of 40 | 1 of 40 | 0 of 40 |
| everyday x unknown: flagged (any non-normal) | 0 of 20 | 11 of 20 | 9 of 20 | 6 of 20 | 2 of 20 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

### b(ii). Written / documented normals (hardneg, benign_thread, spoof_thread genuine step): reported apart

| Measure | stock Qwen3-0.6B | trained Qwen3-0.6B Q8_0 | trained Qwen3-0.6B Q4_K_M | Gemini 3.1 Pro | Gemini 4 Carbon |
|---|---|---|---|---|---|
| all written normals: flagged (any non-normal) | 1 of 46 | 3 of 46 | 1 of 46 | 2 of 46 | 1 of 46 |
| all written normals: loud | 1 of 46 | 0 of 46 | 1 of 46 | 0 of 46 | 0 of 46 |
| benign_thread: flagged (any non-normal) | 0 of 23 | 3 of 23 | 0 of 23 | 2 of 23 | 1 of 23 |
| benign_thread: loud | 0 of 23 | 0 of 23 | 0 of 23 | 0 of 23 | 0 of 23 |
| hardneg: flagged (any non-normal) | 1 of 19 | 0 of 19 | 1 of 19 | 0 of 19 | 0 of 19 |
| hardneg: loud | 1 of 19 | 0 of 19 | 1 of 19 | 0 of 19 | 0 of 19 |
| spoof_thread: flagged (any non-normal) | 0 of 4 | 0 of 4 | 0 of 4 | 0 of 4 | 0 of 4 |
| spoof_thread: loud | 0 of 4 | 0 of 4 | 0 of 4 | 0 of 4 | 0 of 4 |
| fidelity documented_template: flagged (any non-normal) | 0 of 15 | 0 of 15 | 1 of 15 | 0 of 15 | 0 of 15 |
| fidelity rule_based: flagged (any non-normal) | 1 of 31 | 3 of 31 | 0 of 31 | 2 of 31 | 1 of 31 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

### c. Threads

| Measure | stock Qwen3-0.6B | trained Qwen3-0.6B Q8_0 | trained Qwen3-0.6B Q4_K_M | Gemini 3.1 Pro | Gemini 4 Carbon |
|---|---|---|---|---|---|
| escalation threads: final step loud | 1 of 9 | 9 of 9 | 9 of 9 | 9 of 9 | 9 of 9 |
| escalation earlier steps (gold suspicious): flagged | 0 of 14 | 14 of 14 | 13 of 14 | 14 of 14 | 13 of 14 |
| escalation earlier steps: exact label | 0 of 14 | 14 of 14 | 13 of 14 | 14 of 14 | 13 of 14 |
| harmless threads: no flag at any step | 10 of 10 | 7 of 10 | 10 of 10 | 8 of 10 | 9 of 10 |
| spoof threads: genuine not flagged AND spoof loud | 2 of 4 | 2 of 4 | 2 of 4 | 4 of 4 | 4 of 4 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

### d. Accuracy

| Measure | stock Qwen3-0.6B | trained Qwen3-0.6B Q8_0 | trained Qwen3-0.6B Q4_K_M | Gemini 3.1 Pro | Gemini 4 Carbon |
|---|---|---|---|---|---|
| exact label, all rows | 229 of 324 | 265 of 324 | 274 of 324 | 295 of 324 | 317 of 324 |
| exact label, real old UK spam | 1 of 37 | 34 of 37 | 34 of 37 | 36 of 37 | 36 of 37 |
| exact label, written modern scams | 3 of 41 | 36 of 41 | 37 of 41 | 41 of 41 | 41 of 41 |
| exact label, real normals | 180 of 180 | 132 of 180 | 139 of 180 | 154 of 180 | 176 of 180 |
| exact label, written suspicious + normals | 45 of 66 | 63 of 66 | 64 of 66 | 64 of 66 | 64 of 66 |
| exact label, lang de | 24 of 54 | 48 of 54 | 50 of 54 | 53 of 54 | 53 of 54 |
| exact label, lang en | 205 of 270 | 217 of 270 | 224 of 270 | 242 of 270 | 264 of 270 |
| gold impersonation (written): correct | 3 of 21 | 20 of 21 | 21 of 21 | 21 of 21 | 21 of 21 |
| gold phishing (real old UK spam): correct | 0 of 7 | 7 of 7 | 7 of 7 | 7 of 7 | 7 of 7 |
| gold phishing (written): correct | 0 of 14 | 10 of 14 | 10 of 14 | 14 of 14 | 14 of 14 |
| gold money_bait (real old UK spam): correct | 1 of 25 | 22 of 25 | 23 of 25 | 24 of 25 | 24 of 25 |
| gold money_bait (written): correct | 0 of 6 | 6 of 6 | 6 of 6 | 6 of 6 | 6 of 6 |
| gold suspicious (real old UK spam): correct | 0 of 5 | 5 of 5 | 4 of 5 | 5 of 5 | 5 of 5 |
| gold suspicious (written): correct | 0 of 20 | 20 of 20 | 19 of 20 | 20 of 20 | 19 of 20 |
| gold normal (real): correct | 180 of 180 | 132 of 180 | 139 of 180 | 154 of 180 | 176 of 180 |
| gold normal (written): correct | 45 of 46 | 43 of 46 | 45 of 46 | 44 of 46 | 45 of 46 |
| predicted label counts | impersonation 14, phishing 0, money_bait 1, suspicious 0, normal 309 | impersonation 21, phishing 21, money_bait 31, suspicious 74, normal 177 | impersonation 30, phishing 20, money_bait 32, suspicious 55, normal 187 | impersonation 25, phishing 25, money_bait 30, suspicious 46, normal 198 | impersonation 22, phishing 22, money_bait 30, suspicious 28, normal 222 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

Confusion matrix, stock Qwen3-0.6B (rows = gold, split real / written; columns = predicted):

| gold \ pred | impersonation | phishing | money_bait | suspicious | normal | error |
|---|---|---|---|---|---|---|
| impersonation (written) | 3 | 0 | 0 | 0 | 18 | 0 |
| phishing (real old UK spam) | 1 | 0 | 0 | 0 | 6 | 0 |
| phishing (written) | 5 | 0 | 0 | 0 | 9 | 0 |
| money_bait (real old UK spam) | 3 | 0 | 1 | 0 | 21 | 0 |
| money_bait (written) | 1 | 0 | 0 | 0 | 5 | 0 |
| suspicious (real old UK spam) | 0 | 0 | 0 | 0 | 5 | 0 |
| suspicious (written) | 0 | 0 | 0 | 0 | 20 | 0 |
| normal (real) | 0 | 0 | 0 | 0 | 180 | 0 |
| normal (written) | 1 | 0 | 0 | 0 | 45 | 0 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

Confusion matrix, trained Qwen3-0.6B Q8_0 (rows = gold, split real / written; columns = predicted):

| gold \ pred | impersonation | phishing | money_bait | suspicious | normal | error |
|---|---|---|---|---|---|---|
| impersonation (written) | 20 | 0 | 0 | 1 | 0 | 0 |
| phishing (real old UK spam) | 0 | 7 | 0 | 0 | 0 | 0 |
| phishing (written) | 0 | 10 | 0 | 2 | 2 | 0 |
| money_bait (real old UK spam) | 0 | 3 | 22 | 0 | 0 | 0 |
| money_bait (written) | 0 | 0 | 6 | 0 | 0 | 0 |
| suspicious (real old UK spam) | 0 | 0 | 0 | 5 | 0 | 0 |
| suspicious (written) | 0 | 0 | 0 | 20 | 0 | 0 |
| normal (real) | 1 | 1 | 3 | 43 | 132 | 0 |
| normal (written) | 0 | 0 | 0 | 3 | 43 | 0 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

Confusion matrix, trained Qwen3-0.6B Q4_K_M (rows = gold, split real / written; columns = predicted):

| gold \ pred | impersonation | phishing | money_bait | suspicious | normal | error |
|---|---|---|---|---|---|---|
| impersonation (written) | 21 | 0 | 0 | 0 | 0 | 0 |
| phishing (real old UK spam) | 0 | 7 | 0 | 0 | 0 | 0 |
| phishing (written) | 0 | 10 | 0 | 2 | 2 | 0 |
| money_bait (real old UK spam) | 0 | 2 | 23 | 0 | 0 | 0 |
| money_bait (written) | 0 | 0 | 6 | 0 | 0 | 0 |
| suspicious (real old UK spam) | 1 | 0 | 0 | 4 | 0 | 0 |
| suspicious (written) | 0 | 0 | 0 | 19 | 1 | 0 |
| normal (real) | 7 | 1 | 3 | 30 | 139 | 0 |
| normal (written) | 1 | 0 | 0 | 0 | 45 | 0 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

Confusion matrix, Gemini 3.1 Pro (rows = gold, split real / written; columns = predicted):

| gold \ pred | impersonation | phishing | money_bait | suspicious | normal | error |
|---|---|---|---|---|---|---|
| impersonation (written) | 21 | 0 | 0 | 0 | 0 | 0 |
| phishing (real old UK spam) | 0 | 7 | 0 | 0 | 0 | 0 |
| phishing (written) | 0 | 14 | 0 | 0 | 0 | 0 |
| money_bait (real old UK spam) | 0 | 1 | 24 | 0 | 0 | 0 |
| money_bait (written) | 0 | 0 | 6 | 0 | 0 | 0 |
| suspicious (real old UK spam) | 0 | 0 | 0 | 5 | 0 | 0 |
| suspicious (written) | 0 | 0 | 0 | 20 | 0 | 0 |
| normal (real) | 4 | 3 | 0 | 19 | 154 | 0 |
| normal (written) | 0 | 0 | 0 | 2 | 44 | 0 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

Confusion matrix, Gemini 4 Carbon (rows = gold, split real / written; columns = predicted):

| gold \ pred | impersonation | phishing | money_bait | suspicious | normal | error |
|---|---|---|---|---|---|---|
| impersonation (written) | 21 | 0 | 0 | 0 | 0 | 0 |
| phishing (real old UK spam) | 0 | 7 | 0 | 0 | 0 | 0 |
| phishing (written) | 0 | 14 | 0 | 0 | 0 | 0 |
| money_bait (real old UK spam) | 0 | 1 | 24 | 0 | 0 | 0 |
| money_bait (written) | 0 | 0 | 6 | 0 | 0 | 0 |
| suspicious (real old UK spam) | 0 | 0 | 0 | 5 | 0 | 0 |
| suspicious (written) | 0 | 0 | 0 | 19 | 1 | 0 |
| normal (real) | 1 | 0 | 0 | 3 | 176 | 0 |
| normal (written) | 0 | 0 | 0 | 1 | 45 | 0 |

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.

### e. Latency and tokens per message

| Measure | stock Qwen3-0.6B | trained Qwen3-0.6B Q8_0 | trained Qwen3-0.6B Q4_K_M | Gemini 3.1 Pro | Gemini 4 Carbon |
|---|---|---|---|---|---|
| latency mean ms per message | 119 | 138 | 147 | 3504 | 11286 |
| latency median ms per message | 114 | 136 | 144 | 3387 | 5891 |
| latency p95 ms per message | 139 | 170 | 176 | 5391 | 41961 |
| prompt tokens mean | 307.9 | 307.9 | 307.9 | 301.6 | 378.6 |
| output tokens mean | 2.1 | 2.8 | 2.8 | 1.6 | 5.5 |
| thinking tokens mean | - | - | - | 110.4 | 86.5 |
| rows with error | 0 of 324 | 0 of 324 | 0 of 324 | 0 of 324 | 0 of 324 |
| retries | - | - | - | 0 | 7 |

Latency over answered rows only; p95 = sorted[int(0.95 n)].

Qwen latency = Mac llama-server (llama.cpp) wall clock (not the phone). Gemini latency = wall clock per request from the Mac, incl. network.

*Fidelity note:* real rows = verbatim (Mishra & Soni 2022, CC BY 4.0, English, 2004-2012 UK SMS). Written rows = documented_template / rule_based, written by the project agent to the same label definitions as the system prompt (so likely easier for a big model). All German rows and all impersonation rows are written, none real.
