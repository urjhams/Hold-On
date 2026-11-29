# Hold On

**"Hold on. Is that really Mom?"**

Hold On is an iPhone app that warns you within one or two seconds when an incoming SMS, iMessage or WhatsApp message looks like a scam. It judges the whole conversation, not one message: a "new number" opener gets a quiet note, and the moment money is asked for it escalates, quotes how the thread started and offers one tap to call the real contact on the number you saved. A small model fine-tuned with distil labs (Qwen3-0.6B) runs fully on the phone, offline, locked. No message ever leaves the device.

Built at Big Berlin Hack (28-29 Nov 2026), distil labs track "Going Offline". Team Airplane Mode (solo).

## Demo video

**Submission video (110 s):** https://youtu.be/8hheG9wHseM (also in the repo: [docs/assets/submission_video.mp4](docs/assets/submission_video.mp4))

Screen recording (94 s): [docs/assets/readme.mp4](docs/assets/readme.mp4)

![Hold On on the lock screen: quiet note, loud escalation, fake boss, offline check](docs/assets/strip.png)

| | | | |
|---|---|---|---|
| ![Quiet note](docs/assets/01_quiet_note.png) | ![Loud warning](docs/assets/02_loud_warning.png) | ![Fake boss](docs/assets/03_fake_boss.png) | ![Language not supported](docs/assets/04_language_not_supported.png) |
| ![Trust this sender](docs/assets/05_trust_sender.png) | ![Offline check](docs/assets/06_offline_check.png) | ![Offline: Wi-Fi and mobile data off](docs/assets/07_offline_control_center.png) | |

## Results vs the base model (held-out, counts)

Shipping policy on every column, on our private test set local_test v2 (never uploaded) and a blind second set fresh_check_v3. Counts, not percentages: the sets are small.

| | Base Qwen3-0.6B | **Hold On (trained, on device)** | Gemini 3.1 Pro (cloud) | Gemini 4 Carbon (cloud) |
|---|---|---|---|---|
| Real scam texts, LOUD | 5 of 32 | **32 of 32** | 32 of 32 | 32 of 32 |
| "Hallo Mama" escalation threads, money step LOUD | 1 of 9 | **9 of 9** | 9 of 9 | 9 of 9 |
| LOUD false alarms on 180 real normal texts | 0 | **5** | 7 | 1 |
| Time per check | | **1.3-1.5 s on iPhone, offline** | 3.4 s median, cloud | 5.9 s median, cloud |
| Message data leaving the phone | 0 bytes | **0 bytes** | every message | every message |

- Blind set fresh_check_v3: Hold On flags 24 of 100 real normal texts, 5 loud.
- Main weakness: quiet notes on harmless texts from strangers. Full tables, fidelity notes, the 1.7B challenger and the rejected data v2: [docs/EVALUATION.md](docs/EVALUATION.md).

## How it works

1. An iOS 27 Shortcuts automation ("When I receive a notification from Messages / WhatsApp") hands app, sender, title, subtitle and body to the `Check Message` App Intent, in the background, phone locked.
2. A pre-filter skips system notices and emoji-only messages; group chats get the risky-link rule only.
3. Qwen3-0.6B (Q8_0, llama.cpp, grammar-constrained to 5 labels) labels the conversation: the new message plus up to 4 earlier ones from the same sender.
4. Deterministic signals (risky link shapes, money, gift cards, codes, "new number", "claims to be your contact") and a language confidence gate (Apple NaturalLanguage) combine with the label in a fixed alert policy.
5. A notification is posted only when the conversation's level rises: quiet note, or loud Time Sensitive alert. Never "safe".

Details and diagram: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Setup and installation

- **Xcode 27** on macOS, an **iPhone on iOS 27** (the llama.cpp framework has no simulator slice).
- **llama.cpp**: `sh scripts/vendor_llama.sh` (pinned tag b12728).
- **Model GGUF**: not in the repo (gitignored). Build it from the distil labs training output with `ml/merge_convert.py` (merge, convert, Q8_0), then `sh scripts/vendor_model.sh <gguf>` puts it in `HoldOn/Models/`.
- **Build and run**: `swift test --package-path Packages/HoldOnCore`, then build the `HoldOn` scheme to your device with `DEVELOPMENT_TEAM=<TEAM>` on the command line.
- **On the phone**: open Hold On, allow notifications (Time Sensitive on) and optionally Contacts. Turn Messages' "Filter Unknown Senders" off, previews Always. In Shortcuts create the automation "When I receive a notification from Messages", Run Immediately, action **Check Message** with App = Messages, Sender, Message = Body, Title, Subtitle from the notification. Repeat for WhatsApp.

