# STATE (Hold On, Big Berlin Hack)
Updated: 2026-11-28 ~13:10. Solo. ~45 min behind plan.

## Now
- Stage: M3 full generation RUNNING (submitted 13:46 with Quân's OK, dry-run $3.88).
- Next: when done, download to data/private/full-1, run ml/smoke_gate.py and report bank link rate (all bank rows), German share, thread share, top 10 repeated senders. Then suspicious-only run (600, dry-run + OK); if bank-with-link > 50%, propose a no-link phishing top-up (~600). Meanwhile: local_test fixes under Open problems.

## Gates passed
- S0a: .gitignore commit 488482e (only .gitignore); CLAUDE.md and .local/ untracked (git check-ignore proof); cache quick check K§0 pass (venv imports ok, llama-server /health ok); distil auth ok (`distil whoami`).

## Running jobs
- none. IDs: see .local/distil-ids.md.

## Decisions today (with reason)
- Kept GitHub's initial commit (LICENSE, README, Xcode .gitignore): already on origin, rewriting needs a force push (not allowed). The gitignore commit is our first commit; it touches only .gitignore.
- Caches linked, not copied: .local/bbh-cache and .local/bbh-extra are symlinks to ~/Downloads (7.3 GB + 3.1 GB; K§0 paths keep working).
- distil auth check = `distil whoami` (CLI 0.41 has no `auth status`).

- Xcode project hand-written (no xcodegen/tuist): objectVersion 77, synchronized root group HoldOn/, new Swift files need no pbxproj edits. llama.xcframework vendored into gitignored Vendor/ by scripts/vendor_llama.sh (255 MB stays out of the repo).
- Team ID and UDID live in .local/apple.env (never printed into files).
- STATE.md: a helper bug wrote STATE updates to .local/ between 13:25 and 13:46; fixed, root file is the only copy now.

## Numbers measured (counts)
- Mishra & Soni CSV: 5,971 rows (4,844 ham, 638 smishing, 489 spam per K§0).
- local_test handwritten rows: 107 (before real rows are added).

## Open problems
- Spec §7 says "part of the real dataset as seeds"; KA§3 says seeds all synthetic. Spec wins: a few real tricky ham go into seeds (flagged to Quân).
- .local/keys.env not yet created by Quân (needed for Gemini/Vonage later, not for M1).

## Where things are
- Spec: CLAUDE.md (root, gitignored); original .local/HACKATHON_SPEC.md; knowledge .local/KNOWLEDGE.md.
- Raw dataset: data/private/raw/Dataset_5971.csv (unzipped from cache).
- local_test sources: data/private/local_test_handwritten.json.
- distil IDs: .local/distil-ids.md.
