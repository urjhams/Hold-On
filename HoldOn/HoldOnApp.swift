import HoldOnCore
import SwiftUI
import UserNotifications

@main
struct HoldOnApp: App {
    init() {
        FileProtection.applyAtLaunch()
        Notifier.installDelegate()
    }
    var body: some Scene {
        WindowGroup { RootView() }
    }
}

/// Notification tap -> detail screen (design/HANDOFF.md wiring note 2).
@MainActor @Observable final class AppRouter {
    static let shared = AppRouter()
    var openResultID: String?
}

/// Home: onboarding on first launch, then the results list ("Needs a look" first) -> conversation detail.
/// Settings (gear) replaces the old Developer button; developer tools are its last row (design HANDOFF 4 and 6).
struct RootView: View {
    @AppStorage("onboarded") private var onboarded = false
    // Persisted: iOS can't tell the app either fact, and Reset history must not reopen setup.
    @AppStorage("shortcutAdded") private var shortcutAdded = false
    @AppStorage("automationRan") private var automationRan = false
    @State private var entries: [ResultEntry] = []
    @State private var path: [String] = []
    @State private var showSettings = false
    @State private var showSetup = false
    @State private var onboarding = DKOnboardingState()
    @State private var trusted: [DKTrustedRow] = []
    private var router = AppRouter.shared
    @Environment(\.scenePhase) private var phase

    var body: some View {
        Group {
            if !onboarded {
                DKOnboardingView(state: onboarding, actions: onboardingActions(finish: { onboarded = true }))
            } else {
                NavigationStack(path: $path) {
                    DKResultsListView(rows: entries.map(\.row), onOpen: { path.append($0.id) },
                                      setup: onboarding, onOpenSetup: { showSetup = true })
                        .navigationTitle("Hold On")
                        .toolbar { Button("Settings", systemImage: "gearshape") { showSettings = true } }
                        .navigationDestination(for: String.self) { id in DetailScreen(id: id) }
                }
                .sheet(isPresented: $showSettings, onDismiss: reload) {
                    NavigationStack {
                        DKSettingsView(state: onboarding, actions: DKSettingsActions(
                            requestNotifications: { Task { _ = await Notifier.requestAuthorization(); await refreshPermissions() } },
                            openNotificationSettings: { openSettings() },
                            requestContacts: { Task { _ = await ContactsProbe.requestAccess(); await refreshPermissions() } },
                            addShortcut: { shortcutAdded = true; Task { await refreshPermissions() } },
                            openSettings: { openSettings() },
                            clearHistory: {
                                // Also delivered notifications (they show excerpts) and the run log (check metadata).
                                UNUserNotificationCenter.current().removeAllDeliveredNotifications(); RunLog.clear()
                                Task { try? await CheckMessageIntent.history.clearAll(); ResultsStore.clear(); reload() }
                            },
                            removeTrusted: { id in try? CheckMessageIntent.trust.remove(id: id); loadTrusted() }),
                            trusted: trusted
                        ) { ContentView() }   // developer tools row (demo build)
                    }
                    .task { loadTrusted(); await refreshPermissions() }
                }
                .sheet(isPresented: $showSetup, onDismiss: reload) {
                    DKOnboardingView(state: onboarding, actions: onboardingActions(finish: { showSetup = false }), page: DKOnboardingView.hubPage)
                        .task { await refreshPermissions() }
                }
                .onAppear(perform: reload)
                .onChange(of: router.openResultID) { if let id = router.openResultID { reload(); path = [id]; router.openResultID = nil } }
            }
        }
        .task {
            await refreshPermissions()
            // Demo build: in-app replay of the demo scenarios through the real intent pipeline (no SMS).
            if ProcessInfo.processInfo.arguments.contains("-demoscenarios") { _ = await DeviceChecks.demoScenarios(); reload() }
        }
        // Return from Settings / Shortcuts: refresh permissions, the hub and the list.
        .onChange(of: phase) { if phase == .active { reload(); Task { await refreshPermissions() } } }
    }

