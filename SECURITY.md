# Security

Hold On checks messages on the iPhone. Nothing leaves the device. This file lists what protects that promise and what a
repository scan (Aikido) does and does not cover.

## Reporting

Open a GitHub issue without exploit details and ask for a private contact.

## The app

- **No network code.** The app target and HoldOnCore contain no URLSession, URLRequest, Network framework or web sockets
  (`rg "URLSession|URLRequest|NWConnection|WebSocket" HoldOn Packages` finds nothing). The model is bundled; nothing is
  downloaded at runtime. The only URLs the app opens are `tel:` (call a saved contact), `shortcuts://` and iOS Settings.
- **Data at rest.** History, results and the model use file protection
  `completeUntilFirstUserAuthentication` (readable by the background check once the phone was unlocked after a restart).
- **Contacts** are read-only, matched in memory, never stored, logged or put in the model prompt (only an opaque contact
  identifier is kept, resolved when the user opens a warning).
- **Run log** (on the phone) holds no message text, no raw sender and no contact data: hashes, counts, shapes and timings.

## Dependencies

| Component | How it gets in | Scanned by Aikido |
|---|---|---|
| Swift: HoldOnCore | local Swift package in this repo, no dependencies | yes (source) |
| Swift: remote packages | none (the Xcode project has no remote package references, so there is no Package.resolved) | n/a |
| llama.cpp | prebuilt xcframework, vendored at build time (see below) | **no** |
| Python (Mac evaluation scripts only, never in the app) | `ml/requirements.txt`, exact pins | yes (lockfile) |

### llama.cpp (vendored, not scanned)

- Version: tag **b12728**, the official release asset `llama-b12728-xcframework.zip` from
  https://github.com/ggml-org/llama.cpp/releases/tag/b12728 (MIT). Slices: ios-arm64 and macos-arm64_x86_64.
- Not committed: `scripts/vendor_llama.sh` copies it into `Vendor/` (git-excluded) before a build.
- SHA-256 of the copy this app is built with:
  - `ios-arm64/llama.framework/llama` (the binary inside the app): `1e61d21e0588b7c4d77dfc74808811b42ca931228731bb26c7414bf3a52a71ed`
  - `macos-arm64_x86_64/llama.framework/Versions/A/llama`: `ef7d2a99998b4d809a6fd03fb2e17ef58a86a056aa2a40ee3a1f6d00dfbe6ff5`
  - `Info.plist`: `dbc9374459536f5341f39ef9ae14dbe8265d67114b95832ff260cc43675d9569`
  - whole tree (`cd Vendor && find llama.xcframework -type f ! -name .DS_Store | LC_ALL=C sort | xargs shasum -a 256 | shasum -a 256`):
    `25d5be9a9f42d3b09a312391c8be707209b00966a60cfbdbf14aad8d780bffcc`
- The release zip itself was not kept, so its own checksum is not recorded here; compare against the digest GitHub shows on the
  release page.
- Model input is bounded before it reaches llama.cpp: n_ctx 512, a grammar that allows only the 5 labels, at most 8 output tokens.

## Secrets

- API keys (distil labs, Gemini, Vonage), Apple team ID, device ID, distil job IDs and rented phone numbers live only in
  `.local/`, which is git-ignored. Scripts load them at runtime and never print them.
- Models (`*.gguf`), private test data (`data/private/`) and build output are git-ignored too.
- **Pre-push secret scan:** before every push, every commit in the push range is scanned for the values in `.local/`
  (keys, IDs, numbers, with and without spaces or a leading +), every distil ID, email addresses, phone-number shapes and
  forbidden paths (`.local/`, `models/`, `data/private/`, `out/`, `*.gguf`, `CLAUDE.md`). A push happens only with zero hits.
  Aikido's secret scanning on the public repository is the second check.
