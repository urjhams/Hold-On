# Handoff: DesignKit → main session

Branch `design`. All new files; no existing file was edited. Everything compiles with Swift 6 / iOS 27, and the adapter
compiles against main's current `HoldOnCore` (checked at main 8366c14 + working tree, Sat 19:20).

## Files

| File | What |
|---|---|
| `HoldOn/DesignKit/DKViewData.swift` | Plain view-data types (below). Codable where useful for persistence. |
| `HoldOn/DesignKit/DKCopy.swift` | All copy, EN + DE. `DKNotificationCopy.make(...)` builds title, subtitle, body and an optional button. |
| `HoldOn/DesignKit/DKTheme.swift` | Level colours (AA contrast), level badge, chip, wrap layout, `dkLanguage` environment value. |
| `HoldOn/DesignKit/DKConversationDetailView.swift` | Detail screen + timeline row. Previews: loud EN, loud DE dark, quiet, DHL, not judged, XXXL. |
| `HoldOn/DesignKit/DKResultsListView.swift` | Results list, newest first, honest skipped / untrusted rows, empty state. |
| `HoldOn/DesignKit/DKOnboardingView.swift` | 7 onboarding pages + `DKNotificationBanner` (lock-screen-style preview). |
| `HoldOn/DesignKit/DKAppGlyph.swift` | The icon drawing (also used in onboarding). |
| `HoldOn/DesignKit/DKNotificationCopyPreview.swift` | Every notification case, EN + DE, for review. |
| `HoldOn/DesignKit/DKMockData.swift` | Section 9 scenarios as mock data (fictional UK drama-range numbers). |
| `HoldOn/DesignKit/Adapter/DKMap.swift` | **HoldOnCore → DesignKit mapping** (imports HoldOnCore). Use this instead of writing your own. |
| `HoldOn/DesignKit/Checks/DKCopyChecks.swift` | `#if DEBUG` assert checks: never "safe", no "DHL: DHL:", action on line 2, ≤ 80 chars per line, no notification for "nothing found". Call `DKCopyChecks.run()` from a test. |
| `HoldOn/DesignKit/DKTokens.swift` | Phase 3 token set: colours, type scale, spacing, radius. |
| `design/AppIcon/AppIcon.appiconset/` | **Drop-in replacement** for `HoldOn/Assets.xcassets/AppIcon.appiconset`: 1024 px light, dark and tinted + Contents.json. |
| `design/AppIcon/sizes/` | The same three icons at 180/120/87/80/60/58/40 px (for docs, slides, README). |
| `design/phase3-options.html` | The options canvas (6 icons, 4 styles) with Mobbin links. |
| `design/screenshots/*.png` | iPhone 13 simulator (iOS 27.2) screenshots of every screen. |
| `design/DESIGN.md` | Decisions and why. |

## View-data types

```swift
enum DKLevel { case none, quiet, loud }
enum DKStatus { case level(DKLevel, rulesOnly: DKRulesOnly? = nil)   // rulesOnly: groupChat | languageNotSupported | tooShort
                case notChecked(DKNotChecked)                        // groupChat | noText | checkFailed
                case notJudged(DKNotJudged) }                        // languageNotSupported | tooShort
enum DKVerdict { case impersonation(claimedContact: String?), phishing, moneyBait, strangerAsksForMoney,
                 riskyLink(brand: String?), signalOnly, suspicious, nothingFound }
enum DKFact { case notInContacts, brandNameCanBeFaked(String), claimsToBe(String), newNumber, asksForMoney, giftCards,
              asksForCode, personalData, callbackNumber, riskyLink }
enum DKAction { case callSavedContact(name: String, phoneNumber: String), callNumberYouKnow, useOfficialApp(brand: String?),
                dontOpenLink, neverPayToReceive, holdOffMoneyAndCodes, none }
struct DKHighlight { var location: Int; var length: Int }            // UTF-16, same as HoldOnCore.Span
struct DKMessage { id, text, date, status: DKStatus, highlights: [DKHighlight], isTurningPoint, isNew }
struct DKConversationDetail { sender: String?, app: DKApp, isGroup, status, verdict, facts, messages (oldest first), action }
struct DKResultRow: Codable { id, sender: String?, app, isGroup, date, excerpt, status, verdict }
struct DKOnboardingState { notifications: DKPermission, timeSensitiveOn, contacts: DKPermission, shortcutAdded }
```

