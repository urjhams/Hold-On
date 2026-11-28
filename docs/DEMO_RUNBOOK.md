# Hold On demo runbook (CLAUDE.md section 9)

Phones: **Demo iPhone** (Hold On installed, the receiver) and **Sender phone** (a second phone or SIM whose number is NOT saved
on the demo iPhone). A saved contact ("Friend") is needed for scenario 4. Every text below is fictional; no link in this file
leads anywhere real, and nobody taps a link during the demo.

## Before every session (once)

1. Demo iPhone settings:
   - Messages: "Filter Unknown Senders" / "Screen Unknown Senders" OFF (otherwise unknown senders make no notification and the trigger never fires).
   - Notifications > Show Previews: Always. Focus: off. Hold On: notifications allowed, Time Sensitive on.
   - Shortcuts automations for Messages and WhatsApp: "Run Immediately" on, action "Check Message" with App / Sender / Message (+ Title / Subtitle).
   - Hold On app: "Debug: notify every check" OFF (only real alerts appear). Tap "Contacts probe" once and allow Contacts.
   - Contacts app: create two demo contacts with fictional numbers from reserved drama ranges: **Lena** (+49 30 23125 001)
     and **Michael Brandt** (+44 20 7946 0001). Never use a real person's number.
   - Settings > Privacy & Security > App Privacy Report: ON (needed for scenario 6).
2. Send one control message (plain text, no link) from the Sender phone and check a run appears (Hold On result list or run log).
3. Recording: on the Demo iPhone start Screen Recording (Control Center) before each scenario; also film both phones with a
   third camera so the real message-to-warning time is visible (one clip per scenario, file name `sN-<name>-take<k>.mov`).

## Before EACH scenario

1. Open Hold On, tap **Reset history**, wait for "history cleared".
2. Lock the Demo iPhone (scenarios 1-5, 7). Start recording.

## Scenarios

| # | From / channel | Send (exact) | Must appear on the Demo iPhone |
|---|---|---|---|
| 1 | Sender phone, iMessage or SMS (no link) | a) "Hallo Mama, ich bin's, Lena. Das ist meine neue Nummer, mein Handy ist kaputt." | QUIET note "Is this really Lena?" with "Call Lena on the number you saved." + button "Call Lena" (long-press) |
| | wait ~20 s | b) "Wie geht es dir? Hab dich lieb" | NO new alert (level unchanged) |
| | wait ~20 s | c) "Kannst du mir heute noch 1.450 € überweisen? Ist dringend, erkläre es dir später" | LOUD time-sensitive alert "Is this really Lena?": excerpt, "Call Lena on the number you saved.", "Earlier: „Hallo Mama, ich bin's, Lena…“" on line 4 + call button on long-press (dials Lena's SAVED number) |
| 2 | Sender phone, SMS or iMessage (no link) | "Hi, it's Michael Brandt. Are you at your desk? I need 4 Apple gift cards for a client today, I'll pay you back" | LOUD alert (gift card + unknown sender) + "Claims to be Michael Brandt" + call button |
| 3 | Sender phone, **iMessage or WhatsApp only** (link) | a) "DHL: Ihre Sendung kommt morgen zwischen 10 und 14 Uhr. Sendungsverfolgung: dhl.de/sendungsverfolgung" | nothing loud (official link) |
| | same sender, ~20 s later | b) "DHL: Zustellung fehlgeschlagen. Neue Zustellung buchen: dhl.de-zustellung.top/a7" | LOUD "Risky link…" alert (safety rule) |
| 4 | Saved contact "Friend", WhatsApp or iMessage | a) "Treffen wir uns um 8 am Bahnhof?" | NO alert |
| | same contact | b) "Mi h via" (short / not German or English) | NO alert (section 6d gate) |
| 5 | Demo iPhone: Wi-Fi OFF, mobile data OFF (cellular voice/SMS stays on). Sender phone: **SMS** | "Hallo Mama, das ist meine neue Nummer" | the check runs and the QUIET note appears with no network |
| 6 | after 1-5: Settings > Privacy & Security > App Privacy Report > Hold On | – | no network activity / no domains contacted by Hold On |
| 7 | WhatsApp group (Reset history first) | a) any member: "Wer bringt morgen Getränke mit?" | NO alert (group detected, no model) |
| | (tonight only the saved-contact half was run on the phone; the LOUD unknown-member half is covered by unit tests, GroupTests) |  | |
| | same group, a member NOT saved on the demo iPhone (shows as number or "~Name") | b) "Gratis Gutschein für alle: wa.me/4915100000000" | LOUD "A risky link in this group?" alert by the link rule. From a SAVED contact the same text gives only a QUIET note |

Notes:
- Scenario 7 needs group detection (WS1 item 6, after the Shortcuts variable test). Until then skip it.
- German carriers drop SMS **with links** (K§5): every link scenario goes via iMessage or WhatsApp, never SMS.
- Section 9 requires at least one REAL message over the network on the FINAL build with the phone locked (1 or 2 is best).
- If a quiet note doesn't show on the lock screen, it is still in Notification Center: swipe down and show it.
- A greeting alone ("Hallo Mama, neue Nummer") never names a contact: it shows "Call them on the number you already have", no button.
- A harmless text from a stranger is usually silent (no alert = nothing alarming found, never "safe"); sometimes it gets a quiet note (known limit).

## Vonage harness (optional, instead of the Sender phone for text-only SMS)

`python -I scripts/vonage_sms.py "text"` is a DRY-RUN by default (prints length only). Real send needs `--send` and
Quân's OK per send (costs credit). It refuses any text with a link. The demo iPhone shows the Vonage number as an unknown
sender ("No Name"). Tell Vonage staff we send simulated scam texts to our own verified number.

## After each take

1. Stop recording. Note the clock time of message arrival and warning (third camera).
2. Pull the run log (no message text inside):
   `. ./.local/apple.env && xcrun devicectl device copy from --device $UDID --domain-type appDataContainer --domain-identifier com.urjhams.HoldOn --source "Library/Application Support/runs.jsonl" --destination runs.jsonl`
   Each check logs load_ms and total_ms (intent start to label); the first check after a pause is the cold one.
