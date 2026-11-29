# Size sweep (overnight, branch `exp/size-sweep`): ml/results/size-sweep.md
- Same data, 2/4/6 epochs: Qwen3-1.7B raised MORE loud false alarms than 0.6B at every epoch count (both sets: 23/18/27 vs 17/10/19), 2.4x slower; shipped 0.6B at 4 epochs has the fewest loud false alarms of all six.
- Pitch line the data supports: "the 3x larger Qwen3-1.7B raised more loud false alarms than our 0.6B every time (18 vs 10 at 4 epochs) and ran 2.4x slower." Cost $0.54; distil refused parallel jobs (account limit), ran one at a time.

---

# MORNING (Sunday): design round 2 integration

Branch `integrate-design` (PR into main, NOT merged). `main` = tag `verified-0130` (the build that passed tonight's real-message checks).
Nothing was installed, no SMS sent, no paid job, no package installed.

## What changed for the user

- **Home** (design H3): unopened warnings and notes sit in **"Needs a look (n)"** at the top (warnings first), then Today / Yesterday / Earlier. Opening a row or swiping "Mark as seen" moves it to its day. Filter menu on the title. A "Setup not finished" row shows while a needed setup step is open.
- **Settings** (S1): a gear replaces the Developer wrench. iPhone-Settings look, real permission states, "Clear check history". The old developer tools (Reset history etc.) are the last row, "Demo build".
- **Onboarding** (O2): welcome -> **setup hub**. Needed: warnings, shortcut, automation. Recommended: unknown senders. Optional: contacts. Automation steps show the 5 real iOS 27 Shortcuts screenshots. "Checking is on" only after a real check ran.
- **Detail screen**: timeline tinted by level (quiet amber, loud red), connector fades between levels, stronger call button. First open of a loud warning: haptic, reasons fade in, the call button nudges once (Reduce Motion: none). Launch argument `-dkReplayEntrance` replays it for video takes.
- **Unchanged**: notification text and buttons, the intent, alert policy, HoldOnCore. `git diff verified-0130 -- HoldOn/DesignKit/DKCopy.swift HoldOn/Intents HoldOn/Notifications Packages` is empty.

Wiring added in `HoldOn/HoldOnApp.swift` (handoffs 4 and 6): Settings sheet, setup hub sheet from the home row, `openShortcuts` (shortcuts://), permissions refreshed when the app becomes active. `shortcutAdded` and `automationRan` are persisted (AppStorage), so Reset history does not send you back to "Setup not finished"; `automationRan` turns on with the first stored check.

Checked on the Mac: Release and Debug device builds succeed; HoldOnCore 77/77 tests pass; Swift/Python signals parity OK. NOT checked: anything on the phone.

## On-phone check (10 steps, ~10 min)

1. Install this branch (commands below). Open Hold On: no crash, the home list opens (you are already onboarded, so the welcome screen is skipped).
2. Home: the toolbar shows a gear (Settings), not the wrench. If any warning or note is unopened, "Needs a look (n)" is the top section, warnings first, then Today / Yesterday / Earlier.
3. Home: open a row from "Needs a look", go back: it has moved to its day section. Swipe another row: "Mark as seen" does the same.
4. Home: the title menu filter (All / Warnings and notes / Not checked) changes the list; an empty filter shows its empty state, never "all clear".
5. Detail (scenario 1 thread, if still in history; else re-run it tomorrow): 3-message timeline quiet -> quiet -> loud, bubbles tinted by level, "It started here" on message 1, "New" on message 3.
6. Detail, first open of a loud warning: one haptic, verdict and the green call button are there at once, reasons fade in, the call button nudges once. Tap it: it dials Lena's SAVED number (cancel the call). Open the same warning again: no motion.
7. Settings (gear): Notifications, Time Sensitive and Contacts show their real state; each row opens where it is fixed. "Clear check history" asks first. Last row "Demo build" opens the old developer tools (Reset history, Parity check, Contacts probe).
8. Setup hub: if the home shows "Setup not finished", tap it: the hub lists Needed (warnings, shortcut, automation), Recommended (unknown senders), Optional (contacts). Each step page returns to the hub. "Checking is on" only once a real check ran. (To see onboarding page 1 from scratch: delete and reinstall the app; history and results are lost.)
9. Onboarding automation page: the 5 real iOS 27 Shortcuts screenshots, steps match them. Confirm iOS 27 does not ask for "Run Immediately" (the step was removed).
10. Notifications unchanged: no notification code changed on this branch (DKCopy.swift, intent, Notifier and HoldOnCore are identical to verified-0130). One quick check if you want it: Settings > Demo build > Test notification still posts.

## Known risks

- Not run on a device yet: layout, animation and haptics are only seen in the design session's simulator screenshots.
- `DKCopyChecks` (copy rules) compiles in Debug but has no runner (no app test target); its rules did not change.
- "Shortcut added" is self-reported (the button only records it; there is no shared shortcut link yet); a real check also marks it done.
- The automation steps dropped "Run Immediately"; if iOS 27 asks for it, step 3 needs it back (onboarding copy only).
- Reset history does NOT reopen setup: every intent run sets the persisted `automationRan` flag (UserDefaults), which Reset history never clears. Only a fresh install with no check yet shows "Almost done" / "Setup not finished".
- The detail-entrance memory (UserDefaults `dk.entrance.played`) and seen-memory store only ids, no content.

## Commands

Install the branch to test it:

```zsh
git switch integrate-design
cd ~/Documents/GitHub/Hold-On
set -a; . .local/apple.env; set +a
xcodebuild -project HoldOn.xcodeproj -scheme HoldOn -configuration Release -destination generic/platform=iOS \
  -derivedDataPath build/dd DEVELOPMENT_TEAM=$TEAM -allowProvisioningUpdates build
xcrun devicectl device install app --device "$UDID" build/dd/Build/Products/Release-iphoneos/HoldOn.app
```

**(a) Ship design round 2** (after the 10 steps pass): fast-forward main, push (the PR then shows as merged).

```zsh
git switch main
git merge --ff-only integrate-design
git push origin main
```

**(b) Stay on verified-0130** (if a step fails and there is no time): reinstall main and close the PR.

```zsh
git switch main          # main == verified-0130
cd ~/Documents/GitHub/Hold-On
set -a; . .local/apple.env; set +a
xcodebuild -project HoldOn.xcodeproj -scheme HoldOn -configuration Release -destination generic/platform=iOS \
  -derivedDataPath build/dd DEVELOPMENT_TEAM=$TEAM -allowProvisioningUpdates build
xcrun devicectl device install app --device "$UDID" build/dd/Build/Products/Release-iphoneos/HoldOn.app
gh pr close integrate-design --comment "Staying on verified-0130 for the demo."
```