`sender == nil` means a placeholder ("No Name"); the UI then says "Unknown sender" / "Unbekannter Absender".

## What the main session must map (all in `DKMap`)

| DesignKit | From HoldOnCore / app | Function |
|---|---|---|
| `DKLevel` | `AlertLevel` | `DKMap.level` |
| `DKStatus` | `AlertLevel` + `ConfidenceGate.Result` + group flag + `PreFilter` skip reason + model error | `DKMap.status(level:gate:isGroup:skip:failed:)` |
| `DKVerdict` | `Label` + `AlertPolicy.Reason` + `Signals` + sender + claimed contact (6c) + `gate.trusted` | `DKMap.verdict(...)` |
| `DKFact`s | `Signals` (+ senderKind, claimed contact) | `DKMap.facts(...)` |
| `DKAction` | verdict + level + saved contact (name + **saved** number) or nil | `DKMap.action(...)` |
| `DKMessage`s | `SenderState.messages` **after** `history.record` (last = new), highlights recomputed with `SignalExtractor` | `DKMap.messages(_:sender:)` |
| Notification | `DKNotificationCopy.make(verdict:status:sender:body:earlier:action:lang:)` → set `title`, `subtitle`, `body`; `earlier` = `Decision.quote` | replaces `Notifier.title/action` |

Wiring notes:
1. **Results list needs a small store.** History keeps no skipped checks. Append one `DKResultRow` per intent run
   (including skips, groups and untrusted checks; cap it, e.g. 50 rows) to a JSON file with
   `completeUntilFirstUserAuthentication`. It contains message excerpts, so never log it.
2. **Tapping a notification** should open `DKConversationDetailView`: put the history key in `userInfo`; the delegate
   already exists.
3. **Contacts (6c):** pass `savedContact` only when the claimed name matched a saved contact. Use the SAVED number, never
   one from the message. If contacts cannot be read in the locked intent, pass nil in the background (the notification
   says "First call them on a number you know") and match only when the detail screen opens. Contact data must never go
   into `DKResultRow`, logs or history.
4. **Language:** the default follows the phone (`DKLanguage.current`). Override with `.environment(\.dkLanguage, .de)`.
5. **Notification button:** `Content.button` ("Call Lena") is optional. Register a `UNNotificationCategory` only if the
   background contact read is proven.
6. **App icon:** replace the contents of `HoldOn/Assets.xcassets/AppIcon.appiconset/` with `design/AppIcon/AppIcon.appiconset/*`
   (3 PNGs + Contents.json). Nothing else to do.
7. **To verify on the phone before freezing copy:** the exact iOS 27 names for "Screen Unknown Senders" (DE: „Unbekannte
   Absender:innen überprüfen“) and the Shortcuts trigger "Notification" / „Mitteilung“ (WS0). Onboarding automation
   steps show labelled placeholders: pass real screenshots via `automationShots:`.

## Screenshots (iPhone 13, iOS 27.2)

