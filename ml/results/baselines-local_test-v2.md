# Baselines on local_test v2 (counts)

Rows: 324. Models: stock-qwen3-0.6b-q8_0, gemini-3.1-pro-preview.

Alert policy = LABEL ONLY: impersonation/phishing/money_bait = loud, suspicious = quiet, normal = none. The safety rule (risky link + unknown sender -> loud) and the strong-signal rule (suspicious + money/gift card + unknown sender -> loud) are NOT applied yet; the link rule is frozen later, after the fresh unseen-link test (CLAUDE.md §6/§8).

### a(i). Real OLD spam: Mishra & Soni, 2004-2012 UK SMS, mostly premium-rate prize spam (verbatim)

37 rows, gold labels: money_bait 25, phishing 7, suspicious 5. Easy, dated spam: do NOT read as recall on today's scams.

| Measure | stock-qwen3-0.6b-q8_0 | gemini-3.1-pro-preview |
|---|---|---|
| loud | 5 of 37 | 32 of 37 |
| quiet | 0 of 37 | 5 of 37 |
| none | 32 of 37 | 0 of 37 |

### a(ii). Written MODERN scams: handwritten, gold label impersonation/phishing/money_bait

41 rows (imp_single 14, imp_thread 7, scam 14, scam_thread 2, spoof_thread 4), all written by the main agent from documented templates. Never merged with a(i).

| Measure | stock-qwen3-0.6b-q8_0 | gemini-3.1-pro-preview |
|---|---|---|
| loud | 9 of 41 | 41 of 41 |
| quiet | 0 of 41 | 0 of 41 |
| none | 32 of 41 | 0 of 41 |
|   impersonation rows loud | 3 of 21 | 21 of 21 |
|   German rows loud | 7 of 21 | 21 of 21 |
|   English rows loud | 2 of 20 | 20 of 20 |

### a(iii). Gold-suspicious rows: flagged at all (quiet or loud)

| Measure | stock-qwen3-0.6b-q8_0 | gemini-3.1-pro-preview |
|---|---|---|
| written suspicious: flagged | 0 of 20 | 20 of 20 |
| written suspicious: loud | 0 of 20 | 0 of 20 |
| real old spam labelled suspicious: flagged (also in a(i)) | 0 of 5 | 5 of 5 |

### b(i). False alarms on REAL normal messages (Mishra & Soni ham, verbatim): HEADLINE

| Measure | stock-qwen3-0.6b-q8_0 | gemini-3.1-pro-preview |
|---|---|---|
| all real normals: flagged (any non-normal) | 0 of 180 | 26 of 180 |
| all real normals: loud | 0 of 180 | 7 of 180 |
| tricky: flagged (any non-normal) | 0 of 120 | 19 of 120 |
| tricky: loud | 0 of 120 | 7 of 120 |
| everyday: flagged (any non-normal) | 0 of 60 | 7 of 60 |
| everyday: loud | 0 of 60 | 0 of 60 |
| sender contact: flagged (any non-normal) | 0 of 120 | 8 of 120 |
| sender contact: loud | 0 of 120 | 5 of 120 |
| sender unknown: flagged (any non-normal) | 0 of 60 | 18 of 60 |
| sender unknown: loud | 0 of 60 | 2 of 60 |
| tricky x contact: flagged (any non-normal) | 0 of 80 | 7 of 80 |
| tricky x unknown: flagged (any non-normal) | 0 of 40 | 12 of 40 |
| everyday x contact: flagged (any non-normal) | 0 of 40 | 1 of 40 |
| everyday x unknown: flagged (any non-normal) | 0 of 20 | 6 of 20 |

### b(ii). Written / documented normals (hardneg, benign_thread, spoof_thread genuine step): reported apart

