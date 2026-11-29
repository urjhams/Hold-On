# Hold On

**"Hold on. Is that really Mom?"** Hold On is an iPhone app. It warns you within one or two seconds when an incoming SMS, iMessage or WhatsApp message looks like a scam. A small language model, fine-tuned with distil labs, runs fully on the phone. No message ever leaves the device.

Built at Big Berlin Hack (28-29 Nov 2026), distil labs track "Going Offline". Team Airplane Mode (solo).

![Architecture](design/pitch/architecture.png)

## What it does

When a message arrives, an iOS 27 Shortcuts automation hands the notification to Hold On in the background, even with the phone locked and offline. Hold On reads the message together with the last few messages from the same sender. A fine-tuned Qwen3-0.6B gives the conversation one of five labels. Deterministic rules check for risky links, money, gift cards, codes and "new number" claims. If the conversation's risk level rises, Hold On posts a warning: a quiet note for early red flags, a loud (Time Sensitive) alert for a real request or a risky link from a stranger. The app never says "safe": no alert means "nothing alarming found".

Demo scenarios:

1. **"Hallo Mama" thread from an unknown number:** the "new number" opener gets a quiet note, small talk adds nothing, the money request is LOUD, quotes the opener and offers "Call on the saved number" when the sender claims to be a saved contact.
2. **Boss gift-card text** from an unknown number: LOUD.
3. **Genuine DHL notice, then a spoofed DHL link** from the same sender: nothing for the first, LOUD for the risky link.
4. **A friend's normal message**: no alert. A very short or non-German/English message from a contact ("Mi h via"): no alert.
5. **Offline proof:** Wi-Fi and mobile data off, a text-only SMS still arrives and is checked.
6. **Privacy proof:** the App Privacy Report shows no network activity from Hold On.

## Why a model and not rules

78% of scam texts carry no link (213,659 unique UK scam texts, Mar-Jul 2024; Agarwal, Suarez-Tangil, Vasek, arXiv:2508.05276). "Hallo Mama, das ist meine neue Nummer" matches no blocklist. A link list alone misses most of them.

## How it works

```mermaid
flowchart LR
    A[SMS / iMessage / WhatsApp arrives] --> B[iOS 27 Shortcuts automation<br/>When I receive a notification from app]
    B -->|app, title, subtitle, body| C[CheckMessageIntent<br/>main app target<br/>derive sender + group]
    C --> D{Rule pre-filter}
    D -->|system notice, reaction, empty, media/emoji only| X[Stop, no alert]
    D -->|group chat| GL[Risky-link rule only]
    GL --> H
    D -->|1:1 message| E[Per-sender history<br/>key = app + sender]
    E --> CG{Confidence gate<br/>language de/en, length}
    CG -->|untrusted| G
    E --> F[Qwen3-0.6B Q8_0<br/>llama.cpp, GBNF label]
    E --> G[Signal extractor<br/>link shape, money, code, unknown sender]
    F --> H{Alert policy B<br/>+ safety rule}
    G --> H
    H -->|level rose| I[Local notification from the app]
    H -->|no rise / normal| X
    I -->|tap| J[Detail screen, precomputed]
```

- **Labels:** impersonation > phishing > money_bait > suspicious > normal (first match wins).
- **Safety rule:** a risky link shape (shorteners, wa.me / t.me, free hosting, look-alike and combosquat domains, cheap TLDs, IP links) from an unknown sender is always LOUD, whatever the model says.
- **Alert policy:** scam labels -> LOUD. `suspicious` -> QUIET (Notification Center), or LOUD with money or a gift card from an unknown sender. `normal` -> no alert.
- **Conversation, not single messages:** the model sees up to 4 earlier messages from the same sender (7 days). An alert is posted only when the sender's level rises. The loud alert quotes the message that first made the thread risky ("Earlier: ...").
- **Confidence gate:** the model was trained on German and English only. If Apple's on-device NaturalLanguage check is not confident the text is German or English, or the text has fewer than 3 words, the label alone never raises an alert. Only deterministic signals can.
- **Saved contacts:** scam labels stay LOUD. A `suspicious` label from a saved contact needs a deterministic signal (money, code or data request, risky link, callback number, "new number" claim) before it posts a quiet note.
- **"Claims to be your contact":** if an unknown sender introduces themselves as a saved contact ("ich bin's, Lena"), the warning names the contact and offers one tap: call that contact on the number you saved. This needs Contacts permission. Without it, everything else works the same.
- **On device:** llama.cpp, n_ctx 512, memory-mapped weights, greedy decoding constrained to the 5 labels by a GBNF grammar, max 8 tokens, GPU with CPU fallback. The app prompt is byte-identical to the training prompt (parity tests in Swift and Python).