| | | |
|---|---|---|
| ![](screenshots/detail-loud-en.png) | ![](screenshots/detail-loud-de-dark.png) | ![](screenshots/detail-loud-ax3.png) |
| Loud, contact match | DE, dark | Accessibility XXL: action stays on screen 1 |
| ![](screenshots/detail-quiet.png) | ![](screenshots/detail-dhl-de.png) | ![](screenshots/detail-group-dark.png) |
| Quiet note | Spoofed DHL, DE | Group risky link, dark |
| ![](screenshots/detail-notjudged.png) | ![](screenshots/results-en.png) | ![](screenshots/results-de-dark.png) |
| Not judged | Results list | Results DE dark |
| ![](screenshots/onboarding-0-welcome.png) | ![](screenshots/onboarding-1-warnings-de.png) | ![](screenshots/onboarding-2-contacts.png) |
| Welcome | Warnings (DE) | Contacts (optional) |
| ![](screenshots/onboarding-4-automation.png) | ![](screenshots/onboarding-5-unknown-senders-dark.png) | ![](screenshots/onboarding-6-done.png) |
| Automation steps | Unknown senders trade-off | Honest "Almost done" |
| ![](screenshots/notifications-en.png) | ![](screenshots/notifications-de.png) | ![](AppIcon/AppIcon.appiconset/AppIcon-1024.png) |
| Notification copy EN | Notification copy DE | App icon |

## Handoff 2 (Phase 3, visual polish)

Applies on top of handoff 1. **No API change:** same types, same view initialisers, same `DKMap`. New: `DKTokens`
and `DKAppGlyph(variant:)` (`variant: nil` follows the colour scheme). Integration: (1) pull, (2) swap the icon set (point 6).

Before (Phase 2) → after (Phase 3), iPhone 13, iOS 27.2:

| Before | After | |
|---|---|---|
| ![](screenshots/detail-loud-en.png) | ![](screenshots/phase3/detail-loud-en.png) | Detail, loud |
| ![](screenshots/detail-loud-de-dark.png) | ![](screenshots/phase3/detail-loud-de-dark.png) | Detail, DE dark |
| ![](screenshots/detail-loud-ax3.png) | ![](screenshots/phase3/detail-loud-ax3.png) | Detail, accessibility XXL |
| ![](screenshots/detail-quiet.png) | ![](screenshots/phase3/detail-quiet.png) | Detail, quiet |
| ![](screenshots/results-en.png) | ![](screenshots/phase3/results-en.png) | Results |
| ![](screenshots/results-de-dark.png) | ![](screenshots/phase3/results-de-dark.png) | Results, DE dark |
| ![](screenshots/onboarding-0-welcome.png) | ![](screenshots/phase3/welcome-en.png) | Welcome |
| ![](screenshots/notifications-en.png) | ![](screenshots/phase3/welcome-de-dark.png) | (Welcome, DE dark: glyph follows dark mode) |

More Phase 3 shots in `screenshots/phase3/` (DHL DE, not judged dark, results at AX size, welcome at AX size, DE notifications).

## Handoff 3 (round 2, Sat/Sun night): polish for the video screens

Branch `design` (fast-forwarded to main 43afa83 first, so it merges cleanly). **No API break, no notification copy
change**: `DKCopy.swift` is untouched (title, subtitle, body, action lines are exactly what tonight's real-message
checks used). Only 3 files in `HoldOn/DesignKit/` changed. Integration: pull `design`, build. Nothing to wire.

