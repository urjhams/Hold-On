# Data v2 decision: trained Qwen3-0.6B v2 vs v1 (Q8_0, full app policy)

Counts only, no message text. Sets: local_test v2 (324 rows, never uploaded) and the blind fresh_check_v3 (100 unused real
normals, built before any model saw it). Each set in two sender forms: the original fictional numbers, and "No Name" (every
Messages row from an unknown phone number gets the literal sender "No Name", which the iOS 27 trigger passes; ids unchanged).

| Measure | local_test v2 / numbers: v1 | v2 | local_test v2 / No Name: v1 | v2 | fresh_check_v3 / numbers: v1 | v2 | fresh_check_v3 / No Name: v1 | v2 |
|---|---|---|---|---|---|---|---|---|
| real normals flagged | 48 of 180 | 42 of 180 | 32 of 180 | 42 of 180 | 35 of 100 | 32 of 100 | 27 of 100 | 29 of 100 |
| real normals loud | 5 of 180 | 10 of 180 | 5 of 180 | 10 of 180 | 5 of 100 | 5 of 100 | 5 of 100 | 5 of 100 |
| ... tricky flagged | 34 of 120 | 33 of 120 | 23 of 120 | 33 of 120 | 22 of 67 | 22 of 67 | 18 of 67 | 20 of 67 |
| ... everyday flagged | 14 of 60 | 9 of 60 | 9 of 60 | 9 of 60 | 13 of 33 | 10 of 33 | 9 of 33 | 9 of 33 |
| ... contact sender flagged | 14 of 120 | 23 of 120 | 14 of 120 | 23 of 120 | 16 of 66 | 17 of 66 | 16 of 66 | 17 of 66 |
| ... unknown sender flagged | 34 of 60 | 19 of 60 | 18 of 60 | 19 of 60 | 19 of 34 | 15 of 34 | 11 of 34 | 12 of 34 |
| ... unknown sender loud | 2 of 60 | 3 of 60 | 2 of 60 | 3 of 60 | 0 of 34 | 0 of 34 | 0 of 34 | 0 of 34 |
| loud scams (real + written) | 72 of 73 | 71 of 73 | 70 of 73 | 71 of 73 | - | - | - | - |
| ... real old spam loud | 32 of 32 | 31 of 32 | 31 of 32 | 31 of 32 | - | - | - | - |
| ... written scams loud | 40 of 41 | 40 of 41 | 39 of 41 | 40 of 41 | - | - | - | - |
| escalation threads final step loud | 9 of 9 | 9 of 9 | 9 of 9 | 9 of 9 | - | - | - | - |
| harmless threads never flagged | 7 of 10 | 10 of 10 | 8 of 10 | 10 of 10 | - | - | - | - |
| rule-written normals flagged | 3 of 46 | 1 of 46 | 2 of 46 | 1 of 46 | - | - | - | - |
| exact label | 265 of 324 | 273 of 324 | 278 of 324 | 273 of 324 | 65 of 100 | 68 of 100 | 73 of 100 | 71 of 100 |

## Rule (fixed in advance) and checks

v2 replaces v1 only if every check passes on BOTH sender forms; otherwise v1 stays.

| Form | Check | v1 | v2 | Pass |
|---|---|---|---|---|
| numbers | (1) local_test v2: real normals flagged, v2 <= v1 - 3 | 48 | 42 | PASS |
| numbers | (6) local_test v2: real normals from contact senders flagged, v2 <= v1 + 2 | 14 | 23 | FAIL |
| numbers | (1) fresh_check_v3: real normals flagged, v2 <= v1 - 3 | 35 | 32 | PASS |
| numbers | (6) fresh_check_v3: real normals from contact senders flagged, v2 <= v1 + 2 | 16 | 17 | PASS |
| numbers | (2) local_test v2: loud scams, v2 >= v1 - 1 | 72 | 71 | PASS |
| numbers | (3) local_test v2: escalation threads final step loud, v2 = 9/9 | 9 | 9 | PASS |
| numbers | (4) local_test v2: rule-written normals flagged, v2 <= v1 + 1 | 3 | 1 | PASS |
| numbers | (5) local_test v2: harmless threads never flagged, v2 >= v1 | 7 | 10 | PASS |
| No Name | (1) local_test v2: real normals flagged, v2 <= v1 - 3 | 32 | 42 | FAIL |
| No Name | (6) local_test v2: real normals from contact senders flagged, v2 <= v1 + 2 | 14 | 23 | FAIL |
| No Name | (1) fresh_check_v3: real normals flagged, v2 <= v1 - 3 | 27 | 29 | FAIL |
| No Name | (6) fresh_check_v3: real normals from contact senders flagged, v2 <= v1 + 2 | 16 | 17 | PASS |
| No Name | (2) local_test v2: loud scams, v2 >= v1 - 1 | 70 | 71 | PASS |
| No Name | (3) local_test v2: escalation threads final step loud, v2 = 9/9 | 9 | 9 | PASS |
| No Name | (4) local_test v2: rule-written normals flagged, v2 <= v1 + 1 | 2 | 1 | PASS |
| No Name | (5) local_test v2: harmless threads never flagged, v2 >= v1 | 8 | 10 | PASS |

**Verdict: keep v1** (12 of 16 checks pass).