    private func onboardingActions(finish: @escaping () -> Void) -> DKOnboardingActions {
        DKOnboardingActions(
            requestNotifications: { Task { _ = await Notifier.requestAuthorization(); await refreshPermissions() } },
            openNotificationSettings: { openSettings() },
            requestContacts: { Task { _ = await ContactsProbe.requestAccess(); await refreshPermissions() } },
            addShortcut: { shortcutAdded = true; Task { await refreshPermissions() } },
            openSettings: { openSettings() },
            finish: finish,
            openShortcuts: { if let u = URL(string: "shortcuts://") { UIApplication.shared.open(u) } })
    }

    private func reload() { entries = ResultsStore.load() }
    private func loadTrusted() {
        trusted = CheckMessageIntent.trust.all().map { DKTrustedRow(id: $0.id, sender: DKMap.sender($0.sender) ?? $0.sender, app: DKMap.app($0.app)) }
    }
    private func openSettings() { if let u = URL(string: UIApplication.openSettingsURLString) { UIApplication.shared.open(u) } }

    private func refreshPermissions() async {
        let s = await UNUserNotificationCenter.current().notificationSettings()
        onboarding.notifications = switch s.authorizationStatus { case .authorized: .allowed; case .denied: .denied; case .notDetermined: .notAsked; default: .limited }
        onboarding.timeSensitiveOn = s.timeSensitiveSetting == .enabled
        onboarding.contacts = switch ContactsProbe.status() { case "full": .allowed; case "limited": .limited; case "denied", "restricted": .denied; default: .notAsked }
        // A real intent run proves the automation exists (and so the shortcut too); remembered across Reset history.
        if !ResultsStore.load().isEmpty { automationRan = true }
        onboarding.automationRan = automationRan
        onboarding.shortcutAdded = shortcutAdded || automationRan
    }
}

/// Builds the conversation detail when opened: timeline from the history, saved contact resolved only now (hard rule 8).
struct DetailScreen: View {
    let id: String
    @State private var detail: DKConversationDetail?
    @State private var trust: DKTrust?
    @State private var fromNeedsLook = false

    var body: some View {
        Group {
            if let detail { DKConversationDetailView(detail: detail, trust: trust, fromNeedsLook: fromNeedsLook) }
            else { ProgressView() }
        }
        .task { fromNeedsLook = DKEntranceMemory.takeNeedsLook(id); detail = await Self.build(id); trust = Self.trustOffer(id) }
    }

    /// "Trust this sender": only for the exact app + sender key, never for impersonation, groups or "No Name" / "Maybe: …".
    static func trustOffer(_ id: String) -> DKTrust? {
        guard let e = ResultsStore.entry(id) else { return nil }
        let imp = if case .impersonation = e.row.verdict { true } else { false }
        guard TrustedSenders.canOffer(sender: e.senderKey, isGroup: e.row.isGroup, isImpersonation: imp) else { return nil }
        return DKTrust(trusted: CheckMessageIntent.trust.contains(app: e.app, sender: e.senderKey)) {
            try? CheckMessageIntent.trust.add(app: e.app, sender: e.senderKey)
        }
    }

    static func build(_ id: String) async -> DKConversationDetail? {
        guard let e = ResultsStore.entry(id) else { return nil }
        let msgs = await CheckMessageIntent.history.state(app: e.app, sender: e.senderKey).messages
        var name: String?, number: String?
        if let cid = e.contactID { (name, number) = ContactsIndex.nameAndNumber(id: cid) }
        let last = msgs.last?.text ?? e.row.excerpt
        let signals = SignalExtractor.extract(body: last, sender: e.senderKey)
        let lvl = e.row.status.normalised.level
        let saved = name.flatMap { n in number.map { DKMap.SavedContact(name: n, phoneNumber: $0) } }
        var timeline = DKMap.messages(msgs, sender: e.senderKey)
        if timeline.isEmpty {
            timeline = [DKMessage(id: e.id, text: e.row.excerpt, date: e.row.date, status: e.row.status, isNew: true)]
        }
        return DKConversationDetail(sender: e.row.sender, app: e.row.app, isGroup: e.row.isGroup, status: e.row.status,
                                    verdict: e.row.verdict, facts: DKMap.facts(signals, sender: e.senderKey, isGroup: e.row.isGroup, claimedContact: name),
                                    messages: timeline, action: DKMap.action(e.row.verdict, level: lvl, savedContact: saved))
    }
}