| File | Change |
|---|---|
| `DKConversationDetailView.swift` | Timeline shows the escalation: each bubble is tinted by its level (quiet amber, loud red, none plain), the connector line fades from one message's level colour to the next, level icons sit in tinted discs (28 pt, scales). "It started here" outline and "New" tag unchanged. Call button: white disc with green phone (stronger affordance). |
| `DKResultsListView.swift` | Loud rows get a solid red disc with a white glyph (fixed #B3001B in both modes so the glyph keeps ≥ 4.5:1 in dark); other states stay tinted. Trailing chevron (HIG: row opens the conversation). |
| `DKOnboardingView.swift` | Automation steps load the real screenshots automatically: `shortcut-<step>.png` (bundle) when no asset name is passed; else the labelled placeholder as before. Shown up to 420 pt high with a hairline border. |

`DKTimelineRow` got one new parameter `nextStatus: DKStatus? = nil` (defaulted, so other callers still compile).

**Shortcuts screenshots:** not in `design/pitch/assets/` at handoff time (only `detail-loud-en.png`, `icon.png`).
To ship them: copy `shortcut-1.png` … `shortcut-5.png` into `HoldOn/DesignKit/Shots/` (synchronized folder, bundled
automatically); step N shows `shortcut-N.png`. No code change needed.

**App icon:** verified in a device build: `Assets.car` holds AppIcon light, dark and tinted (1024), Info.plist has
`CFBundleIconName = AppIcon`. The blank grid on notifications is the iOS icon cache: delete the app and reinstall
(or restart) to refresh.

**Notification strings:** none need to change. Kept as is.

Not changed on purpose: welcome page (already matches the video), hero, architecture, numbers slide (Sunday 08:30).

Screenshots (iPhone 13 simulator, iOS 27.2, DesignKit mock data, harness app in scratch; not the shipped build):

| Before | After | |
|---|---|---|
| ![](screenshots/round2/before-detail.png) | ![](screenshots/round2/after-detail.png) | Detail, first screen |
| | ![](screenshots/round2/after-timeline.png) | Timeline of the 3 messages: quiet, quiet, loud |
| | ![](screenshots/round2/after-detail-dark.png) | Detail, dark |
| ![](screenshots/round2/before-results.png) | ![](screenshots/round2/after-results.png) | Results list |
| | ![](screenshots/round2/after-results-dark.png) | Results, dark |
| ![](screenshots/round2/before-welcome.png) | (unchanged) | Welcome |
| | ![](screenshots/round2/after-automation.png) | Automation steps (placeholders until shortcut-N.png lands) |

## Handoff 4 (round 2b): detail entrance + Settings (picked: B and S1 on `design/round2-options.html`)

Still no notification string change (`DKCopy.swift` untouched). Options canvas: [round2-options.html](round2-options.html).

**Detail entrance (option B "read in order" + timeline reveal)**, in `DKConversationDetailView.swift`. Nothing to wire.
- Only on the **first open of a loud warning** (`DKEntranceMemory`, UserDefaults key `dk.entrance.played`, last 200 ids,
  id = sender + newest message id). Revisits, quiet and grey states: no motion, no haptic.
- t=0: verdict and call button already drawn and tappable; one `.sensoryFeedback(.warning)` haptic; the level triangle
  wiggles once; VoiceOver focus moves to the headline.
- t=150-450 ms: why line and fact chips fade in and rise 8 pt, 70 ms apart.
- t≈700 ms: one nudge on the call button (scale 1.03 + soft green glow). Never loops.
- When the timeline is ≥ 60 % on screen: the "It started here" outline draws once and the signal marks fade in.
- Reduce Motion: no motion, everything already drawn, haptic stays.
- Timeline marks: drawn once the reasons are in and the timeline is ≥ 60 % on screen (checked again after the entrance).
- Demo/recording: launch argument `-dkReplayEntrance` replays it on every open (for the video takes).

**Settings (option S1)**: new `HoldOn/DesignKit/DKSettingsView.swift`. iPhone-Settings look: colour tiles, status on the
right, every row goes to where it is fixed; Privacy footer; "Clear check history" with confirmation; developer tools as
the last row ("Demo build"). EN + DE.

**Main session wiring (`HoldOnApp.swift`, outside DesignKit), replaces the "Developer" wrench button:**

```swift
@State private var showSettings = false
// toolbar: standard gear, icon only, VoiceOver label "Settings"
.toolbar { Button("Settings", systemImage: "gearshape") { showSettings = true } }
.sheet(isPresented: $showSettings, onDismiss: reload) {
    NavigationStack {
        DKSettingsView(state: onboarding, actions: DKSettingsActions(
            requestNotifications: { Task { _ = await Notifier.requestAuthorization(); await refreshPermissions() } },
            openNotificationSettings: { openSettings() },
            requestContacts: { Task { _ = await ContactsProbe.requestAccess(); await refreshPermissions() } },
            addShortcut: { /* open the shared shortcut link */ },
            openSettings: { openSettings() },
            clearHistory: { Task { try? await CheckMessageIntent.history.clearAll(); ResultsStore.clear(); reload() } })
        ) { ContentView() }   // developer tools row; drop the closure to hide it
    }
    .task { await refreshPermissions() }
}
```

| | | | |
|---|---|---|---|
| ![](screenshots/round2/r2b-toolbar.png) | ![](screenshots/round2/r2b-settings.png) | ![](screenshots/round2/r2b-settings-de-dark.png) | ![](screenshots/round2/r2b-entrance-end.png) |
| Gear in the toolbar | Settings | Settings, DE dark | Detail after the entrance (end state) |

Settings rows are honest about what the app can know: Notifications, Time Sensitive and Contacts show their real state
and open where they are fixed; Shortcut shows "Added" only from `shortcutAdded`; Automation and Screen Unknown Senders
can't be read by the app, so they show where to set them (no green status, no fake deep link).

Review (2 agents) of this round found 4 should-fix + 3 nits, all fixed: reasons now start hidden from the first frame
(no flash-then-fade), timeline marks can't stay undrawn (visibility tracked + checked after the entrance), no wiggle
under Reduce Motion, Settings no longer sends Screen Unknown Senders to the wrong page or calls the automation "Added",
German label is Apple's full name, rows stack at accessibility sizes (LabeledContent).

`DKConversationDetailView` now has an explicit `init(detail:onCall:)` with the same signature as before (no call-site change).

## Handoff 5: real Shortcuts screenshots in onboarding

Quân's iOS 27 screenshots (Sat 00:53-00:58) are in `design/pitch/assets/shortcut-1…5.png` (originals; `shortcut-1` has the
Home section name blacked out) and, resized to 1000 px, in `HoldOn/DesignKit/Shots/shortcut-<step>.png`. The synchronized
folder bundles them; `DKOnboardingView` loads `shortcut-<step>` by itself. Nothing to wire.

