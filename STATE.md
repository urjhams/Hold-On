# STATE (Hold On, Big Berlin Hack)
Updated: 2026-11-28 ~16:45. Solo.

## Now
- URGENT finding handled: the iOS 27 notification trigger passes the literal "No Name" as Sender for an unknown number (proven from the run-log hash of the UK test SMS). Fixed: placeholders count as UNKNOWN (safety rule + strong signal fire); v1 stopgap model sender "+44 7700 900000" for placeholders; shared "No Name" thread: loud always posts, 60-minute history; Reset history button. All installed on the phone.
- WAITING for Quân: (1) Shortcuts test whether the Sender variable carries a phone number (steps in the chat); (2) one real end-to-end message from an unknown sender, phone locked (the earlier iMessage never reached the intent: no run logged).
- ML: 1.7B challenger decided (keep 0.6B). Data v2: generation of ~600 unknown-sender normals submitted by the main thread (16:55, $0.78, Quân's pre-approval; the subagent's submit was blocked by the permission check). Next: cleanup_v2 with the new rows -> upload -> train 0.6B v2 (pre-approved <= $1) -> M5 -> ml/v2_decision.py.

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
- Qwen3-1.7B challenger training (IDs in .local/distil-ids.md).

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