Full steps: [docs/SETUP.md](docs/SETUP.md). Demo checklist: [docs/DEMO_RUNBOOK.md](docs/DEMO_RUNBOOK.md).

## Partner technologies

| Partner | Used for | Where |
|---|---|---|
| **distil labs** | Synthetic training data from ~60 seeds, fine-tuning Qwen3-0.6B (shipped) and a Qwen3-1.7B challenger, held-out eval (8 -> 24 of 26) | `ml/job/`, `ml/configs/`, `ml/build_data.py`, `ml/cleanup.py` |
| **Google Gemini API** | Cloud baseline: same prompt, output restricted to the 5 labels, run once per test set. Mac script only, never in the app | `ml/gemini_baseline.py`, `ml/results/gemini-*` |
| **Vonage** | Sent the real test and demo SMS from rented UK numbers to our own phone (text only, dry-run by default) | `scripts/vonage_sms.py` |
| **Tavily** | Web search for the coding agent during development: research on scam patterns, warning pages and technical questions. Dev only, never in the app | development |
| **Aikido** | Security scans of the repo, findings fixed in PRs #5-#11; report screenshot [aikido_scan.png](aikido_scan.png) | [docs/SECURITY.md](docs/SECURITY.md) |

Other tools: [llama.cpp](https://github.com/ggml-org/llama.cpp) b12728 (MIT), [Qwen3-0.6B](https://huggingface.co/Qwen) (Apache 2.0), Apple NaturalLanguage (language gate), App Intents + Shortcuts (background trigger), Contacts (optional, read-only), SwiftUI.

No partner API runs inside the app: the app has no network code.

## Known limits

- **Quiet notes on harmless texts from strangers** happen (35 of 60 unknown-sender real normals on local_test v2, nearly all quiet).
- **Unknown senders may arrive as "No Name"** when iOS passes no number; strangers then share one 60-minute history.
- **iOS renames the scammer**: after "it's Lena", iOS shows "Maybe: Lena". Hold On treats any "Maybe: ..." as a stranger and joins it to the earlier thread, so the escalation survives.
- **Messages' unknown-sender filter** must be off, or no notification and no check.
- Only the incoming side is seen; iMessage/SMS groups are not detected; WhatsApp groups get the link rule only.
- The user creates the automation by hand; Apple may change the notification trigger.
- Sender identity comes from the iOS trigger and is not verified. Some Unicode and brand look-alike domains slip through the link rules.
- Trained on German and English only; other languages raise alerts only from deterministic signals.
- Long-term romance / "pig butchering" scams, email and other apps are out of scope.

More: [docs/SECURITY.md](docs/SECURITY.md).

Voice-over in the demo video: my own voice, generated with ElevenLabs.

## Docs

- [docs/EVALUATION.md](docs/EVALUATION.md): all numbers, fidelity notes
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): pipeline, labels, alert policy, repo layout
- [docs/DATA.md](docs/DATA.md): data sets and sources
- [docs/SETUP.md](docs/SETUP.md): build and phone setup
- [docs/DEMO_RUNBOOK.md](docs/DEMO_RUNBOOK.md): demo scenarios
- [docs/SECURITY.md](docs/SECURITY.md): privacy, Aikido report, known limits, [threat model](docs/THREAT_MODEL.md)

## Credits and licences

- Mishra, S., Soni, D. (2022). *SMS Phishing Dataset for Machine Learning and Pattern Recognition*. Mendeley Data, V1, doi:10.17632/f45bkkt8pr.1. CC BY 4.0. Used for test data (and 3 training seed messages).
- Agarwal, Suarez-Tangil, Vasek. *An Overview of 7726 User Reports: Uncovering SMS Scams and Scammer Strategies*. arXiv:2508.05276. Source of the 78% no-link figure and the link rates per scam type.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT), tag b12728.
- [Qwen3](https://huggingface.co/Qwen) models (Apache 2.0).
- Link-test sources: Palo Alto Networks Unit 42 timely threat intel, Phishing.Database (used locally for evaluation only).

## Licence

See [LICENSE](LICENSE).
