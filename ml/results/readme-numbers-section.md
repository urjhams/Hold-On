## Results (counts, our own test set)

All numbers are counts on **local_test v2**: 324 rows built before any model ran and never uploaded to any service,
including **180 real normal text messages** (120 that sound like scams, 60 everyday; 120 from saved contacts, 60 from
unknown senders). Every column goes through **the exact policy the app ships**: model label + deterministic safety rule
(a risky link shape from an unknown sender is always loud) + confidence gate (a label on text that is not German or
English, or under 3 words, never raises an alert alone) + contact rule (a saved contact's "suspicious" label needs a
deterministic signal such as money, a code request or a risky link). Hold On is scored with real sender numbers, as the
phone sees them. More tables: [ml/results/numbers-pack.md](ml/results/numbers-pack.md).

|  | Base Qwen3-0.6B | **Hold On (trained Qwen3-0.6B, on device)** | Gemini 3.1 Pro (cloud) | Gemini 4 Carbon (cloud) |
|---|---|---|---|---|
| Real normal texts flagged (any alert) | 0 of 180 | **37 of 180** | 23 of 180 | 3 of 180 |
| ... from saved contacts | 0 of 120 | **3 of 120** | 5 of 120 | 0 of 120 |
| ... from unknown senders | 0 of 60 | **34 of 60** | 18 of 60 | 3 of 60 |
| Real normal texts, LOUD alert | 0 of 180 | **5 of 180** | 7 of 180 | 1 of 180 |
| Real old UK scam texts, LOUD | 5 of 32 | **32 of 32** | 32 of 32 | 32 of 32 |
| Written modern scams (DE + EN), LOUD | 18 of 41 | **40 of 41** | 41 of 41 | 41 of 41 |
| Escalation threads ("Hallo Mama"), money step LOUD | 1 of 9 | **9 of 9** | 9 of 9 | 9 of 9 |
| Harmless threads, never flagged | 10 of 10 | **9 of 10** | 8 of 10 | 9 of 10 |
| Time per check | 1.3-1.5 s on iPhone | **1.29-1.47 s on iPhone 16 Plus (cold)** | 3.4 s median | 5.9 s median |
| Message data that leaves the phone | 0 bytes | **0 bytes** | every message | every message |

- **Training works:** distil labs' held-out eval went from 8 of 26 (base) to 24 of 26. On real texts the untrained model catches almost no scams (23 of 73 loud) because it answers "normal" to nearly everything (hence 0 false alarms).
- **Holds up against a big cloud model, offline:** fewer LOUD false alarms on real texts than Gemini 3.1 Pro (5 vs 7 of 180), the same loud recall on real scam texts (32 of 32) and on escalation threads (9 of 9). Gemini 4 Carbon has far fewer false alarms (3 of 180 flagged) but needs 5.9 s per message and the message in the cloud.
- **Main weakness, stated honestly:** quiet "suspicious" notes on real texts from unknown senders (34 of 60, of which 2 loud; saved contacts: 3 of 120). On a second, blind set of 100 unused real texts (fresh_check_v3) Hold On flags 24 of 100 (5 loud; contacts 5 of 66, unknown 19 of 34). A data v2 retrain aimed at the weakness was judged by a rule fixed in advance and rejected (more alarms on texts from contacts); v1 ships.
- **Bigger is not better here:** Qwen3-1.7B on the same data gave more loud false alarms (8 vs 5 of 180), missed one escalation thread (8 of 9) and was 2.4x slower on the Mac.
- **Links:** on a fresh set of real phishing links collected before any link rule was written, the full chain alerts LOUD on 48 of 50 German-brand phishing links and 10 of 12 recent (2026-02) smishing links; 1 of 20 harmless controls got a loud alert (table d in the numbers pack; scored once with the earlier policy, never re-scored).

**Footnote: when iOS hides the number.** If the notification passes "No Name" and no number, the app gives the model the fictional stand-in "+44 7700 900000" (v1 was trained on numbers). Scored that way: 32 of 180 real normal texts flagged (5 loud; unknown senders 29 of 60), real scams loud 32 of 32, written scams loud 40 of 41, escalation threads 9 of 9, harmless threads 10 of 10.

**Time.** Each incoming message wakes the app and loads the model: 1.29-1.47 s from the trigger to the label on an iPhone 16 Plus (model load ~1.0-1.1 s), 1.65 s to the warning on the lock screen in a real SMS test. Carrier delivery before the trigger is not included. Gemini times include the network round trip.

**Fidelity notes.** Real texts are verbatim English UK SMS from 2004-2012 (Mishra & Soni 2022, CC BY 4.0); the real scams
among them are mostly old premium-rate prize spam. All German rows and all impersonation rows ("Hallo Mama, neue
Nummer") are written by us to the label definitions, not real, and are likely easier for a big model. Rule-written
normal messages are reported separately (1 of 46 flagged for Hold On) and never counted in the real-text
false-alarm number. Gemini ran once per test-set version with the same prompt, output restricted to the 5 labels,
temperature 0; its cost estimate uses an assumed list price (~$0.0019 per message for
3.1 Pro). Gate verdicts come from Apple's NaturalLanguage framework run on the Mac with the app's thresholds.