## Results (counts, our own test set)

All numbers are counts on **local_test v2**: 324 rows, built before any model ran, never uploaded to any service. It includes **180 real normal text messages**: 120 that sound like scams and 60 everyday chats; 120 from saved contacts and 60 from unknown senders.

Every column goes through **the exact policy the app ships**: model label + safety rule + alert policy B + confidence gate + contact rule. The gate verdicts come from Apple's NaturalLanguage framework, run on the Mac with the app's thresholds. The gate marks 15 of 324 rows untrusted, none of them scam rows. Hold On is scored with real sender numbers, as the phone sees them now (the number comes from the notification Title). More tables: [ml/results/numbers-pack.md](ml/results/numbers-pack.md).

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

## Partner technologies

| Partner | Used for | Where |
|---|---|---|
| **distil labs** | Synthetic training data from ~60 seed examples; fine-tuning Qwen3-0.6B (shipped) and a Qwen3-1.7B challenger; the held-out eval (8 -> 24 of 26) | `ml/job/`, `ml/configs/`, `ml/build_data.py`, `ml/cleanup.py` |
| **Google Gemini** | Big cloud model baseline: the same private test set, the same system prompt, output restricted to the 5 labels. Mac evaluation script only, run once per test-set version, never in the app | `ml/gemini_baseline.py`, `ml/results/gemini-*` |
| **Vonage** | Demo harness: sends text-only demo SMS from a number unknown to the phone, to our own verified number. Dry-run by default; a real send needs `--send`. Refuses any text with a link | `scripts/vonage_sms.py` |
| **Aikido** | Security scan of this repository (Most Secure Build) | TODO: scan and report screenshot |

No partner API runs inside the app. Keys live only in a gitignored local file.

## Privacy and security

- **No network code** in the app: no URL lookups, no model download at runtime. Demo scenario 6 checks this with the App Privacy Report. <!-- TODO: confirm after the scenario 6 recording -->
- **Everything stays on the phone.** The model is bundled as a plain resource. History and results stay in the app's container with file protection `completeUntilFirstUserAuthentication` (readable by the background check while locked, encrypted until the first unlock after a reboot).
- **Contacts are optional and read-only.** They are read in memory, only for unknown senders whose message introduces itself by a name. Nothing is stored. Contacts never reach the model prompt, the history or the logs.
- **The run log holds no message text and no raw sender**, only lengths, a sender hash, labels and timings.
- **No secrets in the repo.** Keys, distil IDs, the Apple team ID, models and private test data are gitignored. The development team is passed on the command line, never stored in the project. Every commit is scanned before a push.
- **A deterministic safety rule** is the second line of defence: a risky link from a stranger is loud even if the model says "normal".

## Known limits

- **Unknown senders may arrive as "No Name".** The iOS 27 notification trigger can pass the literal "No Name" as the sender for a number that is not in Contacts. When the automation also passes the notification Title, Hold On takes the real number from it, so each stranger gets their own history. Without a number, all strangers share ONE history. Two rules limit the damage, only for this shared sender:
  - a LOUD result always posts a loud alert (it is never silenced because an earlier stranger already raised the shared thread to loud); quiet alerts still need the level to rise;
  - the shared history keeps only the last 60 minutes (identified senders keep 7 days), so one stranger's scam rarely leaks into another stranger's check.
  Cost: a real "Hallo Mama" scam spread over more than an hour loses its earlier context (the money request is still judged on its own, and money / gift-card requests from unknown senders are flagged). Within the hour, two strangers' messages can be mixed in one thread, and the loud alert can quote the other stranger's message.
