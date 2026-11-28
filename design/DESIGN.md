# Hold On: design decisions

Design session (branch `design`), Saturday 28 Nov 2026. Scope: conversation detail screen, results list, onboarding,
notification copy (EN + DE), app icon. Code lives in `HoldOn/DesignKit/`; this folder holds docs, screenshots and the icon.

## Research (what works for a stressed user who must decide in 3 seconds)

Sources: Google Messages scam detection, WhatsApp scam alert and context cards, Apple Messages unknown senders,
Samsung voice-phishing alerts, Truecaller, US carrier labels, Monzo / Starling / Revolut payment warnings, UK Take Five,
FTC "fake emergency" advice, Verbraucherzentrale / Polizei-Beratung on "Hallo Mama" scams, and Mobbin iOS screens.

1. **Hedged label, never "safe".** "Likely scam" (Google), "This may be a scam" (WhatsApp). The override is the user's
   own judgement ("Not a scam", "Trust this chat"). Truecaller's "Mark as safe" is the counter-example.
2. **Name the trick and give 1-2 facts.** Generic warnings are ignored (UK Financial Ombudsman). Facts like "Not in your
   contacts" or "New number" explain the verdict in about a second (WhatsApp context cards).
3. **One protective action that names a channel the user already knows.** Starling: "call us on 159". FTC: "a number
   you know is right". Verbraucherzentrale: "unter der alten, bekannten Nummer zurückrufen".
4. **Level = colour + word + icon (+ sound).** Samsung uses yellow with one tone and red with three vibrations. Never
   colour alone.
5. **Gaps we fill.** No product offers "call the saved contact" as a button, and none marks which message turned a chat
   risky.

## Direction chosen: A + C hybrid ("verdict first")

We showed three directions with screenshots: A verdict card, B annotated chat thread, C full "Hold on." stop page.
Quân picked **A with C's fact chips and headline weight**. Order on the detail screen:

1. **Verdict card**, tinted by level. It holds the level word and icon ("Warning" / "Note" / "Not judged"), the headline
   **as a question** ("Is this really Lena?"), one sentence on why, and fact chips.
2. **The one action.** "Call Lena on the number you saved" is the only real button (green, full width). Every other
   action is an instruction card, never a button that does nothing.
3. **Timeline.** Every message with its level icon and word, its time, an "It started here" tag plus outline on the
   message that first made the thread risky, a "New" tag on the newest, and signal spans highlighted (tint, underline,
   bold).

Why A beats B and C: at default text size, the verdict and the action fit on the first iPhone 13 screen (390×844 pt).
The timeline below is still complete, as section 10 asks, unlike C's two-line ladder.
**At accessibility text sizes** the layout reorders to headline, action, then the "why" card, so the action stays on the
first screen ([detail-loud-ax3](screenshots/detail-loud-ax3.png)).

## Decisions and why

| Decision | Why |
|---|---|
| Loud headline is a question ("Is this really Lena?", "Ist das wirklich Lena?") | Picked by Quân. A question makes people pause (Monzo "Could someone be trying to scam you?", Take Five). |
| Notification: title = question, **subtitle = scam type**, body = excerpt, then the action, then "Earlier: …" | Section 10 wants the scam type. The question was chosen. Both fit. The action is line 2 so a collapsed banner never cuts it; the earlier quote goes last. |
| Quiet = amber "Note", loud = red "Warning", grey for not checked / not judged | Picked by Quân. Amber reads "look twice" without alarm. Text colours are darkened so they pass WCAG AA (≥ 4.5:1) in light and dark. System red, orange and green fail on white. |
| No "safe" anywhere. Grey states say "Nothing alarming found", "Not checked: group chat", "Not judged: language not supported" | Sections 6b and 6d. `DKCopyChecks` fails if any copy says safe, sicher or verified. A `.level(.none, rulesOnly:)` state is always shown as not judged. |
| `signalOnly` verdict: "Is this request genuine?" | Section 6d: a saved contact with an untrusted model alerts only on a deterministic signal. The copy claims nothing about the sender (a contact's account can be hacked) and never shows the model's guess. |
| Group risky link: "A risky link in this group?" + "Don't open this link" | The poster may be a hacked family account, so never say "stranger". There is no company, so never say "official app". |
| Phishing action: "Check in the official app" + "Don't share codes or passwords, and don't open links in the message" | Phishing often has no link. Never claim one exists. |
| Call button detail: "Not the number that texted you." | Under a call button, "Not this number" read as if the button didn't call. |
| German uses "Sie" and Apple's German UI terms ("Dringliche Mitteilungen", "Vorschauen zeigen", "Mitteilung", "Sofort ausführen") | Consumer-protection tone for older users. Checked by a German review agent against Apple's German guide. |
| Onboarding: one topic per page, a real "Not now" (44 pt) on every optional step, "Almost done" instead of "You're set" when setup is incomplete | Never false reassurance. A denied permission leads to "Open Settings", not a dead button. |
| Contacts sentence is exactly as in section 6c. "Without it, Hold On still warns you. You just won't get the call button." | Honest: contacts are optional, and denying them only loses the call button. |
| Show Previews is set per app (Settings › Notifications › Hold On) | The global setting would expose every app's messages on the lock screen. |
| App icon: a message bubble with an amber pause sign, on deep indigo | "Hold on" = pause. Original, no trademarks, no SF Symbols (Apple forbids them in icons). Readable at notification size. Phase 3 polishes it. |
| All types prefixed `DK`, Swift only in `HoldOn/DesignKit/`, docs and PNGs in `design/` | The app target is a synchronized folder: every file in `HoldOn/` compiles or is bundled. `DK` avoids clashes with HoldOnCore's `Label` and `Span`. |

## Accessibility

- VoiceOver: each timeline row is one element ("Warning. Sat 09:41. New. <text>. Highlighted: 1.450 €, überweisen").
  The headline is a header. The call button has a hint ("Calls Lena on the number saved in your Contacts, not on the
  number the message came from"). The onboarding banner is announced as "Example warning". Focus moves to each new
  page's title.
- Dynamic Type: text styles everywhere. Icon frames use `@ScaledMetric`. Chips wrap (`DKFlowLayout`). Results rows
  stack at accessibility sizes. The detail screen reorders (see above).
- Reduce Motion: onboarding page changes don't animate.
- Dark mode: adaptive colours. Every screen was shot in both modes.

## Review

A 4-agent adversarial review (spec, accessibility, German copy, English copy/UX) found 2 blockers and about 30 other
issues. Fixed: notification action cut off, onboarding dead end after a denied permission, group copy saying "stranger",
contrast of chips / grey text / dark call button, German grammar and iOS term names, "safe"-adjacent wording, and the
"verified" seal icon. One finding was wrong: it claimed brand sender IDs count as known contacts, but HoldOnCore treats
`brand` as unknown for the safety rule, so the DHL scenario stays a risky-link warning.

## Not done (on purpose)

- "I know this sender" override: no engine support yet.
- Increase Contrast variants of the level colours (the review rated it a nit).
- Real automation screenshots for onboarding: placeholders until WS0 confirms the iOS 27 trigger fields.
