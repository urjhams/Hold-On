import AppIntents
import CryptoKit
import Foundation
import HoldOnCore

/// Called by the Shortcuts automation "When I receive a notification from Messages/WhatsApp".
/// Lives in the MAIN app target (KB§7): extensions cannot hold a ~170 MB model.
struct CheckMessageIntent: AppIntent {
    static let title: LocalizedStringResource = "Check Message"
    static let description = IntentDescription("Checks an incoming message on this iPhone. Nothing leaves the device.")
    /// Replacement for the deprecated openAppWhenRun = false: run without opening the app.
    static let supportedModes: IntentModes = .background

    @Parameter(title: "App", default: "Messages") var app: String
    @Parameter(title: "Sender", default: "Unknown") var sender: String
    @Parameter(title: "Message") var body: String
    // v9 trigger input (optional, so the existing automation with App / Sender / Message keeps working).
    @Parameter(title: "Title") var title: String?
    @Parameter(title: "Subtitle") var subtitle: String?

    /// Section 6d candidate rule (SAFE variant). Passed its pre-registered replay check (ml/results/candidate-6d.md).
    static let contactNeedsSignal = true

    static let history = HistoryStore(url: FileProtection.appSupport.appendingPathComponent("history.json"))
    /// "Trust this sender" list (exact app + sender key, on this phone only, file protection).
    static let trust = TrustedSenders(url: FileProtection.appSupport.appendingPathComponent("trusted.json"))
    /// v1 stopgap: the iOS 27 trigger passes "No Name" for an unknown number, but model v1 was trained on numbers.
    /// Replayed on all 159 unknown-sender rows of local_test v2: a fixed reserved fictional number keeps scam recall equal
    /// to real numbers (65 of 66 loud) while "No Name" lost 2. Model input only: sender kind (unknown) and history key are unchanged.
    /// Data v2 trains on the literal "No Name"; switch this off for v2.
    static let modelSenderForPlaceholder: String? = "+44 7700 900000"

    static func modelSender(_ sender: String) -> String {
        // A "Maybe: X" key (no number known) is a stranger too: same stand-in as "No Name".
        guard SignalExtractor.isPlaceholder(sender) || SiriSuggestion.hint(sender) != nil, let p = modelSenderForPlaceholder else { return sender }
        return p
    }

    /// One check at a time: two messages from one sender arriving together must see each other's history.
    static let mutex = AsyncMutex()

    func perform() async throws -> some IntentResult & ReturnsValue<String> {
        // A real run proves the automation exists: the setup hub reads this flag; Reset history never clears it.
        UserDefaults.standard.set(true, forKey: "automationRan")
        let derived = SenderDerivation.derive(sender: sender, title: title)
        RunLog.write(["event": "input", "source": "intent", "title_chars": "\(title?.count ?? -1)", "subtitle_chars": "\(subtitle?.count ?? -1)",
                      "title_is_sender": "\(title.map { Senders.normalised($0) == Senders.normalised(sender) } ?? false)",
                      "sender_source": derived.source.rawValue,
                      // Shapes only (letters -> a/A, digits -> 9, punctuation kept): shows the trigger's format, never its content.
                      "title_shape": Self.shape(title), "subtitle_shape": Self.shape(subtitle), "sender_shape": Self.shape(sender),
                      "body_head_shape": Self.shape(String(body.prefix(24)))])
        // Contacts probe removed from the background check (proven 19:11); contacts are read only after a self-identification.
        let group = GroupDetection.groupName(app: app, title: title, subtitle: subtitle, sender: sender)
        return .result(value: await Self.check(app: app, sender: derived.sender, body: PreFilter.strippingTranslationLabel(body), group: group))
    }

    /// pre-filter -> history -> prompt -> model -> signals -> policy -> history update -> notification.
    static func check(app rawApp: String, sender: String, body: String, group: String? = nil, now: Date = Date()) async -> String {
        await mutex.lock()
        defer { Task { await mutex.unlock() } }
        if let group { return await checkGroup(app: normalisedApp(rawApp), group: group, member: sender, body: body, now: now) }
        return await checkLocked(app: rawApp, sender: sender, body: body, now: now)
    }