- **iOS helps the scammer rename themselves.** After ONE self-identifying message ("ich bin's, Lena"), iOS labels the unknown number "Maybe: Lena" on the lock screen, and the notification trigger passes "Maybe: Lena" as the sender. Hold On treats any "Maybe: ..." sender (also "Vielleicht: ...") as an unknown sender, never a saved contact. It joins it to the stranger's earlier thread that claimed that name, so the escalation and the "Earlier:" quote survive the rename.
- **iOS may offer to add the scammer's number to your real contact.** During our tests, Siri suggested "Update Contact" with the scammer's number for a saved contact. If a user accepts, later messages from that number count as a known contact. Hold On then applies the contact rules: scam labels stay loud, but a quiet "suspicious" note needs a money / code / link / data signal.
- **Quiet notes on harmless texts from strangers** happen (see Results: 34 of 60 on local_test v2, nearly all quiet).
- **Messages' unknown-sender filter:** if it is on, Messages shows no notification for unknown senders, so the trigger never fires for them.
- Only the incoming side of a conversation is seen. Group chats: WhatsApp groups are detected (the trigger's Subtitle carries the group name) and never sent to the model; only the link rule runs: a risky link from an unknown member (number or "~Name") is loud, from a saved contact a quiet note. Each group has one history, so after an alert the group stays at that level for 7 days (a later, louder alert still posts; "Reset history" clears it). iMessage / SMS groups are not detected (the trigger passed no Subtitle in any test) and are checked like a 1:1 message.
- The user creates the automation by hand: the app cannot install it. Apple may change the notification trigger. The detection core does not depend on it.
- Long-term romance / "pig butchering" scams, email and other apps are out of scope.
- **Sender identity comes from the iOS trigger and is not verified.** A "Maybe: X" sender can be re-joined to the wrong stranger's thread that used the same name, and a sender label that looks like a saved-contact name or a brand ID is taken at face value.
- **WhatsApp groups are keyed by their display name.** Two groups with the same name share one history.
- **Unicode look-alike and brand look-alike domains** (e.g. Cyrillic letters in a brand name, a brand spelled with extra words) are not all caught by the link rules.
- **For scams without a link, one small on-device model is the main detector.** The deterministic rules catch links, money, codes and data requests; everything else rests on Qwen3-0.6B.

## Setup

Requirements: macOS with Xcode 27, an iPhone on iOS 27 (the prebuilt llama.cpp framework has no simulator slice). For the ML scripts: Python 3.12 with torch, transformers, peft, gguf.

```bash
sh scripts/vendor_llama.sh            # llama.cpp b12728 xcframework -> Vendor/ (release asset llama-b12728-xcframework.zip)
sh scripts/vendor_model.sh <gguf>     # the model GGUF -> HoldOn/Models/ (bundled as a resource; *.gguf is gitignored)
swift test --package-path Packages/HoldOnCore
xcodebuild -project HoldOn.xcodeproj -scheme HoldOn -configuration Release \
  -destination id=<UDID> DEVELOPMENT_TEAM=<TEAM> -allowProvisioningUpdates build
```

The development team is passed on the command line and never stored in the project. The model GGUF is built from the distil labs training output by `ml/merge_convert.py` (merge, convert, Q8_0).

**On the phone:**

1. Open Hold On once. Allow notifications and turn on Time Sensitive. Optional: allow Contacts ("Contacts stay on this phone. We only check whether a stranger claims to be someone you know.").
2. In Settings > Apps > Messages, turn "Filter Unknown Senders" / "Screen Unknown Senders" off. Otherwise unknown senders make no notification. Set notification previews to Always.
3. In Shortcuts, create an automation **"When I receive a notification from Messages"**, set to Run Immediately, with the action **Check Message**:
   - App = Messages
   - Sender = the notification's Sender
   - Message = the notification's Body (one text variable)
   - Title = the notification's Title (carries the number for an unknown sender)
   - Subtitle = the notification's Subtitle
4. Repeat step 3 for WhatsApp (App = WhatsApp).

## Repository layout

| Path | What |
|---|---|
| `HoldOn/`, `HoldOn.xcodeproj` | iOS 27 SwiftUI app: App Intent, notifications, llama.cpp inference, contacts lookup, file protection |
| `HoldOn/DesignKit/` | Detail screen, results list, onboarding, notification copy |
| `Packages/HoldOnCore/` | Pure logic (prompt builder, pre-filter, sender derivation, history, signals, confidence gate, contact claims, alert policy) + tests that run on the Mac |
| `shared/` | Fixtures read by both the Swift and the Python tests (prompt and link-rule parity) |
| `ml/` | Data building, distil job files, cleanup, conversion, replay, evaluation and baseline scripts |
| `ml/results/` | Evaluation results (row ids and labels only, never message text) and the numbers pack |
| `scripts/` | Vendoring llama.cpp and the model, Vonage demo SMS harness |
| `design/` | App icon, design notes, pitch images |
| `docs/` | Demo runbook, architecture image |

## Credits and licences

- Mishra, S., Soni, D. (2022). *SMS Phishing Dataset for Machine Learning and Pattern Recognition*. Mendeley Data, V1, doi:10.17632/f45bkkt8pr.1. CC BY 4.0. Used for test data (and 3 training seed messages).
- Agarwal, Suarez-Tangil, Vasek. *An Overview of 7726 User Reports: Uncovering SMS Scams and Scammer Strategies*. arXiv:2508.05276. Source of the 78% no-link figure and the link rates per scam type.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT), tag b12728.
- [Qwen3](https://huggingface.co/Qwen) models (Apache 2.0).
- Link-test sources: Palo Alto Networks Unit 42 timely threat intel, Phishing.Database (used locally for evaluation only).

## Licence

See [LICENSE](LICENSE).
