# Architecture

Back to [README](../README.md).

![Architecture](../design/pitch/architecture.png)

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
