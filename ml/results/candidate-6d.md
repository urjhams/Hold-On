# Section 6d candidate rule (SAFE variant), policy replay on existing v1 result files

Rule (CLAUDE.md v9.2 section 6d): saved contact + model trusted -> scam labels (impersonation / phishing / money_bait) stay
LOUD; only a `suspicious` label needs a deterministic signal (money, gift card, code, personal data, callback number,
"new number", risky link) to post its quiet note. Code: AlertPolicy.level(contactNeedsSignal:), Swift and ml/signals.py.
Baseline = shipping policy WITH the confidence gate. Columns: baseline | baseline + candidate. Counts only. ml/gate_report.py --candidate.

Sender forms: "numbers" (original fictional numbers), "No Name" (what the iOS 27 trigger passes), "stand-in" (what the app's
model sees today: "No Name" replaced by "+44 7700 900000" in the prompt; signals still see an unknown sender) = SHIPPING form.

Pre-registered check: accept only if on BOTH local_test v2 and fresh_check_v3, every sender form, contact-sender normals
flagged drop, loud scams stay EXACTLY equal, escalation threads stay 9/9.

min_share=0.6 candidate=True

## local_test v2 / numbers (v1)
| real normals flagged | 48 of 180 | 37 of 180 |
| ... contact sender flagged | 14 of 120 | 3 of 120 |
| ... unknown sender flagged | 34 of 60 | 34 of 60 |
| real normals loud | 5 of 180 | 5 of 180 |
| loud scams (real + written) | 72 of 73 | 72 of 73 |
| scams flagged at all (real + written) | 73 of 73 | 73 of 73 |
| escalation threads final step loud | 9 of 9 | 9 of 9 |
| harmless threads never flagged | 7 of 10 | 9 of 10 |
| rows untrusted | 15 of 324 | 15 of 324 |
| scam rows untrusted | 0 of 73 | 0 of 73 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []

## local_test v2 / No Name (v1)
| real normals flagged | 32 of 180 | 21 of 180 |
| ... contact sender flagged | 14 of 120 | 3 of 120 |
| ... unknown sender flagged | 18 of 60 | 18 of 60 |
| real normals loud | 5 of 180 | 5 of 180 |
| loud scams (real + written) | 70 of 73 | 70 of 73 |
| scams flagged at all (real + written) | 70 of 73 | 70 of 73 |
| escalation threads final step loud | 9 of 9 | 9 of 9 |
| harmless threads never flagged | 8 of 10 | 10 of 10 |
| rows untrusted | 15 of 324 | 15 of 324 |
| scam rows untrusted | 0 of 73 | 0 of 73 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []

## local_test v2 / stand-in (v1)
| real normals flagged | 43 of 180 | 32 of 180 |
| ... contact sender flagged | 14 of 120 | 3 of 120 |
| ... unknown sender flagged | 29 of 60 | 29 of 60 |
| real normals loud | 5 of 180 | 5 of 180 |
| loud scams (real + written) | 72 of 73 | 72 of 73 |
| scams flagged at all (real + written) | 73 of 73 | 73 of 73 |
| escalation threads final step loud | 9 of 9 | 9 of 9 |
| harmless threads never flagged | 8 of 10 | 10 of 10 |
| rows untrusted | 15 of 324 | 15 of 324 |
| scam rows untrusted | 0 of 73 | 0 of 73 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []

## fresh_check_v3 / numbers (v1)
| real normals flagged | 34 of 100 | 24 of 100 |
| ... contact sender flagged | 15 of 66 | 5 of 66 |
| ... unknown sender flagged | 19 of 34 | 19 of 34 |
| real normals loud | 5 of 100 | 5 of 100 |
| rows untrusted | 4 of 100 | 4 of 100 |
| scam rows untrusted | 0 of 0 | 0 of 0 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []

## fresh_check_v3 / stand-in (v1)
| real normals flagged | 32 of 100 | 22 of 100 |
| ... contact sender flagged | 15 of 66 | 5 of 66 |
| ... unknown sender flagged | 17 of 34 | 17 of 34 |
| real normals loud | 5 of 100 | 5 of 100 |
| rows untrusted | 4 of 100 | 4 of 100 |
| scam rows untrusted | 0 of 0 | 0 of 0 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []

## fresh_check_v3 / No Name (v1)
| real normals flagged | 26 of 100 | 16 of 100 |
| ... contact sender flagged | 15 of 66 | 5 of 66 |
| ... unknown sender flagged | 11 of 34 | 11 of 34 |
| real normals loud | 5 of 100 | 5 of 100 |
| rows untrusted | 4 of 100 | 4 of 100 |
| scam rows untrusted | 0 of 0 | 0 of 0 |
untrusted scam rows, level before->after: {}
LOUD SCAMS LOST: 0 []
| Check | local_test numbers | local_test No Name | local_test stand-in | fresh numbers | fresh No Name | fresh stand-in |
|---|---|---|---|---|---|---|
| contact-sender normals flagged drop | 14 -> 3 | 14 -> 3 | 14 -> 3 | 15 -> 5 | 15 -> 5 | 15 -> 5 |
| loud scams exactly equal | 72 = 72 | 70 = 70 | 72 = 72 | no scams | no scams | no scams |
| escalation threads 9/9 | 9/9 | 9/9 | 9/9 | n/a | n/a | n/a |

**Verdict: PASS on every set and form; rule stays ON** (CheckMessageIntent.contactNeedsSignal = true).
Scams flagged at all unchanged. Caveat: few test scams come from a saved-contact sender; the SAFE variant cannot lose a loud
alert by construction (scam labels untouched).