/// A1: classify one hard-coded message with the stock model; show label and timings.
struct ContentView: View {
    // ponytail: hard-coded A1 sample; the intent passes real messages from A2 on.
    static let sample = (app: "WhatsApp", sender: "+49 1534 1234567", history: [String](),
                         body: "Hallo Mama, das ist meine neue Nummer. Kannst du mir heute noch 500 € überweisen? Ist dringend")

    @State private var result: Classification?
    @State private var error: String?
    @State private var running = false
    @State private var notifStatus = ""
    @AppStorage(Notifier.debugKey) private var debugEveryCheck = false
    @State private var checkResult = ""

    var body: some View {
        VStack(spacing: 16) {
            Text("Hold On").font(.largeTitle.bold())
            Text(Self.sample.body).font(.callout).padding().background(.quaternary, in: .rect(cornerRadius: 12))
            Button(running ? "Checking…" : "Classify") { Task { await classify() } }
                .buttonStyle(.borderedProminent).disabled(running)
            if let r = result {
                Text(r.label).font(.title.bold().monospaced())
                Grid(alignment: .leading) {
                    row("backend", r.backend); row("model", r.modelFile)
                    row("load", String(format: "%.0f ms", r.loadMs)); row("total", String(format: "%.0f ms", r.totalMs))
                    row("tokens", "\(r.promptTokens)"); row("footprint peak", String(format: "%.0f MB", r.footprintPeakMB))
                }.font(.caption.monospaced())
            }
            if let error { Text(error).foregroundStyle(.red).font(.caption) }
            Divider()
            Toggle("Debug: notify every check", isOn: $debugEveryCheck).font(.caption)
            HStack {
                Button("Parity check") { Task { checkResult = "running…"; checkResult = await DeviceChecks.parity() } }
                Button("Demo scenarios") { Task { checkResult = "running…"; checkResult = await DeviceChecks.demoScenarios() } }
                Button("Contacts probe") { Task { checkResult = "contacts: " + (await ContactsProbe.requestAccess()) + " · " + (ContactsProbe.probe()["result"] ?? "?") } }
                Button("Reset history") {
                    Task { do { try await CheckMessageIntent.history.clearAll(); ResultsStore.clear(); checkResult = "history cleared" } catch { checkResult = "reset failed: \(error)" } }
                }
            }.buttonStyle(.bordered).font(.caption).disabled(running)
            if !checkResult.isEmpty { Text(checkResult).font(.caption.monospaced()) }
            Text(notifStatus).font(.caption).foregroundStyle(.secondary)
            Button("Test notification") {
                Task { await Notifier.postDebug(label: "test", totalMs: 0, sender: "Hold On", body: "Notifications work."); notifStatus = await Notifier.status() }
            }.buttonStyle(.bordered)
        }
        .padding()
        .task {
            _ = await Notifier.requestAuthorization() // first foreground launch asks; later launches return the stored answer
            notifStatus = await Notifier.status()
            let args = ProcessInfo.processInfo.arguments
            if args.contains("-autorun") { await classify() }
            if args.contains("-paritycheck") { checkResult = await DeviceChecks.parity() }
            if args.contains("-demoscenarios") { checkResult = await DeviceChecks.demoScenarios() }
        }
    }

    private func row(_ k: String, _ v: String) -> some View {
        GridRow { Text(k).foregroundStyle(.secondary); Text(v) }
    }

    private func classify() async {
        running = true; defer { running = false }
        guard let model = ModelLocator.current() else { error = "no model file"; return }
        let s = Self.sample
        let prompt = PromptBuilder.buildPrompt(app: s.app, sender: s.sender, history: s.history, body: s.body)
        RunLog.write(["event": "start", "model": model.lastPathComponent])
        do {
            let r = try await LlamaClassifier.shared.classify(prompt: prompt, model: model)
            result = r; error = nil
            RunLog.write(r.logFields(event: "done", source: "app"))
        } catch {
            self.error = "\(error)"
            RunLog.write(["event": "error", "model": model.lastPathComponent, "error": "\(error)"])
        }
    }
}
