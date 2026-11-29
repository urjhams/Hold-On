# Evaluation

Back to [README](../README.md).

## Results (counts, our own test set)

All numbers are counts on **local_test v2**: 324 rows, built before any model ran, never uploaded to any service. It includes **180 real normal text messages**: 120 that sound like scams and 60 everyday chats; 120 from saved contacts and 60 from unknown senders.

Every column goes through **the exact policy the app ships**: model label + safety rule + alert policy B + confidence gate + contact rule. The gate verdicts come from Apple's NaturalLanguage framework, run on the Mac with the app's thresholds. The gate marks 15 of 324 rows untrusted, none of them scam rows. Hold On is scored with real sender numbers, as the phone sees them now (the number comes from the notification Title). More tables: [ml/results/numbers-pack.md](../ml/results/numbers-pack.md).

|  | Base Qwen3-0.6B | **Hold On (trained Qwen3-0.6B, on device)** | Gemini 3.1 Pro (cloud) | Gemini 4 Carbon (cloud) |
|---|---|---|---|---|
| Real normal texts flagged (any alert) | 2 of 180 | **39 of 180** | 25 of 180 | 5 of 180 |
| ... from saved contacts | 1 of 120 | **4 of 120** | 6 of 120 | 1 of 120 |
| ... from unknown senders | 1 of 60 | **35 of 60** | 19 of 60 | 4 of 60 |
| Real normal texts, LOUD alert | 0 of 180 | **5 of 180** | 7 of 180 | 1 of 180 |
| Real old UK scam texts, LOUD | 5 of 32 | **32 of 32** | 32 of 32 | 32 of 32 |
| Written modern scams (DE + EN), LOUD | 18 of 41 | **40 of 41** | 41 of 41 | 41 of 41 |
| Escalation threads ("Hallo Mama"), money step LOUD | 1 of 9 | **9 of 9** | 9 of 9 | 9 of 9 |
| Harmless threads, never flagged | 9 of 10 | **8 of 10** | 7 of 10 | 8 of 10 |
| Rule-written normals flagged (reported apart) | 2 of 46 | **2 of 46** | 3 of 46 | 2 of 46 |
| Exact label, all rows (model only, no policy) | 229 of 324 | **265 of 324** | 295 of 324 | 317 of 324 |
| Time per check | 1.3-1.5 s cold on iPhone | **1.29-1.47 s cold, iPhone 16 Plus** | 3.4 s median | 5.9 s median |
| Message data that leaves the phone | 0 bytes | **0 bytes** | every message | every message |

- **Training works.** distil labs' held-out eval went from 8 of 26 (base) to 24 of 26. On real texts the untrained model catches few scams (23 of 73 loud), because it answers "normal" to nearly everything. That is also why it has almost no false alarms (2 of 180, both quiet notes from the deterministic signal rule).
- **Holds up against a big cloud model, offline.** Fewer LOUD false alarms on real texts than Gemini 3.1 Pro (5 vs 7 of 180). The same loud recall on real scam texts (32 of 32) and on escalation threads (9 of 9). Gemini 4 Carbon has far fewer false alarms (5 of 180 flagged), but it needs 5.9 s per message and the message goes to the cloud.
- **Main weakness, stated honestly:** quiet notes on harmless texts from unknown senders (35 of 60, 2 of them loud; saved contacts: 4 of 120). On a second, blind set of 100 unused real texts (fresh_check_v3), Hold On flags 24 of 100 (5 loud; contacts 5 of 66, unknown senders 19 of 34). A data v2 retrain aimed at this weakness was judged by a rule fixed before training. It was rejected: it raised alarms on texts from contacts. v1 ships.
- **Bigger is not better here.** Qwen3-1.7B, same data and config, gave more loud false alarms (8 vs 5 of 180), missed one escalation thread (8 of 9) and was 2.4x slower on the Mac. It flags slightly fewer texts in total (35 vs 39), all quiet notes. It lost the rule fixed in advance at decision time (52 vs 48 flagged).
- **Q8_0, not Q4_K_M.** Q4_K_M flags 36 of 180 but raises LOUD false alarms from 5 to 11. Loud alarms are the ones that interrupt, so Q8_0 stays.
- **Links.** On a fresh set of real phishing links, collected before any link rule was written, the full chain alerts LOUD on 48 of 50 German-brand phishing links and on 10 of 12 recent (2026-02) smishing links. 1 of 20 harmless controls got a loud alert. This set was scored once with the earlier policy and never re-scored (table d in the numbers pack).

**Reference: the policy at decision time** (policy B + safety rule, no gate, no contact rule), real normals flagged / loud: base 0 / 0, Hold On 48 / 5, Gemini 3.1 Pro 26 / 7, Gemini 4 Carbon 4 / 1 of 180. Loud scam counts and escalation threads are the same under both policies.

**Time.** Each incoming message wakes the app and loads the model. On an iPhone 16 Plus, the trigger-to-label time is 1.29-1.47 s (model load ~1.0-1.1 s; peak memory ~215 MB including mapped model pages). In a real SMS test from an unknown number, phone locked, the warning was on the lock screen 1.65 s after the check started. Carrier delivery before the trigger fires is not included. Gemini times include the network round trip.

**Footnote: when iOS hides the number.** If the notification passes "No Name" and no number, the app gives the model the fictional stand-in "+44 7700 900000" (v1 was trained on numbers). Scored that way: 34 of 180 real normal texts flagged (5 loud; unknown senders 30 of 60), real scams loud 32 of 32, written scams loud 40 of 41, escalation threads 9 of 9, harmless threads 9 of 10.

**Fidelity notes.**
- Counts, never percentages: the sets are small.
- Real texts are verbatim English UK SMS from 2004-2012 (Mishra & Soni 2022, CC BY 4.0). The real scams among them are mostly old premium-rate prize spam.
- All German rows and all impersonation rows ("Hallo Mama, neue Nummer") are written by us to the label definitions. They are not real, and they are likely easier for a big model.
- Rule-written normal messages are reported apart and never counted in the real-text false-alarm number.
- Gemini ran once per test-set version: same system prompt and user turn, output restricted to the 5 labels, temperature 0. The cost estimate for Gemini 3.1 Pro (~$0.0019 per message) uses an assumed list price.
