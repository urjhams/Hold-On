## Results (counts, our own test set)

All numbers are counts on **local_test v2**: 324 rows built before any model ran and never uploaded to any service,
including **180 real normal text messages** (120 that sound like scams, 60 everyday). Full app policy: model label +
deterministic safety rule (a risky link shape from an unknown sender is always loud). More tables:
[ml/results/numbers-pack.md](ml/results/numbers-pack.md).

![Real normal texts flagged and scams caught loud, base vs Hold On vs Gemini](docs/numbers-chart.png)

|  | Base Qwen3-0.6B | **Hold On (trained Qwen3-0.6B, on device)** | Gemini 3.1 Pro (cloud) | Gemini 4 Carbon (cloud) |
|---|---|---|---|---|
| Real normal texts flagged (any alert) | 0 of 180 | **48 of 180** | 26 of 180 | 4 of 180 |
| Real normal texts, LOUD alert | 0 of 180 | **5 of 180** | 7 of 180 | 1 of 180 |
| Real old UK scam texts, LOUD | 5 of 32 | **32 of 32** | 32 of 32 | 32 of 32 |
| Written modern scams (DE + EN), LOUD | 18 of 41 | **40 of 41** | 41 of 41 | 41 of 41 |
| Escalation threads ("Hallo Mama"), final message LOUD | 1 of 9 | **9 of 9** | 9 of 9 | 9 of 9 |
| Time per message | 114 ms (Mac) | **~0.5 s on iPhone 16 Plus** | 3.4 s median | 5.9 s median |
| Bytes that leave the phone | 0 | **0** | the whole message | the whole message |

- **Training works:** distil labs' held-out eval went from 8 of 26 (base) to 24 of 26. On real texts the untrained model catches almost no scams (23 of 73 loud) because it answers "normal" to nearly everything.
- **Holds up against a big cloud model, offline:** fewer LOUD false alarms on real texts than Gemini 3.1 Pro (5 vs 7 of 180) and the same loud recall on real scam texts (32 of 32). Gemini 4 Carbon has far fewer false alarms (4 of 180 flagged) but needs 5.9 s per message and the message in the cloud.
- **Main weakness, stated honestly:** quiet "suspicious" notes on real texts from unknown senders (34 of 60; 48 of 180 real texts flagged in total, Gemini 3.1 Pro 26). A data v2 retrain aimed at it was judged by a rule fixed in advance and rejected (more alarms on texts from contacts); v1 ships.
- **Bigger is not better here:** Qwen3-1.7B on the same data flagged 52 vs 48 real normal texts and was 2.4x slower.
- **Links:** on a fresh set of real phishing links collected before any link rule was written, the full chain alerts LOUD on 48 of 50 German-brand phishing links and 10 of 12 recent (2026-02) smishing links; 1 of 20 harmless controls got a loud alert (table d in the numbers pack).

**Fidelity notes.** Real texts are verbatim English UK SMS from 2004-2012 (Mishra & Soni 2022, CC BY 4.0); the real scams
among them are mostly old premium-rate prize spam. All German rows and all impersonation rows ("Hallo Mama, neue
Nummer") are written by us to the label definitions, not real, and are likely easier for a big model. Rule-written
normal messages are reported separately and never counted in the real-text false-alarm number. Gemini ran once per
test-set version with the same prompt, output restricted to the 5 labels, temperature 0; its cost estimate uses an
assumed list price (~$0.0019 per message for 3.1 Pro). Phone time is the background
check from intent start to label, from the app's run log on back-to-back checks; a cold first check takes longer
(~1.3-1.5 s measured with the untrained model of the same size).