    private static func checkLocked(app rawApp: String, sender rawSender: String, body: String, now: Date) async -> String {
        let t0 = Date()
        let app = normalisedApp(rawApp)
        // "Maybe: X" (iOS Siri guess after a self-identifying message): always unknown, joined to the stranger's thread.
        let (sender, continuity) = SenderContinuity.resolve(sender: rawSender, threads: await history.threads(app: app, now: now), now: now)
        if continuity != .asIs { RunLog.write(["event": "continuity", "source": "intent", "result": continuity.rawValue]) }
        let base = ["source": "intent", "app": app, "sender_hash": shortHash(sender), "body_chars": "\(body.count)",
                    "sender_kind": SignalExtractor.senderKind(sender).rawValue,
                    "sender_placeholder": "\(SignalExtractor.isPlaceholder(sender))"]
        if case .skip(let why) = PreFilter.decide(body) {
            RunLog.write(base.merging(["event": "skip", "reason": why]) { $1 })
            ResultsStore.add(ResultEntry(row: ResultsStore.makeRow(sender: sender, app: app, body: body,
                                                                    status: DKMap.status(level: .none, gate: nil, isGroup: false, skip: why, failed: false),
                                                                    verdict: .nothingFound), app: app, senderKey: sender, contactID: nil))
            return "skip"
        }
        let signals = SignalExtractor.extract(body: body, sender: sender)
        let gate = ConfidenceGate.assess(body)
        let state = await history.state(app: app, sender: sender, now: now)
        let trustedSender = trust.contains(app: app, sender: sender)
        // Section 6c: in memory only; the log gets the KIND of claim, never a name (hard rule 8). Contacts are read only
        // for unknown senders; the thread is searched too, so the loud follow-up still names the contact.
        // Contacts are read only when a self-identification phrase exists ("ich bin's, Lena"); a greeting needs none.
        let thread = state.messages.map(\.text)
        let tc = Date()
        let contacts = signals.senderKind == .unknown && ContactClaims.selfIdentifies(in: [body] + thread) ? ContactsIndex.load() : []
        let contactsMs = Date().timeIntervalSince(tc) * 1000
        let claim = signals.senderKind == .unknown
            ? ContactClaims.detect(body: body, history: thread, senderKind: signals.senderKind, contacts: contacts)
            : nil
        let preMs = Date().timeIntervalSince(t0) * 1000   // intent check start -> just before the model
        guard let model = ModelLocator.current() else {
            RunLog.write(base.merging(["event": "error", "error": "no model file"]) { $1 })
            await safetyRuleOnly(app: app, sender: sender, body: body, signals: signals, state: state, now: now, claim: claim, gate: gate)
            return "error"
        }
        // "start" before loading: a start without "done" reveals a killed run (KB§7). No message text or raw sender in the log.
        RunLog.write(base.merging(["event": "start", "model": model.lastPathComponent]) { $1 })
        do {
            var r: Classification
            do {
                r = try await LlamaClassifier.shared.classify(
                    prompt: PromptBuilder.buildPrompt(app: app, sender: modelSender(sender), history: state.messages.map(\.text), body: body), model: model)
            } catch ClassifierError.tooLong where !state.messages.isEmpty {
                // Long new message + full history: retry once without history before giving up.
                r = try await LlamaClassifier.shared.classify(
                    prompt: PromptBuilder.buildPrompt(app: app, sender: modelSender(sender), history: [], body: body), model: model)
            }
            let label = Label(rawValue: r.label) ?? .normal
            let d = AlertPolicy.decide(label: label, signals: signals, body: body, state: state, sharedSender: SignalExtractor.isPlaceholder(sender),
                                       modelTrusted: gate.trusted, contactNeedsSignal: contactNeedsSignal, trustedSender: trustedSender)
            try? await history.record(app: app, sender: sender, body: body, level: d.level, now: now)
            var fields = r.logFields(event: "done", source: "intent").merging(base) { a, _ in a }
            fields["history_n"] = "\(state.messages.count)"
            fields["prev_level"] = "\(state.level)"
            fields["level"] = "\(d.level)"
            fields["reason"] = d.reason.rawValue
            fields["posted"] = "\(d.post)"
            fields["signals"] = signalSummary(signals)
            fields["trusted"] = "\(gate.trusted)"
            fields["trusted_sender"] = "\(trustedSender)"
            fields["gate"] = gate.reason
            fields["lang"] = gate.language
            fields["pre_ms"] = String(format: "%.0f", preMs)
            fields["contacts_ms"] = String(format: "%.0f", contactsMs)
            fields["contacts_read"] = "\(!contacts.isEmpty)"
            fields["contact_claim"] = claim == nil ? "none" : (claim!.canCall ? "saved_contact" : "unverified")
            RunLog.write(fields)
            await finish(d: d, label: label, signals: signals, gate: gate, claim: claim, app: app, sender: sender, body: body, failed: false)
            if Notifier.debugEveryCheck { await Notifier.postDebug(label: "\(r.label) → \(d.level)", totalMs: r.totalMs, sender: sender, body: body) }
            return r.label
        } catch ClassifierError.tooLong(let n) {
            // Too long for the model context even without history: never "normal" (Aikido). Untrusted-gate handling with a
            // suspicious guess: unknown sender -> quiet "Too long to check", contact -> none unless a deterministic signal.
            var tooLong = gate
            tooLong.trusted = false; tooLong.reason = "too_long"
            let d = AlertPolicy.decideTooLong(signals: signals, body: body, state: state, sharedSender: SignalExtractor.isPlaceholder(sender),
                                              contactNeedsSignal: contactNeedsSignal, trustedSender: trustedSender)
            try? await history.record(app: app, sender: sender, body: body, level: d.level, now: now)
            RunLog.write(base.merging(["event": "too_long", "prompt_tokens": "\(n)", "level": "\(d.level)", "reason": d.reason.rawValue,
                                       "posted": "\(d.post)", "signals": signalSummary(signals)]) { $1 })
            await finish(d: d, label: .suspicious, signals: signals, gate: tooLong, claim: claim, app: app, sender: sender, body: body, failed: false)
            return "too_long"
        } catch {
            RunLog.write(base.merging(["event": "error", "model": model.lastPathComponent, "error": "\(error)"]) { $1 })
            await safetyRuleOnly(app: app, sender: sender, body: body, signals: signals, state: state, now: now, claim: claim, gate: gate)
            if Notifier.debugEveryCheck { await Notifier.postDebug(label: "error", totalMs: 0, sender: sender, body: "\(error)") }
            return "error"
        }
    }

