# Setup

Back to [README](../README.md).


Requirements: macOS with Xcode 27, an iPhone on iOS 27 (the prebuilt llama.cpp framework has no simulator slice). For the ML scripts: Python 3.12 with torch, transformers, peft, gguf.

```bash
sh scripts/vendor_llama.sh            # llama.cpp b12728 xcframework -> Vendor/ (release asset llama-b12728-xcframework.zip)
sh scripts/vendor_model.sh <gguf>     # the model GGUF -> HoldOn/Models/ (bundled as a resource; *.gguf is gitignored)
swift test --package-path Packages/HoldOnCore
xcodebuild -project HoldOn.xcodeproj -scheme HoldOn -configuration Release \
  -destination id=<UDID> DEVELOPMENT_TEAM=<TEAM> -allowProvisioningUpdates build
```

The development team is passed on the command line and never stored in the project. The model GGUF is built from the distil labs training output by `ml/merge_convert.py` (merge, convert, Q8_0).

**On the phone:**

1. Open Hold On once. Allow notifications and turn on Time Sensitive. Optional: allow Contacts ("Contacts stay on this phone. We only check whether a stranger claims to be someone you know.").
2. In Settings > Apps > Messages, turn "Filter Unknown Senders" / "Screen Unknown Senders" off. Otherwise unknown senders make no notification. Set notification previews to Always.
3. In Shortcuts, create an automation **"When I receive a notification from Messages"**, set to Run Immediately, with the action **Check Message**:
   - App = Messages
   - Sender = the notification's Sender
   - Message = the notification's Body (one text variable)
   - Title = the notification's Title (carries the number for an unknown sender)
   - Subtitle = the notification's Subtitle
4. Repeat step 3 for WhatsApp (App = WhatsApp).
