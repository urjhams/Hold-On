# Section 6d confidence gate, measured on existing v1 result files (Mac NaturalLanguage, same logic as ConfidenceGate.swift)

Gate: modelTrusted = false when the text has < 3 words, or NaturalLanguage gives German + English < 0.6 of its hypotheses.
Untrusted contact: no alert unless a deterministic signal fires. Untrusted unknown sender: a scam label is capped to quiet unless
money / gift card backs it; the safety rule still fires. The gate only ever lowers a level. Columns: without gate | with gate.
Every test row of both sets, all three sender forms (numbers, "No Name", stand-in = shipping). Counts only. ml/gate_report.py.

min_share=0.6 candidate=False

## local_test v2 / numbers (v1)
| real normals flagged | 48 of 180 | 48 of 180 |
| ... contact sender flagged | 14 of 120 | 14 of 120 |
| ... unknown sender flagged | 34 of 60 | 34 of 60 |
| real normals loud | 5 of 180 | 5 of 180 |
| loud scams (real + written) | 72 of 73 | 72 of 73 |
| scams flagged at all (real + written) | 73 of 73 | 73 of 73 |
| escalation threads final step loud | 9 of 9 | 9 of 9 |
| harmless threads never flagged | 7 of 10 | 7 of 10 |
| rows untrusted | 0 of 324 | 15 of 324 |
| scam rows untrusted | 0 of 73 | 0 of 73 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []

## local_test v2 / No Name (v1)
| real normals flagged | 32 of 180 | 32 of 180 |
| ... contact sender flagged | 14 of 120 | 14 of 120 |
| ... unknown sender flagged | 18 of 60 | 18 of 60 |
| real normals loud | 5 of 180 | 5 of 180 |
| loud scams (real + written) | 70 of 73 | 70 of 73 |
| scams flagged at all (real + written) | 70 of 73 | 70 of 73 |
| escalation threads final step loud | 9 of 9 | 9 of 9 |
| harmless threads never flagged | 8 of 10 | 8 of 10 |
| rows untrusted | 0 of 324 | 15 of 324 |
| scam rows untrusted | 0 of 73 | 0 of 73 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []

## local_test v2 / stand-in (v1)
| real normals flagged | 43 of 180 | 43 of 180 |
| ... contact sender flagged | 14 of 120 | 14 of 120 |
| ... unknown sender flagged | 29 of 60 | 29 of 60 |
| real normals loud | 5 of 180 | 5 of 180 |
| loud scams (real + written) | 72 of 73 | 72 of 73 |
| scams flagged at all (real + written) | 73 of 73 | 73 of 73 |
| escalation threads final step loud | 9 of 9 | 9 of 9 |
| harmless threads never flagged | 8 of 10 | 8 of 10 |
| rows untrusted | 0 of 324 | 15 of 324 |
| scam rows untrusted | 0 of 73 | 0 of 73 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []

## fresh_check_v3 / numbers (v1)
| real normals flagged | 35 of 100 | 34 of 100 |
| ... contact sender flagged | 16 of 66 | 15 of 66 |
| ... unknown sender flagged | 19 of 34 | 19 of 34 |
| real normals loud | 5 of 100 | 5 of 100 |
| rows untrusted | 0 of 100 | 4 of 100 |
| scam rows untrusted | 0 of 0 | 0 of 0 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []

## fresh_check_v3 / stand-in (v1)
| real normals flagged | 33 of 100 | 32 of 100 |
| ... contact sender flagged | 16 of 66 | 15 of 66 |
| ... unknown sender flagged | 17 of 34 | 17 of 34 |
| real normals loud | 5 of 100 | 5 of 100 |
| rows untrusted | 0 of 100 | 4 of 100 |
| scam rows untrusted | 0 of 0 | 0 of 0 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []

## fresh_check_v3 / No Name (v1)
| real normals flagged | 27 of 100 | 26 of 100 |
| ... contact sender flagged | 16 of 66 | 15 of 66 |
| ... unknown sender flagged | 11 of 34 | 11 of 34 |
| real normals loud | 5 of 100 | 5 of 100 |
| rows untrusted | 0 of 100 | 4 of 100 |
| scam rows untrusted | 0 of 0 | 0 of 0 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []
**Result:** 0 of 73 scam rows become untrusted on every form, so 0 loud scams are lost (0 turned quiet, 0 silent). Untrusted
rows: 15 of 324 on local_test, 4 of 100 on fresh_check_v3, all normals. Threshold 0.6 kept: no looser threshold needed.