The real flow differs from the old placeholder steps, so the onboarding automation copy now follows the screenshots
(onboarding copy only; no notification string changed):

| Step | Text (EN) | Screenshot (Shots / assets) |
|---|---|---|
| 1 | Open Shortcuts, tap Automation, then +. | shortcut-1 / shortcut-1 |
| 2 | Choose “When I receive a notification” and pick Messages. | shortcut-2 / shortcut-2 |
| 3 | Tap + next to Messages and add WhatsApp, so one automation covers both. | shortcut-3 / shortcut-5 |
| 4 | Add Hold On’s “Check Message” action. App, Sender, Message, Title and Subtitle fill in from the notification. | shortcut-4 / shortcut-4 |
| 5 | Tap ▶ to test it. A tick means Hold On ran. | shortcut-5 / shortcut-3 |

Header: "One automation for Messages and WhatsApp" (was "One automation per app"). Removed: the "Run Immediately" step
(not visible in the iOS 27 screenshots). **Quân to confirm** iOS 27 doesn't ask for it; if it does, it goes back as step 3.

![](screenshots/round2/r2c-automation.png)

## Handoff 6: setup hub (O2) + home "Needs a look" (H3)

Picked by Quân on [round2-onboarding-home-options.html](round2-onboarding-home-options.html). DesignKit only; no notification
string changed. A 2-agent review found 1 blocker + 4 should-fix + 2 nits, all fixed (no hub loop: finishing depends only on the 3
needed steps; Time Sensitive off is "On · Time Sensitive off", not "not set up"; copy says "can't warn you" vs "can't check";
filter-empty state; ordered seen memory).