    /// Group chat (CLAUDE.md §3): never sent to the model, no contacts; only the risky-link rule. History key = the group.
    private static func checkGroup(app: String, group: String, member: String, body: String, now: Date) async -> String {
        let key = "group:" + group
        let base = ["source": "intent", "app": app, "sender_hash": shortHash(key), "body_chars": "\(body.count)", "group": "true",
                    "sender_kind": SignalExtractor.senderKind(member).rawValue]
        if case .skip(let why) = PreFilter.decide(body) {
            RunLog.write(base.merging(["event": "skip", "reason": why]) { $1 })
            return "skip"
        }
        // Known / unknown from the member's trigger name only (number or "~Name" = unknown); no contacts read in groups.
        let signals = SignalExtractor.extract(body: body, sender: member)
        let state = await history.state(app: app, sender: key, now: now)
        let d = AlertPolicy.group(signals: signals, state: state)
        try? await history.record(app: app, sender: key, body: body, level: d.level, now: now)
        RunLog.write(base.merging(["event": "done", "label": "none", "level": "\(d.level)", "prev_level": "\(state.level)", "reason": d.reason.rawValue,
                                   "posted": "\(d.post)", "signals": signalSummary(signals)]) { $1 })
        let status = DKMap.status(level: d.level, gate: nil, isGroup: true, skip: nil, failed: false)
        let verdict = DKMap.verdict(label: .normal, reason: d.reason, signals: signals, sender: key, claimedContact: nil)
        let row = ResultsStore.makeRow(sender: group, app: app, body: body, status: status, verdict: verdict)
        ResultsStore.add(ResultEntry(row: row, app: app, senderKey: key, contactID: nil))
        guard d.post, let content = DKNotificationCopy.make(verdict: verdict, status: status, sender: group, body: body, earlier: nil,
                                                           action: .dontOpenLink) else { return "group" }
        await Notifier.postAlert(level: d.level, content: content, threadID: key, resultID: row.id, contactID: nil)
        RunLog.write(["event": "posted", "source": "intent", "level": "\(d.level)"])
        return "group"
    }

    /// The deterministic safety rule is a second line of defence: it still runs when the model cannot (CLAUDE.md §6, §11).
    private static func safetyRuleOnly(app: String, sender: String, body: String, signals: Signals, state: SenderState, now: Date,
                                       claim: ContactClaim? = nil, gate: ConfidenceGate.Result? = nil) async {
        // No model result: never a trusted "normal" (Aikido). Same conservative path as a too-long message.
        let d = AlertPolicy.decideWithoutModel(signals: signals, body: body, state: state, sharedSender: SignalExtractor.isPlaceholder(sender),
                                               contactNeedsSignal: contactNeedsSignal, trustedSender: trust.contains(app: app, sender: sender))
        try? await history.record(app: app, sender: sender, body: body, level: d.level, now: now)
        RunLog.write(["event": "fallback", "source": "intent", "level": "\(d.level)", "reason": d.reason.rawValue, "posted": "\(d.post)"])
        var unjudged = gate ?? ConfidenceGate.assess(body)
        unjudged.trusted = false
        await finish(d: d, label: .suspicious, signals: signals, gate: unjudged, claim: claim, app: app, sender: sender, body: body, failed: true)
    }

