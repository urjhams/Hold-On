# STATE (Hold On, Big Berlin Hack)
Updated: 2026-11-28 ~17:00. Solo. Written for a fresh context: read CLAUDE.md, then this file, then continue from "Next".

## Now
- v9.2 WS1 (19:00-): items 2-3 DONE: intent takes optional Title/Subtitle (sender falls back to Title until WS0(b)); emoji-only / media-only pre-filter; no "DHL: DHL:"; confidence gate 6d (NaturalLanguage, < 3 words or not de/en = untrusted; never raises a level) measured on every test row: 0 scam rows untrusted, 0 loud scams lost (ml/results/gate-6d.md). New deterministic signals: personal data, callback number, "new number" (Swift/Python parity 1104/1104). Item 4 DONE: candidate rule (SAFE variant) PASSED its pre-registered replay (contact-sender normals flagged 14 -> 3 on local_test, 15 -> 5 on fresh_check_v3, both sender forms; loud scams exactly equal; threads 9/9) and is ON (ml/results/candidate-6d.md). Item 5 (contacts probe ONLY) built and installed: "Contacts probe" button asks permission; every intent run logs event=contacts_probe (auth, protected_data, result or exact error, no contact data). Waiting on Quân: tap the button, then one message with the phone LOCKED.
- 19:20: 6d re-checked on all three sender forms incl. the shipping "+44 7700 900000" stand-in (v1 replayed with it on both sets): candidate rule PASS everywhere, gate loses 0 loud scams. Shipping policy on local_test v2: real normals flagged 32 of 180 (contacts 3 of 120, unknown 29 of 60), loud 5, scams loud 72 of 73, threads 9/9, harmless 10/10; fresh_check_v3: 22 of 100 (contacts 5 of 66). Latency for slides = COLD per check (each trigger loads the model): trained model on the iPhone 16 Plus, first check after a pause: load 1.0-1.1 s, intent start to label 1.29-1.47 s (n=5); back-to-back (file cache warm) 0.44-0.57 s. Real message-to-warning time: pending Quân's end-to-end test. First real untrusted checks seen on the phone (WhatsApp contacts, Vietnamese): 5 of 5 -> no alert. docs/DEMO_RUNBOOK.md written; scripts/vonage_sms.py is now dry-run unless --send. Numbers pack + chart re-run ONCE at 21:00 on the final shipping policy. Rule: no installs/downloads without asking Quân (subagents too).
- 19:11 contacts probe PASSED: one Vonage SMS (Quân's OK) -> intent run with contacts auth=full, protected_data=false (phone locked), result=read_ok. Contacts can be read in the locked background intent. 6c features wait for Quân's confirmation. Same run: "No Name" sender, label suspicious, trusted (en), QUIET posted, cold 1.44 s intent start to label. Automation passed no Title/Subtitle yet (title_chars -1).
- KNOWN LIMIT (no model change tonight): a harmless text from an unknown sender can get a QUIET note (the Vonage test text did). This is the unknown-sender weakness: 29 of 60 unknown-sender real normals flagged on local_test v2 (shipping policy), nearly all quiet; loud stays 5 of 180.
- 19:30 sender derivation (HoldOnCore SenderDerivation, 53 tests): if Sender is a placeholder ("No Name") and Title holds a phone number, the number is the sender (own history key, v1 stand-in off automatically); Title used otherwise only if unknown-shaped (email, "~Name"); else "No Name" handling as before. Logged as sender_source. RunLog timestamps now in ms; new "posted" event = warning time; vonage_sms.py prints sent_at_utc. Installed. Waiting on Quân: wire Title/Subtitle into the automation, then one more SMS.
- 21:00 numbers pack (ONCE): every column (base, v1, Gemini 3.1 Pro, Gemini 4 Carbon) through the EXACT shipping policy: safety rule + policy B + confidence gate + SAFE contact rule; v1 in the stand-in form; v1 latency = cold per check 1.29-1.47 s (not warm 498 ms).
- App: trained Qwen3-0.6B v1 Q8_0 is in the app and installed on the phone, with the "No Name" fixes (placeholder = unknown sender, v1 stopgap model sender "+44 7700 900000", shared "No Name" thread: loud always posts + 60-minute history, Reset history button).
- ML: Qwen3-1.7B challenger decided: keep 0.6B. Data v2 trained (2564 rows, +364 generated unknown-sender normals) and judged by the fixed rule: **keep v1** (12 of 16 checks pass; ml/results/v2-decision.md). v2 flags more contact-sender normals on local_test (14 -> 23, check 6) and, with "No Name" senders, more real normals overall (local_test 32 -> 42, fresh_check_v3 27 -> 29). The app keeps v1 + the "+44 7700 900000" stopgap.

## Next (in order)
1. DONE 18:45, verdict keep v1. **v2 pipeline** (main thread: subagents cannot submit paid jobs, the permission check blocks pre-approvals passed through prompts):
   a. When generation is JOB_SUCCESS: `distil dataset download -d data/private/gen-normal-unknown-1 <gen id>`.
   b. Cleanup: `python -I ml/cleanup_v2.py --run data/private/gen-normal-unknown-1` (writes data/private/cleaned-2/, overwriting the no-new-rows version). It keeps ONLY new rows labelled normal from unknown senders with no risky link / money / gift card, dedups against everything (local_test, fresh_check_v3, distil_eval, seeds, v1), shuffles senders, applies the 4 Oma relabels (impersonation -> phishing), applies "No Name" to ~70% of Messages unknown-phone senders, and rebalances with ALL 436 hard negatives protected: old normals are dropped only from everyday chats (>= 150 kept), normal share 32% raised up to at most 38% if needed (then new rows capped). Check its report: labels >= 8%, threads >= 30%, 0 overlap with local_test AND fresh_check_v3, no train row == test row.
   c. Upload data/private/cleaned-2 (4 files only: train.jsonl, test.jsonl, config.yaml, job_description.json) with `distil dataset create --data <dir>`; `distil slm create-from-dataset --dry-run`; train Qwen3-0.6B v2 if <= $1 (approved by Quân).
   d. M5 v2: `python -I ml/merge_convert.py <slm> ~/Downloads/bbh-cache/models/qwen3-0.6b-hf scam-qwen3-0.6b-v2 --q8-only`; model_client system prompt == task_description; `ml/replay_llama.py --parity` on local_test v2 (must be 324/324) -> ml/results/trained-qwen3-0.6b-v2-q8_0.local_test-v2.jsonl. ONLY THEN replay v1 AND v2 on data/private/fresh_check_v3.jsonl and on the "No Name" forms data/private/local_test_v2_nn.jsonl + data/private/fresh_check_v3_nn.jsonl (`--test`); move *.server.log out of ml/results.
   e. Decision: `python -I ml/v2_decision.py` -> ml/results/v2-decision.md. ACCEPTANCE RULE (fixed in advance; every check must pass on BOTH sender forms, original numbers and "No Name", on every set where it applies): v2 replaces v1 only if (1) real normals flagged (full app policy) lower than v1 by >= 3 on BOTH local_test v2 and fresh_check_v3; and on local_test v2: (2) loud scams (real old spam + written scams) not lower than v1 by more than 1, (3) escalation threads final step loud 9/9, (4) rule-written normals flagged rise above v1 by at most 1, (5) harmless threads never flagged >= v1 (7 of 10); and on BOTH local_test v2 and fresh_check_v3: (6) real normals from CONTACT senders flagged rise above v1 by at most 2 (everyday contact chats in training went 301 -> 150; a better total does not excuse it). Report real normals flagged split contact vs unknown for v1 and v2 on both sets. Otherwise keep v1.
   f. If v2 wins: bundle it (scripts/vendor_model.sh models/scam-qwen3-0.6b-v2-Q8_0.gguf), set CheckMessageIntent.modelSenderForPlaceholder = nil (v2 is trained on "No Name"), rebuild device_cases (ml/make_device_cases.py with a Mac replay of v2), on-device parity + demo scenarios, commit.
2. Phone tests with Quân (see Waiting).
3. A4: UI (detail screen, results list, onboarding), real app icon, notification copy fixes. Feature freeze 22:00.
4. Raw video clips per demo scenario (Reset history before each), then an iPhone 13 benchmark (latency, memory).

## Waiting on Quân
- Shortcuts test: does the trigger's Sender yield a phone number (Get Details of Contacts -> Phone Number, or a Title / property of the Sender variable)? If yes: pass the number into Check Message's Sender and update the automation steps.
- One real message from a NON-contact, phone locked -> pull runs.jsonl and show the logged sender_kind / sender_placeholder and the result.
- Check Messages "Filter / Screen Unknown Senders": the iMessage sent ~16:20 never triggered the automation (no intent run logged), while the Vonage SMS did.

## Known issues
- Vonage SMS from the rented UK number shows the +44 sender in Messages, but the notification trigger passes "No Name" (proven from the run-log hash). Unknown senders cannot be told apart unless the number route works (README "Known limits").
- App icon missing (blank placeholder).
- Notification body duplicates brand prefixes ("DHL: DHL: ..."): Notifier builds "<sender>: <excerpt>" and the message already starts with "DHL:". Fix in A4 (drop the sender prefix when the body starts with it).
- Link matcher v2 has no clean rule-alone score (needs a new fresh link set).

## Pitch facts so far (counts, our own Saturday data)
- distil eval (26 rows): base 8/26 -> trained 24/26.
- local_test v2, full policy: trained v1 loud false alarms on real normals 5 of 180 vs Gemini 3.1 Pro 7 (Gemini 4 Carbon 1); real scams loud 32 of 32; written scams 40 of 41; escalation threads 9 of 9.
- Challenger line: "A 3x larger model (Qwen3-1.7B), same data and config, flagged more real normal texts (52 vs 48 of 180) and was 2.4x slower."
- End-to-end finding: the iOS 27 notification trigger passes "No Name" instead of the number for unknown senders; caught on the phone from the run log and fixed (unknown-sender rules restored, shared-thread rules, model trained on "No Name" in v2).
- Fidelity on slides: real scams are old UK prize spam (2004-2012); all German and impersonation rows are written.

## Tonight plan
phone tests -> v2 decision -> A4 UI + icon -> freeze 22:00 -> raw video clips per scenario -> iPhone 13 benchmark.

## Gates passed
- S0a: .gitignore commit 488482e (only .gitignore); CLAUDE.md and .local/ untracked (git check-ignore proof); cache quick check K§0 pass (venv imports, llama-server /health); distil auth ok (`distil whoami`).
- M1: local_test built before any model run (fixed seed 20261128); seeds + distil_eval + job files; near-dup check 0 pairs; system prompt 230/230 tokens, max full prompt 386 < 512; smoke submitted 13:17.
- S0b: HoldOn.xcodeproj (SwiftUI, iOS 27, bundle com.urjhams.HoldOn), llama.xcframework b12728 linked + Embed & Sign, DEVELOPMENT_TEAM empty in the project; Release build installed on the iPhone 16 Plus and launched (process alive; llama_print_system_info runs at launch). Commit 04cdeeb.
- A1: stock Qwen3-0.6B Q8_0 bundled as a plain resource, mmap (load_mode MMAP), n_ctx 512, GBNF over the 5 labels then greedy, max 8 tokens, GPU with CPU-only fallback, file protection completeUntilFirstUserAuthentication; label produced on the phone (run log: label normal, backend gpu, 317 prompt tokens).
- Baselines: prompt parity 324/324 (ml/prompt.py chat_prompt vs llama-server /apply-template); stock Qwen3-0.6B and gemini-3.1-pro-preview each run ONCE over local_test v2, 0 Gemini errors.
- M3 (main part): full generation JOB_SUCCESS 14:39.
- A2 PASSED 14:41 (Quân screenshot): locked phone showed the Time Sensitive "DEBUG: normal · 1.40 s" notification next to the incoming SMS; sender variable arrived ("HoldOn"). Chain: Vonage SMS (alphanumeric sender "HoldOn", text only) -> Shortcuts notification automation -> CheckMessageIntent ran in the background: start + done logged, body length matched exactly (one text variable, no duplication), label normal, total 1405 ms.
- I1 (16:12): trained Qwen3-0.6B v1 Q8_0 bundled (scam-qwen3-0.6b-Q8_0.gguf); on-device prompt parity 17/17 and label parity 17/17 vs the Mac replay of the same GGUF (incl. 3 over-long prompts refused on both); demo scenarios 1-4 through the real intent pipeline 7/7 steps as expected: 1 opener QUIET -> small talk no new alert -> money LOUD quoting the opener; 2 boss gift card LOUD; 3 genuine DHL none -> spoofed DHL (model: normal) LOUD via the safety rule; 4 friend none. ~0.42-0.55 s per check in the app.
- M6 challenger: Qwen3-1.7B trained (pre-approved, $0.19), parity 324/324; §7 rule FAILED (real normals flagged 52 vs 48, loud scams 72 vs 72, 327 vs 136 ms Mac) -> keep Qwen3-0.6B (ml/results/challenger-1.7b-decision.md).
- M4: Qwen3-0.6B trained (JOB_SUCCESS ~15:58); distil eval base 8/26 -> tuned 24/26.
- M5 (0.6B): merged, Q8_0 + Q4_K_M, model_client system prompt == task_description, prompt parity 324/324, local_test replayed once per quantization; link test full chain scored once.
- M3: full + suspicious-only generation done (JOB_SUCCESS 14:39 / ~14:58).
- M4 cleanup: cleaned-1 = 63 seeds + 2301 rows; labels imp 471 / phish 469 / money_bait 309 / suspicious 360 / normal 755 (19.9/19.8/13.1/15.2/31.9%); threads 41.2%; 0 exact and 0 near-dup (max Jaccard 0.587) vs local_test; no train row equals a test row. Training criteria (labels >= 8%, threads >= 30%, 0 overlap, price <= $1) all held -> training submitted.
- A3 (Mac): 34 HoldOnCore tests green after the adversarial review fixes (e14eb1b); generic iOS build OK (no install: phone away). Before that: 31 tests green (pre-filter, history, policy B + safety rule incl. demo scenarios 1-4 with fixed labels, signals on KA§4b examples, prompt parity 10 edge cases); Swift/Python signal parity 3642/3642.
- M2: smoke-1 JOB_SUCCESS 13:24; gate failed 3 checks (see Numbers); Quân read 5 thread rows; smoke-2 skipped by decision.

## Running jobs
- Data v2 generation (~600 unknown-sender normals). IDs in .local/distil-ids.md.

## Decisions today (with reason)
- Kept GitHub's initial commit (LICENSE, README, Xcode .gitignore): already on origin; rewriting needs a force push (not allowed). Our first commit touches only .gitignore.
- Caches symlinked into .local/ (not copied): 10 GB; K§0 paths keep working.
- distil auth check = `distil whoami` (CLI 0.41 has no `auth status`).
- STATE.md lives in the repo root (tracked) so handoff notes are versioned; no IDs or secrets in it. (A helper bug wrote updates to .local/ between 13:25 and 13:46; this file was rewritten in full at 13:55.)
- Spec §7 ("part of the real dataset as seeds") beats KA§3 ("seeds all synthetic"): 3 real tricky ham (Mishra & Soni, CC BY 4.0) are in the seeds.
- 3-agent review before the paid smoke: fixed 1 blocker (callback seed labelled suspicious); callback / premium-number / stranger-opener / fee-less job rules made explicit in task_description and generation instructions; real phishing domains removed from the instructions (shape placeholders); premium numbers randomised per build.
- Generated JSONL (ml/job/*.jsonl) not committed: rebuilt by ml/build_data.py; contains random 0137/0900 numbers.
- smoke-1 fixes: bank scams only 1 in 4 with a link (explicit), never an empty new message, no reused "<brand>-secure" link patterns; label targets suspicious 0.15 / normal 0.32 (teacher gave 48% normal, 5% suspicious).
- smoke-2 skipped (Quân): ~6 bank rows per smoke cannot measure the bank link rate.
- Full-run changes: language mutator [5,5] (smoke-1 ~25% German, target 40-50%); instructions say 50% of rows MUST be threads (smoke-1 29%).
- local_test v2 (13:55, before any model replay): 60 real scams hand-labelled by the task definitions (37 kept, 23 dropped as marketing/ham; LABEL_OVERRIDE in ml/build_data.py); every 3rd real normal gets an unknown sender (60 of 180) so the sender line no longer leaks the label; 4 rows that paraphrased seeds rewritten. Train/test JSONL byte-identical to the uploaded v4 (md5 checked).
- Xcode project hand-written (no xcodegen/tuist): objectVersion 77, synchronized root group HoldOn/ (new Swift files need no pbxproj edits). llama.xcframework vendored into gitignored Vendor/ by scripts/vendor_llama.sh (255 MB stays out of the repo). Team ID and UDID in .local/apple.env.

- llama.cpp b12728 API: use_mmap is gone (llama_model_params.load_mode = LLAMA_LOAD_MODE_MMAP); llama_decode/llama_batch_get_one deprecated, the app uses llama_batch_ext_* + llama_process; llama_process can return before the GPU finishes, so llama_synchronize before timing.
- Real-scam numbers are reported in two separate groups, never merged: real old spam (Mishra & Soni, 2004-2012 UK, mostly premium-rate prize spam, easy) vs written modern scams (handwritten parcel/bank/impersonation/German). Scam recall on slides must say which group.
- devicectl passes app launch arguments only after `--` (`process launch ... com.urjhams.HoldOn -- -autorun`).

- Baseline policy = label only (scam labels loud, suspicious quiet); risky-link and strong-signal rules not applied until the link rule is frozen after the fresh unseen-link test.
- Gemini baseline: gemini-3.1-pro-preview (newest "pro"; gemini-4-* models listed without tier info, not used), thinkingLevel low (lowest allowed), structured output text/x.enum over the 5 labels, temperature 0. Result files hold ids, labels, latency, tokens only (no message text), so they are committed (account is deleted after the event).

- Report rules: every table keeps "real old UK spam" and "written modern scams" as separate rows with a fidelity note; sender assignment documented (real normals: 60 unknown = every 3rd row in fixed-seed order, 120 contact names; real spam: all unknown; written rows as written).

- A2: openAppWhenRun is deprecated since iOS 26; the intent uses its replacement supportedModes = .background. Intent logs no message text and no raw sender (short hash + length) because runs.jsonl is copied off the phone. Debug notifications (every check, Time Sensitive, titled "DEBUG") are A2-only and get replaced by policy B in A3.

- Vonage: VONAGE_FROM_NUMBER left empty; scripts/vonage_sms.py sends from alphanumeric sender "HoldOn" (no number rented). Refuses links (carrier filters). For unknown-NUMBER scenarios a rented virtual number is still needed.

- Family-role senders (Quân's rule): 18 impersonation rows had a bare family-role sender (Mama/Mum/Oma/...); 6 that claim a new or friend's number (contradicts a saved contact) got unique fictional unknown numbers; 12 kept (<= 15, hacked-account/code-relay cases). 4 of the kept (Oma/Grandma relaying a "bank" caller's code) are arguably mislabelled (victim, not impersonator): Quân to decide, not relabelled.
- Link rules: KA§4b table transcribed into Packages/HoldOnCore/Sources/HoldOnCore/Resources/risky_link_rules.json AFTER the fresh unseen-link test was saved (blind build, sha256 recorded in its README). Scored once, rule alone; not tuned.
- A3 structure: pure logic in the local Swift package Packages/HoldOnCore (no llama/UIKit/network) so `swift test` runs on the Mac (no simulator slice for llama). Brand sender IDs count as unknown for the safety rule (no contacts access; IDs can be spoofed). Hallo Mama loud alert quotes the first message whose level rose above none (spec demo text says "quotes the opener": true when the opener is labelled suspicious).

- A3 review (2 adversarial lenses, 16 findings, all fixed): the safety rule now runs even when the model fails or the prompt is too long (retry without history first); level and quote are derived from the 7-day/4-message window (a risky message that ages out lets a later scam alert again); one check at a time (AsyncMutex) so back-to-back messages see each other's history; an unreadable history file is never overwritten; senders normalised (bidi marks) and number-only/empty/"Unknown" senders count as unknown; pre-filter never skips bodies with links/money/gift cards and matches short notices exactly; sender hash in logs is a keyed HMAC; brand-ID alert title "Risky link in a message claiming to be <brand>".

- "No Name" stopgap for v1 (replayed all 159 unknown-sender rows of local_test v2, full policy): original numbers: real normals flagged/loud 34/2 of 60, scams loud 65 of 66, suspicious flagged 25 of 25; literal "No Name": 18/2, 63 of 66, 21 of 25; fixed "+44 7700 900000": 29/2, 65 of 66, 24 of 25 (same label as the original on 149 of 159). Picked the fixed placeholder for v1 (scam recall equal to real numbers). v2 trains on "No Name" and will drop the stopgap if it passes.
- Shared "No Name" sender rules (Quân): loud results always post (no rise rule), quiet keeps the rise rule; the shared history keeps 60 minutes (identified senders 7 days). README "Known limits" states the cost.

- Data v2 work so far (subagent): 4 Oma/Grandma code-relay rows relabelled impersonation -> phishing; hard-negative classifier ml/normal_class.py (436 hard negatives, 301 everyday in v1); "No Name" shuffle on Messages unknown-phone rows (train 391 of 559 + seeds 19 of 27 -> "No Name"); test variants local_test_v2_nn (139 rows changed) and fresh_check_v3_nn (34 changed); scripts ml/cleanup_v2.py, ml/sender_forms.py, ml/v2_decision.py.

## Numbers measured (counts)
- local_test 324 rows: 180 real normals (120 tricky, 60 everyday; 60 with unknown senders); 37 real scams (phishing 7, money_bait 25, suspicious 5); 107 handwritten (21 impersonation, 23 benign-thread rows, 19 hard negatives, 8 genuine-then-spoofed rows, suspicious and scam singles). Labels: normal 226, money_bait 31, suspicious 25, phishing 21, impersonation 21. Sender kinds: unknown 159, contact 146, brand 19.
- train (seeds) 63: imp 11, phish 9, money_bait 10, suspicious 15, normal 18; 11 rows with history. distil_eval 26.
- smoke-1: 156 generated, 155 valid, 1 malformed (empty new message), 0 header repairs, 1 system prompt. Labels: normal 75 (48%), impersonation 27 (17%), phishing 24 (15%), money_bait 21 (14%), suspicious 8 (5%). 45 threads (29%), ~25% German. Bank phishing 5/6 with link (target ~25%); parcel phishing 7/7 with link. 12 near-dup pairs among generated, 0 vs local_test.
- A1 on the iPhone 16 Plus (stock Qwen3-0.6B Q8_0, 317-token prompt, GPU): cold load 766 ms, total 1426 ms; warm load 119-156 ms, prompt 272 ms, total 457 ms; phys_footprint 49-56 MB before load, 172 MB after load, peak 206-207 MB; available ~3.17 GB.
- Baselines on local_test v2 (counts; label-only policy). Stock Qwen3-0.6B Q8_0 / Gemini 3.1 Pro:
  - real old UK spam loud/quiet/none: 5/0/32 vs 32/5/0 of 37; written modern scams: 9/0/32 vs 41/0/0 of 41 (impersonation loud 3 vs 21 of 21); written suspicious flagged 0 vs 20 of 20.
  - real normals flagged/loud: 0/0 vs 26/7 of 180 (tricky 19/7 of 120, everyday 7/0 of 60; contact 8/5 of 120, unknown 18/2 of 60). Written normals flagged: 1 vs 2 of 46.
  - escalation threads final step loud: 1 vs 9 of 9; harmless threads never flagged: 10 vs 8 of 10; spoof threads right: 2 vs 4 of 4. Exact label: 229 vs 295 of 324.
  - stock Qwen collapses to normal (309 of 324), as expected untrained. Gemini latency mean/median/p95 3504/3387/5391 ms; ~302 prompt + 110 thinking tokens per message; cost ~$0.0019/message at assumed list price $2/$12 per M tokens (verify before a slide).
  - Caveat: written rows follow the same definitions as the prompt, so they are easy for Gemini; Gemini's real-text weak spot is suspicious on unknown senders (21 of its 26 false alarms).
- full-1 (3000 target): 3045 generated, 3038 valid, 17 header repairs, 7 malformed (truncated new message). Labels: normal 1115 (36.7%), phishing 672 (22.1%), impersonation 513 (16.9%), money_bait 389 (12.8%), suspicious 349 (11.5%). German 50.5%, threads 35.6% (1081; target 50%), apps WhatsApp 1474 / Messages 1564. Bank phishing 9/97 with link (9%); bank rows all labels: impersonation 0/114, money_bait 2/14, normal 1/87. Parcel phishing 157/169 with link. Scam rows with link 359/1574 (23%). Near-dup pairs among generated 1930 (cleanup); 0 vs local_test.
- full-1 top 10 senders: Sparkasse 137, Mama 103, DHL 77, Rachel 62, Dad 62, Lena 55, a UK fictional number 47, ~Evri Delivery 34, another UK fictional number 32, Papa 32 (teacher copies names and numbers: sender shuffle in cleanup, KA§5 step 6).
- A2 on the phone: intent total 1405 ms (load 770, prompt 569 for 288 tokens), peak footprint 211 MB.
- Vonage: 1 SMS, EUR 0.10; credit left ~21.90.
- Fresh unseen-link test (178 rows), link rule alone: controls 0 of 20 escalated; de 48 of 50 escalated (1 no link detected); intl Unit42 2026-02 smishing 10 of 12; intl Unit42 2025 smishing 49 of 51; intl UK brands 6 of 8; intl Unit42 2026-07 DMV (SMS not stated) 21 of 37 (8 bare hosts on TLDs the matcher does not know: no link detected). Report per region; never tune on it.
- M5, local_test v2, full app policy (policy B + safety rule, matcher v2), trained Qwen3-0.6B Q8_0: real old UK spam loud 32 of 32; written modern scams loud 40 of 41 (1 quiet); real normals flagged 48 of 180, loud 5 of 180 (tricky 34/5 of 120, everyday 14/0 of 60; contact 14/3 of 120, unknown 34/2 of 60); written normals flagged 3 of 46; escalation threads final loud 9 of 9; harmless threads never flagged 7 of 10; spoof threads 4 of 4; exact label 265 of 324. Mac llama-server ~140 ms/message.
- Same, Q4_K_M (373 MB): real normals flagged 41, loud 11 of 180; scams loud 32 + 41; exact 274 of 324. Q8_0 stays (fewer LOUD false alarms).
- Same policy, Gemini 3.1 Pro: real normals flagged 26 / loud 7; Gemini 4 Carbon: 4 / 1; both 32 of 32 + 41 of 41 scams loud. Stock Qwen: 0 / 0 flagged, scams loud 5 + 18.
- Gemini 4 Carbon (default thinking): exact 317 of 324; latency mean 11.3 s, median 5.9 s, p95 42 s; 0 errors, 7 retries.
- Link test full chain (trained Q8_0, matcher v2): controls 1 of 20 loud (4 quiet); de 48 of 50 loud; Unit42 2026-02 10 of 12; Unit42 2025 50 of 51; UK brands 7 of 8; DMV 26 loud + 11 quiet of 37.
- Parallel distil jobs refused on this account ("already running as many jobs as it can at once"); challenger queued after the main job; Qwen3.5-0.8B not attempted.
- Vonage: 2 SMS so far (EUR 0.10 each) + number EUR 1 + EUR 1/month.
- Spend so far: distil smoke $0.17, full run $3.88, suspicious-only $0.78, training 0.6B $0.08, training 1.7B $0.19 (dry-run prices); Gemini baseline ~$0.63 (estimate). distil balance ~$199.

## Open problems
- Unknown senders cannot be told apart unless the Shortcuts Sender variable yields the phone number (Quân testing).
- Real iMessage end-to-end on the trained build not confirmed yet (the iMessage sent ~16:20 never reached the intent).
- Main model weakness: quiet "suspicious" on real normals from unknown senders (34 of 60). Loud false alarms 5 of 180.
- 4 kept family-role rows (Oma/Grandma relaying a bank caller's code) arguably mislabelled impersonation: Quân to decide for the next dataset.
- Vonage: UK mobile number rented 16:05 (EUR 1 setup + EUR 1/month, stored in .local/keys.env). Germany: no numbers via the API. Which sender the German phone shows: Quân to report.
- DEMO SCRIPT (note for Quân, check later): with the trained labels, the "Hallo Mama" opener from an unknown number is itself "suspicious" -> QUIET alert on the opener; the "neue Nummer" small talk is the same level -> NO alert; the money request -> LOUD, quoting the opener. CLAUDE.md §9 scenario 1 says opener no alert / small talk quiet: update the demo script and video narration once the trained model is on the phone.
- Link matcher v2 (after the A3 code review, synthetic inputs): emoji-adjacent links, IDN hosts, userinfo with a scheme, "da.Top" sentence starts, bare dotted quads. The rule-alone link-test score (once, matcher v1, commit 61f9e7c) was NOT re-run; the full-chain score will use v2 and says so. A clean v2 rule score needs a new fresh link set.
- Link matcher misses bare hosts on TLDs outside its list (8 of 37 DMV rows). A fix needs a NEW fresh link set to score on (KB§3b step 6).
- 238 cleaned rows: sender name randomised but the text still uses the old name (spec: replace inside text only for phones/emails).
- A2 gate was run with an SMS (Vonage), not an iMessage; same Messages notification trigger. Re-check with an iMessage during A3 testing.
- App icon is still the blank placeholder (A4).
- Mishra texts contain U+FFFD and &lt;#&gt; artefacts (kept verbatim).
- .local/keys.env template created 14:00 (Gemini, Vonage, optional Tavily/Aikido); Quân fills it.
- Teacher invents phone numbers outside reserved ranges (e.g. 0800/0906 numbers): randomise in M4 cleanup (KA§5 step 6 covers senders only; extend to numbers in bodies).

## Where things are
- Spec CLAUDE.md (gitignored); original .local/HACKATHON_SPEC.md; knowledge .local/KNOWLEDGE.md; distil IDs .local/distil-ids.md; team/UDID .local/apple.env.
- ml/prompt.py: written reference of the user turn (parity source for the app). ml/build_data.py: splits, hand labels, near-dup check. ml/token_count.py: prompt budget. ml/smoke_gate.py: gate + review samples for any generation download.
- ml/src/*.json: seed and distil_eval sources. ml/job/: dataset dir uploaded to distil (v4). ml/configs/: smoke, full, suspicious-only.
- data/private/ (gitignored): raw CSV, local_test.jsonl, local_test_handwritten.json, splits.json, smoke-1/ download.
- App: HoldOn/ (sources), HoldOn.xcodeproj, Vendor/llama.xcframework (gitignored; run scripts/vendor_llama.sh after clone), build output build/dd (gitignored).
- A1 code: HoldOn/Inference/ (PromptBuilder: the only prompt builder, port of ml/prompt.py; LlamaClassifier; ModelLocator: Documents .gguf wins over the bundle), HoldOn/Support/ (Memory, FileProtection, RunLog -> Application Support/runs.jsonl). Model: scripts/vendor_model.sh clones the stock GGUF into HoldOn/Models/ (gitignored). Read the run log: `xcrun devicectl device copy from --device $UDID --domain-type appDataContainer --domain-identifier com.urjhams.HoldOn --source "Library/Application Support/runs.jsonl" --destination runs.jsonl`.
- A2 code: HoldOn/Intents/CheckMessageIntent.swift (intent + AppShortcutsProvider), HoldOn/Notifications/Notifier.swift (permission, delegate, debug post), HoldOn/HoldOn.entitlements (time-sensitive).
- Build: `. ./.local/apple.env && xcodebuild -project HoldOn.xcodeproj -scheme HoldOn -configuration Release -destination id=$UDID -derivedDataPath build/dd DEVELOPMENT_TEAM=$TEAM -allowProvisioningUpdates build`; install: `xcrun devicectl device install app --device $UDID build/dd/Build/Products/Release-iphoneos/HoldOn.app`; launch: `xcrun devicectl device process launch --device $UDID com.urjhams.HoldOn`.
