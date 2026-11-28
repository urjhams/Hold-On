# STATE (Hold On, Big Berlin Hack)
Updated: 2026-11-28 ~14:05. Solo. ~45 min behind plan.

## Now
- Stage: M3 full generation RUNNING (submitted 13:46 with Quân's OK, dry-run $3.88).
- Next: when done, download to data/private/full-1, run `python ml/smoke_gate.py data/private/full-1 ml/job/train.jsonl data/private/local_test.jsonl` and report bank link rate (all bank rows), German share, thread share, top 10 repeated senders. Then suspicious-only run (600; dry-run + Quân's OK). If bank-with-link > 50%, propose a no-link phishing top-up (~600) after it. Then M4 cleanup (KA§5) and training.
- App track: A1 done (pending Quân's on-screen confirmation). Next: A2 (CheckMessageIntent in the main target, shortcut, automation, local notification; KB§6-7, §15).
- Baselines (stock Qwen + Gemini on local_test v2) running in a background workflow; results go to ml/results/. Commit and record here when it reports.

## Gates passed
- S0a: .gitignore commit 488482e (only .gitignore); CLAUDE.md and .local/ untracked (git check-ignore proof); cache quick check K§0 pass (venv imports, llama-server /health); distil auth ok (`distil whoami`).
- M1: local_test built before any model run (fixed seed 20261128); seeds + distil_eval + job files; near-dup check 0 pairs; system prompt 230/230 tokens, max full prompt 386 < 512; smoke submitted 13:17.
- S0b: HoldOn.xcodeproj (SwiftUI, iOS 27, bundle com.urjhams.HoldOn), llama.xcframework b12728 linked + Embed & Sign, DEVELOPMENT_TEAM empty in the project; Release build installed on the iPhone 16 Plus and launched (process alive; llama_print_system_info runs at launch). Commit 04cdeeb.
- A1: stock Qwen3-0.6B Q8_0 bundled as a plain resource, mmap (load_mode MMAP), n_ctx 512, GBNF over the 5 labels then greedy, max 8 tokens, GPU with CPU-only fallback, file protection completeUntilFirstUserAuthentication; label produced on the phone (run log: label normal, backend gpu, 317 prompt tokens).
- M2: smoke-1 JOB_SUCCESS 13:24; gate failed 3 checks (see Numbers); Quân read 5 thread rows; smoke-2 skipped by decision.

## Running jobs
- full generation (3000) on seed dataset v4. All IDs in .local/distil-ids.md.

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

## Numbers measured (counts)
- local_test 324 rows: 180 real normals (120 tricky, 60 everyday; 60 with unknown senders); 37 real scams (phishing 7, money_bait 25, suspicious 5); 107 handwritten (21 impersonation, 23 benign-thread rows, 19 hard negatives, 8 genuine-then-spoofed rows, suspicious and scam singles). Labels: normal 226, money_bait 31, suspicious 25, phishing 21, impersonation 21. Sender kinds: unknown 159, contact 146, brand 19.
- train (seeds) 63: imp 11, phish 9, money_bait 10, suspicious 15, normal 18; 11 rows with history. distil_eval 26.
- smoke-1: 156 generated, 155 valid, 1 malformed (empty new message), 0 header repairs, 1 system prompt. Labels: normal 75 (48%), impersonation 27 (17%), phishing 24 (15%), money_bait 21 (14%), suspicious 8 (5%). 45 threads (29%), ~25% German. Bank phishing 5/6 with link (target ~25%); parcel phishing 7/7 with link. 12 near-dup pairs among generated, 0 vs local_test.
- A1 on the iPhone 16 Plus (stock Qwen3-0.6B Q8_0, 317-token prompt, GPU): cold load 766 ms, total 1426 ms; warm load 119-156 ms, prompt 272 ms, total 457 ms; phys_footprint 49-56 MB before load, 172 MB after load, peak 206-207 MB; available ~3.17 GB.
- Spend so far: smoke $0.17; full run $3.88 (dry-run). Balance ~$199.

## Open problems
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
- Build: `. ./.local/apple.env && xcodebuild -project HoldOn.xcodeproj -scheme HoldOn -configuration Release -destination id=$UDID -derivedDataPath build/dd DEVELOPMENT_TEAM=$TEAM -allowProvisioningUpdates build`; install: `xcrun devicectl device install app --device $UDID build/dd/Build/Products/Release-iphoneos/HoldOn.app`; launch: `xcrun devicectl device process launch --device $UDID com.urjhams.HoldOn`.