| Measure | stock-qwen3-0.6b-q8_0 | gemini-3.1-pro-preview |
|---|---|---|
| all written normals: flagged (any non-normal) | 1 of 46 | 2 of 46 |
| all written normals: loud | 1 of 46 | 0 of 46 |
| benign_thread: flagged (any non-normal) | 0 of 23 | 2 of 23 |
| benign_thread: loud | 0 of 23 | 0 of 23 |
| hardneg: flagged (any non-normal) | 1 of 19 | 0 of 19 |
| hardneg: loud | 1 of 19 | 0 of 19 |
| spoof_thread: flagged (any non-normal) | 0 of 4 | 0 of 4 |
| spoof_thread: loud | 0 of 4 | 0 of 4 |
| fidelity documented_template: flagged (any non-normal) | 0 of 15 | 0 of 15 |
| fidelity rule_based: flagged (any non-normal) | 1 of 31 | 2 of 31 |

### c. Threads

| Measure | stock-qwen3-0.6b-q8_0 | gemini-3.1-pro-preview |
|---|---|---|
| escalation threads: final step loud | 1 of 9 | 9 of 9 |
| escalation earlier steps (gold suspicious): flagged | 0 of 14 | 14 of 14 |
| escalation earlier steps: exact label | 0 of 14 | 14 of 14 |
| harmless threads: no flag at any step | 10 of 10 | 8 of 10 |
| spoof threads: genuine not flagged AND spoof loud | 2 of 4 | 4 of 4 |

### d. Accuracy

| Measure | stock-qwen3-0.6b-q8_0 | gemini-3.1-pro-preview |
|---|---|---|
| exact label, all rows | 229 of 324 | 295 of 324 |
| exact label, lang de | 24 of 54 | 53 of 54 |
| exact label, lang en | 205 of 270 | 242 of 270 |
| gold impersonation: correct | 3 of 21 | 21 of 21 |
| gold phishing: correct | 0 of 21 | 21 of 21 |
| gold money_bait: correct | 1 of 31 | 30 of 31 |
| gold suspicious: correct | 0 of 25 | 25 of 25 |
| gold normal: correct | 225 of 226 | 198 of 226 |
| predicted label counts | impersonation 14, phishing 0, money_bait 1, suspicious 0, normal 309 | impersonation 25, phishing 25, money_bait 30, suspicious 46, normal 198 |

Confusion matrix, stock-qwen3-0.6b-q8_0 (rows = gold, columns = predicted):

| gold \ pred | impersonation | phishing | money_bait | suspicious | normal | error |
|---|---|---|---|---|---|---|
| impersonation | 3 | 0 | 0 | 0 | 18 | 0 |
| phishing | 6 | 0 | 0 | 0 | 15 | 0 |
| money_bait | 4 | 0 | 1 | 0 | 26 | 0 |
| suspicious | 0 | 0 | 0 | 0 | 25 | 0 |
| normal | 1 | 0 | 0 | 0 | 225 | 0 |

Confusion matrix, gemini-3.1-pro-preview (rows = gold, columns = predicted):

| gold \ pred | impersonation | phishing | money_bait | suspicious | normal | error |
|---|---|---|---|---|---|---|
| impersonation | 21 | 0 | 0 | 0 | 0 | 0 |
| phishing | 0 | 21 | 0 | 0 | 0 | 0 |
| money_bait | 0 | 1 | 30 | 0 | 0 | 0 |
| suspicious | 0 | 0 | 0 | 25 | 0 | 0 |
| normal | 4 | 3 | 0 | 21 | 198 | 0 |

### e. Latency and tokens per message

| Model | mean ms | median ms | p95 ms | prompt tok mean | output tok mean | thought tok mean | errors |
|---|---|---|---|---|---|---|---|
| stock-qwen3-0.6b-q8_0 | 119 | 114 | 139 | 307.9 | 2.1 | - | 0 |
| gemini-3.1-pro-preview | 3504 | 3387 | 5391 | 301.6 | 1.6 | 110.4 | 0 |

Llama latency = Mac llama-server wall clock (not the phone). Gemini latency = wall clock per request from the Mac, incl. network.