**Onboarding (`DKOnboardingView`)**: welcome → **setup hub** (page `DKOnboardingView.hubPage` = 6, replaces the old "done"
page). Each step page (warnings, contacts, shortcut, automation, unknown senders) returns to the hub. Needed: warnings,
shortcut, automation. Recommended: unknown senders (self-reported, "You said done"). Optional: contacts. The hub says
**"Checking is on" only when `automationRan`** (a real intent run) and notifications are allowed; otherwise "Almost done".

**Home (`DKResultsListView`)**: unopened warnings/notes in **"Needs a look (n)"** (warnings first), then Today /
Yesterday / Earlier. Opening a row or swiping "Mark as seen" moves it to its day (seen ids in UserDefaults, no content).
Title menu filter (All / Warnings and notes / Not checked). "Setup not finished" row while needed steps are open.

**Main session wiring (HoldOnApp.swift), required or the hub can never finish:**

```swift
// DKOnboardingState has a new field; set it wherever permissions are refreshed:
onboarding.automationRan = !ResultsStore.load().isEmpty
// refresh on return from Settings / Shortcuts (not only in .task):
.onChange(of: phase) { if phase == .active { Task { await refreshPermissions() } } }

// onboarding actions: new one
openShortcuts: { if let u = URL(string: "shortcuts://") { UIApplication.shared.open(u) } },

// home: pass setup state + reopen the hub
DKResultsListView(rows: entries.map(\.row), onOpen: { path.append($0.id) },
                  setup: onboarding, onOpenSetup: { showSetup = true })
.task { await refreshPermissions() }   // home needs it too now
.sheet(isPresented: $showSetup) {
    DKOnboardingView(state: onboarding, actions: /* same actions, finish: { showSetup = false } */,
                     page: DKOnboardingView.hubPage)
}
```

| | | | |
|---|---|---|---|
| ![](screenshots/round2/r2d-home.png) | ![](screenshots/round2/r2d-home-de-dark.png) | ![](screenshots/round2/r2d-hub.png) | ![](screenshots/round2/r2d-hub-done.png) |
| Home: setup row + Needs a look | Home DE dark | Hub: 1 needed step left | Hub: Checking is on |

## Next design session

Rules: no mocked phone UI in any README or pitch visual (real screenshots from the final build only); copy word for word
from the screenshots, never from the design copy table; commit and push to the `design` branch only (no merges, no pushes
to main: the main session is the only integrator).

1. **Re-render `design/pitch/hero.png` with real screenshots.** Quân puts the final-build screenshots of scenario 1
   (lock-screen loud warning + detail screen) in `design/pitch/assets/`. In `hero.html`, replace the HTML-drawn lock
   screen (`.lock` block) and `assets/detail-loud-en.png` with those two images. Make any copy outside the phones
   (captions, lead, pills) match what the screenshots show, word for word. The main session changed the claim line that
   replaces the generic call line. Run `zsh design/pitch/render.sh` and check the PNG.
2. **Notification copy table in `design/DESIGN.md`.** Add a table per label × EN/DE (title, subtitle, body action line,
   button) built from the shipped strings in `HoldOn/DesignKit/DKCopy.swift`. Read the main session's integrated version
   (origin/main), not this branch's copy, because main may have changed strings. Cross-check against the lock-screen
   screenshot from task 1.
3. **Numbers slide.** When the numbers arrive, fill the `DATA` block at the top of `design/pitch/numbers-slide.html`
   (title, headline, footnote, each row's `values` in column order: base, Hold On, Gemini 3.1 Pro, Gemini 4 Carbon; counts
   with their base, e.g. "32 / 32"), check the "Message data sent off the phone" row, run `render.sh` and check that no
   dashed placeholder is left.

Already settled: contacts in the background check is proven on the locked phone (read at 19:15; scenario 2 logged a
saved-contact claim), so `architecture.png` keeps Contacts as a background check.
