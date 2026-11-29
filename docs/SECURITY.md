# Security

Back to [README](../README.md).

## Aikido scan (Most Secure Build)

The repository was scanned with Aikido and every finding we chose to fix was fixed in PRs #5, #6, #7, #10 and #11 (`fix(security): ...` commits). Final report: 14 open grouped issues (0 critical, 1 high, 9 medium, 4 low; 51 individual), 33 ignored.

![Aikido report](../aikido_scan.png)

Threat model: [THREAT_MODEL.md](THREAT_MODEL.md).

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
