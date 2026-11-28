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
| App icon (Phase 3): shield + message bubble with amber pause bars ("I5/I6") | Picked by Quân from 6 concepts. "Hold on" = pause, the shield = protection, the bubble = messages. Original, no trademarks, no SF Symbols (Apple forbids them in icons). Readable at 20 pt. |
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

## Phase 3: visual polish (Sat 19:30 → 21:30)

**Process.** A workflow ran Mobbin research (34 screens: Coinbase, Zing, Chime, Klarna, GoodRx, Greenlight…), the
`/design` skill's style search, and 3 icon-concept agents. The output went onto one canvas
([phase3-options.html](phase3-options.html)): 6 icons, each shown at 1024 px, on a home screen, in light and dark
notification banners, and at 29/20 pt; and 4 style directions, each as the same detail screen in light and dark.
(The Pencil canvas MCP failed to connect, so the board is HTML.) **Quân picked icon I5/I6 (shield bubble) and style S1
"Steady Indigo".**

**Icon.** `DKAppGlyph` is the single source: a SwiftUI port of the I5/I6 drawing on a 1024 grid. It renders the
in-app glyph (it follows light/dark like the home screen) and every icon PNG, exported with `ImageRenderer` at scale 1.
iOS 18+ appearances: light (indigo shield, amber bars, pale lavender background), dark (white shield on #1E1B4B), tinted
(grayscale). Exported files have no alpha.

**Tokens (`DKTokens.swift`, S1).** Colours: brand #3730A3/#A5A6F6, loud #B3001B/#FF7A7A, quiet #9A4600/#FFB340, neutral
#545458/#AEAEB2, action #1B7A3A, background = iOS grouped grey, surface = grouped cell. Type scale: Dynamic Type text
styles only (display, verdict, section, level, chip, action, body, support, meta with monospaced digits). Spacing 4/8/12/16/24/32.
Radius: card 18, bubble 14, button 14. `DKTheme` now reads its colours from the tokens.

**What changed (UX unchanged: same order, copy and states).**
- Detail: grouped grey screen with cards on surface. A solid level bar on the verdict card's leading edge lets the level
  read before any word. Chips are white pills with a tint outline (before, they blended into the tinted card). The
  question uses `.title`. The call button has a phone disc and left-aligned text; at accessibility sizes the disc sits
  above the text. Timeline bubbles are white on grey. Times use monospaced digits.
- Results list: status icons sit in tinted discs, the footer has an info icon, and type comes from the tokens.
- Welcome: larger glyph with a soft brand shadow, display title, and the three promises in one surface card with brand
  icon discs. The primary button uses brand indigo (all onboarding pages).

**Verification.** A 2-agent review of the Phase 3 diff checked UX/accessibility regressions and computed WCAG contrast.
It found 7 issues, all fixed:
- At accessibility sizes the call button drops its icon disc and shows the icon inline, so the whole button fits on the
  first screen again.
- The phone icon is hidden from VoiceOver.
- The results status disc is capped at 40 pt so the sender wraps instead of truncating.
- The welcome discs are capped at 48 pt.
- The onboarding footer gets back its bar background plus a divider.
- A separate `success` text colour is used for "done" labels (dark mode was 3.9:1, now 11:1).
- The placeholder caption uses the neutral token.

Swift 6 typecheck, adapter typecheck against HoldOnCore and `DKCopyChecks` all pass.
