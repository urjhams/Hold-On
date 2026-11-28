# Hold On

**"Hold on. Is that really Mom?"** An iPhone app that warns you within a second or two when an incoming SMS, iMessage or WhatsApp message looks like a scam. A small language model, fine-tuned with distil labs, runs fully on the phone: no message ever leaves the device.

Built at Big Berlin Hack (28-29 Nov 2026), distil labs track "Going Offline". Team Airplane Mode (solo).

> Status: work in progress during the hackathon. Numbers are added once they are final.

## Why a model and not rules

Most scam texts carry no link at all, and "Hallo Mama, das ist meine neue Nummer" matches no blocklist. Agarwal, Suarez-Tangil, Vasek, *An Overview of 7726 User Reports: Uncovering SMS Scams and Scammer Strategies*, arXiv:2508.05276.

## How it works

```mermaid
flowchart LR
    A[SMS / iMessage / WhatsApp arrives] --> B[iOS 27 Shortcuts automation<br/>When I receive a notification from app]
    B -->|app, sender, message| C[CheckMessageIntent<br/>main app target]
    C --> D{Rule pre-filter}
    D -->|reaction, system notice, empty| X[Stop]
    D -->|message| E[Per-sender history<br/>last 4 messages, 7 days]
    E --> F[Qwen3-0.6B fine-tuned, Q8_0<br/>llama.cpp, label grammar]
    E --> G[Signals<br/>risky link shape, money, gift card, unknown sender]
    F --> H{Alert policy<br/>+ safety rule}
    G --> H
    H -->|level rose| I[Local notification]
```

- **Labels:** impersonation > phishing > money_bait > suspicious > normal (first match wins).
- **Alerts:** scam labels -> loud (Time Sensitive); suspicious -> quiet (Notification Center); suspicious + money/gift card from an unknown sender -> loud; a risky link shape from an unknown sender -> loud whatever the model says. An alert is posted only when a sender's level rises. The app never says "safe".
- **On device:** n_ctx 512, memory-mapped weights, greedy decoding constrained to the 5 labels, GPU with CPU fallback. Files stay readable while the phone is locked.
- **No network code** in the app. No URL lookups, no model download at runtime.

## Known limits

- **Unknown senders cannot be told apart.** The iOS 27 notification trigger passes the literal "No Name" as the sender for any number that is not in Contacts. Hold On treats it as an unknown sender (the safety rule and the unknown-sender signals apply), but all strangers share ONE history in the app. Two rules limit the damage, only for this shared sender:
  - a LOUD result always posts a loud alert (it is never silenced because an earlier stranger already raised the shared thread to loud); quiet alerts still need the level to rise;
  - the shared history keeps only the last 60 minutes (identified senders keep 7 days), so one stranger's scam rarely leaks into another stranger's check.
  Cost: a real "Hallo Mama" scam spread over more than an hour loses its earlier context (the money request is still judged on its own, and money/gift-card requests from unknown senders are flagged); within the hour, two strangers' messages can still be mixed in one thread and the loud alert can quote the other stranger's message.
  Mitigation: when the automation also passes the notification Title, Hold On takes the real number from it, so each stranger gets their own history.
- **iOS helps the scammer rename themselves.** After ONE self-identifying message ("ich bin's, Lena"), iOS labels the unknown number "Maybe: Lena" on the lock screen, and the notification trigger passes "Maybe: Lena" as the sender. Hold On treats any "Maybe: …" sender (also "Vielleicht: …") as an unknown sender, never a saved contact, and joins it to the stranger's earlier thread that claimed that name, so the escalation and the "Earlier:" quote survive the rename.
- **iOS may offer to add the scammer's number to your real contact.** Siri suggested "Update Contact" with the scammer's number for a saved contact during our tests. If a user accepts, later messages from that number count as a known contact: Hold On then applies the contact rules (scam labels stay loud, but a quiet "suspicious" note needs a money / code / link / data signal).
- Only the incoming side of a conversation is seen; group chats get the link rule only; the user creates the automation by hand.

## Repository layout

| Path | What |
|---|---|
| `HoldOn/`, `HoldOn.xcodeproj` | iOS 27 SwiftUI app: App Intent, notifications, llama.cpp inference |
| `Packages/HoldOnCore/` | Pure logic (prompt builder, pre-filter, history, signals, alert policy) + tests that run on the Mac |
| `shared/` | Fixtures read by both the Swift and the Python tests (prompt and link-rule parity) |
| `ml/` | Data building, distil job files, cleanup, evaluation and baseline scripts |
| `ml/results/` | Evaluation results (row ids and labels only, never message text) |
| `scripts/` | Vendoring llama.cpp and the model, demo SMS harness |

## Setup

Requirements: macOS with Xcode 27, an iPhone on iOS 27 (the prebuilt llama.cpp framework has no simulator slice), Python 3.12 with torch, transformers, peft, gguf.

```bash
sh scripts/vendor_llama.sh            # llama.cpp b12728 xcframework -> Vendor/ (release asset llama-b12728-xcframework.zip)
sh scripts/vendor_model.sh <gguf>     # the model GGUF -> HoldOn/Models/ (bundled as a resource)
swift test --package-path Packages/HoldOnCore
xcodebuild -project HoldOn.xcodeproj -scheme HoldOn -configuration Release \
  -destination id=<UDID> DEVELOPMENT_TEAM=<TEAM> -allowProvisioningUpdates build
```

The development team is passed on the command line and never stored in the project.

**On the phone:** open Hold On once and allow notifications (turn on Time Sensitive). In Shortcuts, create an automation "When I receive a notification from Messages", Run Immediately, with the action **Check Message** (App = Messages, Sender = the notification's sender, Message = the notification's message: one text variable).

## Partner technologies

| Partner | Used for | Where |
|---|---|---|
| **distil labs** | Synthetic training data from ~60 seed examples, fine-tuning Qwen3-0.6B (and a Qwen3-1.7B challenger) | `ml/job/`, `ml/configs/`, `ml/cleanup.py` |
| **Google Gemini** | Big cloud model baseline on the same private test set, same system prompt, output restricted to the 5 labels (Mac evaluation scripts only, never in the app) | `ml/gemini_baseline.py`, `ml/results/` |
| **Vonage** | Demo harness: sends text-only demo SMS to our own phone; Verify OTP as a genuine-code hard negative (planned) | `scripts/vonage_sms.py` |
| **Aikido** | Security scan of this repository (Most Secure Build) | (to do) |

No partner API runs inside the app. Keys live only in a gitignored local file.

## Evaluation

All headline numbers come from a private test set that never leaves the machine: real normal messages (Mishra & Soni 2022), real old UK spam, and written modern scams reported separately, plus a fresh link test built from public phishing feeds before the link rules were frozen. (Numbers to follow.)

## Credits and licences

- Mishra, S., Soni, D. (2022). *SMS Phishing Dataset for Machine Learning and Pattern Recognition*. Mendeley Data, V1, doi:10.17632/f45bkkt8pr.1. CC BY 4.0. Used for test data (and 3 training seed messages).
- [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT), tag b12728.
- [Qwen3](https://huggingface.co/Qwen) models (Apache 2.0).
- Link-test sources: Palo Alto Networks Unit 42 timely threat intel, Phishing.Database (used locally for evaluation only).

## Licence

See [LICENSE](LICENSE).