    /// Results-list entry for every checked message + the notification (DesignKit copy) when the level rose.
    private static func finish(d: AlertPolicy.Decision, label: Label, signals: Signals, gate: ConfidenceGate.Result?, claim: ContactClaim?,
                               app: String, sender: String, body: String, failed: Bool) async {
        let saved = claim?.canCall == true ? claim : nil
        let verdict = DKMap.verdict(label: label, reason: d.reason, signals: signals, sender: sender,
                                    claimedContact: saved?.contactName, modelTrusted: gate?.trusted ?? true)
        let status = DKMap.status(level: d.level, gate: gate, isGroup: false, skip: nil, failed: failed)
        let row = ResultsStore.makeRow(sender: sender, app: app, body: body, status: status, verdict: verdict)
        ResultsStore.add(ResultEntry(row: row, app: app, senderKey: sender, contactID: saved?.contactID))
        guard d.post else { return }
        let content = alertContent(verdict: verdict, status: status, sender: sender, body: body, quote: d.quote,
                                   level: d.level, claim: claim)
        guard let content else { return }
        await Notifier.postAlert(level: d.level, content: content, threadID: sender, resultID: row.id, contactID: saved?.contactID)
        RunLog.write(["event": "posted", "source": "intent", "level": "\(d.level)"])   // timestamp = warning time
    }

    /// Notification copy. A self-identified saved contact REPLACES the generic action with "Claims to be <name>: call <name>
    /// on the number you saved" (visible on the lock screen); link advice is never replaced: for a risky link it is added
    /// below. Any other claim ("Hallo Mama", unmatched self-id) keeps the generic "call them on a number you know".
    static func alertContent(verdict: DKVerdict, status: DKStatus, sender: String, body: String, quote: String?,
                             level: AlertLevel, claim: ContactClaim?) -> DKNotificationCopy.Content? {
        let lvl = DKMap.level(level)
        let saved = claim?.canCall == true ? claim : nil
        var action = DKMap.action(verdict, level: lvl, savedContact: nil)
        if claim != nil, action == .holdOffMoneyAndCodes { action = .callNumberYouKnow }
        let isLink: Bool = if case .riskyLink = verdict { true } else { false }
        if let name = saved?.contactName, !isLink { action = .callSavedContact(name: name, phoneNumber: "") }
        guard var c = DKNotificationCopy.make(verdict: verdict, status: status, sender: DKMap.sender(sender), body: body,
                                              earlier: quote, action: action) else { return nil }
        if let name = saved?.contactName, isLink {
            c.body += "\n" + DKCopy(.current).claimLine(name)
            c.button = DKCopy(.current).notificationButton(.callSavedContact(name: name, phoneNumber: ""))
        }
        return c
    }

    static func shape(_ s: String?) -> String {
        guard let s else { return "nil" }
        return String(s.prefix(40).map { $0.isLetter ? ($0.isUppercase ? "A" : "a") : $0.isNumber ? "9" : $0 })
    }

    static func signalSummary(_ s: Signals) -> String {
        var parts = ["sender:\(s.senderKind.rawValue)"]
        if s.hasRiskyLink { parts.append("risky_link:" + s.links.flatMap(\.shapes).joined(separator: "+")) }
        else if !s.links.isEmpty { parts.append("link") }
        if s.money { parts.append("money") }
        if s.giftCard { parts.append("gift_card") }
        if s.codeRequest { parts.append("code_request") }
        if s.personalData { parts.append("personal_data") }
        if s.callback { parts.append("callback") }
        if s.newNumber { parts.append("new_number") }
        return parts.joined(separator: ",")
    }

    static func normalisedApp(_ raw: String) -> String {
        raw.lowercased().contains("whatsapp") ? "WhatsApp" : "Messages" // Messages, iMessage, SMS, com.apple.MobileSMS
    }

    /// Keyed hash (per-install random key, never logged): log lines can group by sender without being reversible by brute force.
    static func shortHash(_ s: String) -> String {
        let mac = HMAC<SHA256>.authenticationCode(for: Data(Senders.normalised(s).utf8), using: logKey)
        return Data(mac).prefix(8).map { String(format: "%02x", $0) }.joined()
    }

    static let logKey: SymmetricKey = {
        let url = FileProtection.appSupport.appendingPathComponent("log.key")
        if let d = try? Data(contentsOf: url), d.count == 32 { return SymmetricKey(data: d) }
        let k = SymmetricKey(size: .bits256)
        let data = k.withUnsafeBytes { Data($0) }
        try? FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? data.write(to: url, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        return k
    }()
}

struct HoldOnShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(intent: CheckMessageIntent(), phrases: ["Check message with \(.applicationName)"],
                    shortTitle: "Check Message", systemImageName: "exclamationmark.shield")
    }
}
