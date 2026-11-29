import SwiftUI

/// Actions the app wires up for Settings (DesignKit never calls system APIs itself).
struct DKSettingsActions {
    var requestNotifications: () -> Void = {}
    var openNotificationSettings: () -> Void = {}   // Time Sensitive lives in Settings › Notifications › Hold On
    var requestContacts: () -> Void = {}
    var addShortcut: () -> Void = {}
    var openSettings: () -> Void = {}               // Hold On's page in Settings (notifications, contacts)
    var clearHistory: () -> Void = {}
    var removeTrusted: (String) -> Void = { _ in }   // DKTrustedRow.id
}

/// Settings (round 2, option S1): looks like iPhone Settings. Grouped list, colour tiles, status on the right.
/// Each row goes to the place where that item is fixed. Present it in a sheet from a `gearshape` toolbar button:
///
///     .toolbar { Button("Settings", systemImage: "gearshape") { showSettings = true } }
///     .sheet(isPresented: $showSettings) { NavigationStack { DKSettingsView(state: s, actions: a) { ContentView() } } }
struct DKSettingsView<Developer: View>: View {
    var state: DKOnboardingState
    var actions = DKSettingsActions()
    /// Senders the user marked genuine on a detail screen (on this phone only).
    var trusted: [DKTrustedRow] = []
    /// Demo build only: the developer tools screen, shown as the last row. Pass nothing to hide the row.
    @ViewBuilder var developer: () -> Developer

    @Environment(\.dkLanguage) private var lang
    @Environment(\.dismiss) private var dismiss
    @State private var confirmClear = false
    private func t(_ en: String, _ de: String) -> String { lang == .de ? de : en }

    var body: some View {
        List {
            Section {
                row("bell.badge.fill", .red, t("Notifications", "Mitteilungen"), value(state.notifications)) {
                    state.notifications == .notAsked ? actions.requestNotifications() : actions.openSettings()
                }
                row("clock.badge.exclamationmark.fill", .orange, t("Time Sensitive", "Dringliche Mitteilungen"),
                    state.timeSensitiveOn ? (t("On", "Ein"), true) : (t("Off", "Aus"), false), action: actions.openNotificationSettings)
                row("person.crop.circle.fill", .gray, t("Contacts", "Kontakte"), value(state.contacts)) {
                    state.contacts == .notAsked ? actions.requestContacts() : actions.openSettings()
                }
                // Only the shortcut is known to the app; the automation can't be detected, so no green status for it.
                row("square.stack.3d.up.fill", .indigo, t("Shortcut", "Kurzbefehl"),
                    state.shortcutAdded ? (t("Added", "Hinzugefügt"), true) : (t("Add", "Hinzufügen"), false),
                    action: state.shortcutAdded ? nil : actions.addShortcut)
                row("gearshape.2.fill", .gray, t("Automation", "Automation"), ("", false),   // where to set it up is in the detail line; no fake status
                    detail: t("Shortcuts › Automation › Notification", "Kurzbefehle › Automation › Mitteilung"))
                // iOS doesn't tell apps this setting and can't deep-link to it: state what it must be and where it is.
                row("message.fill", .green, t("Screen Unknown Senders", "Unbekannte Absender:innen überprüfen"),
                    (t("Off", "Aus"), false),
                    detail: t("Settings › Apps › Messages", "Einstellungen › Apps › Nachrichten"))
            } header: {
                Text(t("What Hold On needs", "Was Hold On braucht"))
            } footer: {
                Text(t("Contacts are optional. Without them Hold On still warns you; you just won’t get the call button.",
                       "Kontakte sind optional. Ohne sie warnt Hold On trotzdem, nur ohne Anruf-Taste."))
            }

            Section {
                Label {
                    LabeledContent(t("On-device checks", "Prüfung auf dem Gerät"), value: t("Always", "Immer"))
                } icon: { DKSettingsTile(symbol: "lock.fill", color: DKTokens.Palette.brand) }
            } header: {
                Text(t("Privacy", "Datenschutz"))
            } footer: {
                Text(t("Messages are checked on this iPhone. Nothing is sent anywhere.",
                       "Nachrichten werden auf diesem iPhone geprüft. Nichts wird verschickt."))
            }

            Section {
                NavigationLink { DKTrustedSendersView(rows: trusted, remove: actions.removeTrusted) } label: {
                    LabeledContent {
                        Text("\(trusted.count)")
                    } label: {
                        Label { Text(t("Trusted senders", "Vertraute Absender")) } icon: { DKSettingsTile(symbol: "checkmark.seal.fill", color: .green) }
                    }
                }
            } footer: {
                Text(t("Senders you marked as genuine get fewer warnings. Risky links and requests for codes or passwords are still flagged. Stored only on this iPhone.",
                       "Als echt markierte Absender bekommen weniger Warnungen. Riskante Links und Fragen nach Codes oder Passwörtern werden weiter gemeldet. Nur auf diesem iPhone gespeichert."))
            }

            Section(t("History", "Verlauf")) {
                Button(t("Clear check history", "Prüfverlauf löschen"), role: .destructive) { confirmClear = true }
                    .confirmationDialog(t("Clear check history?", "Prüfverlauf löschen?"), isPresented: $confirmClear, titleVisibility: .visible) {
                        Button(t("Clear", "Löschen"), role: .destructive, action: actions.clearHistory)
                    } message: {
                        Text(t("Recent checks and conversation timelines are removed from this iPhone.",
                               "Letzte Prüfungen und Gesprächsverläufe werden von diesem iPhone entfernt."))
                    }
            }

            if Developer.self != EmptyView.self {
                Section(t("Demo build", "Demo-Version")) {
                    NavigationLink { developer() } label: {
                        Label { Text(t("Developer tools", "Entwickler-Werkzeuge")) } icon: { DKSettingsTile(symbol: "hammer.fill", color: .gray) }
                    }
                }
            }
        }
        .listStyle(.insetGrouped)
        .navigationTitle(t("Settings", "Einstellungen"))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar { ToolbarItem(placement: .confirmationAction) { Button(t("Done", "Fertig")) { dismiss() } } }
    }

    private func value(_ p: DKPermission) -> (String, Bool) {
        switch p {
        case .allowed: (t("On", "Ein"), true)
        case .limited: (t("Limited", "Eingeschränkt"), true)
        case .denied: (t("Off", "Aus"), false)
        case .notAsked: (t("Not set", "Nicht festgelegt"), false)
        }
    }

    /// One row: tile + title (+ where-to-find-it line) and a status. With an action it is a button with a chevron;
    /// without one it is plain information. LabeledContent stacks title and status at accessibility text sizes.
    @ViewBuilder
    private func row(_ symbol: String, _ color: Color, _ title: String, _ v: (String, Bool),
                     detail: String? = nil, action: (() -> Void)? = nil) -> some View {
        let content = LabeledContent {
            HStack(spacing: 6) {
                if !v.0.isEmpty { Text(v.0).foregroundStyle(v.1 ? DKTokens.Palette.success : DKTokens.Palette.neutral) }
                if action != nil {
                    Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(.tertiary)
                        .accessibilityHidden(true)
                }
            }
        } label: {
            Label {
                Text(title).foregroundStyle(.primary)
                if let detail { Text(detail) }
            } icon: { DKSettingsTile(symbol: symbol, color: color) }
        }
        if let action {
            Button(action: action) { content }
                .tint(.primary)   // List tints button labels with the accent colour; Settings rows are plain text
                .accessibilityLabel("\(title), \(v.0)")
        } else {
            content.accessibilityElement(children: .combine)
        }
    }
}

extension DKSettingsView where Developer == EmptyView {
    init(state: DKOnboardingState, actions: DKSettingsActions = DKSettingsActions()) {
        self.init(state: state, actions: actions) { EmptyView() }
    }
}

/// iOS Settings-style icon tile: white SF Symbol on a rounded colour square. Scales with Dynamic Type.
struct DKSettingsTile: View {
    var symbol: String
    var color: Color
    @ScaledMetric(relativeTo: .body) private var side: CGFloat = 29
    var body: some View {
        Image(systemName: symbol)
            .font(.system(size: side * 0.55, weight: .semibold))
            .foregroundStyle(.white)
            .frame(width: side, height: side)
            .background(color.gradient, in: .rect(cornerRadius: side * 0.24, style: .continuous))
            .accessibilityHidden(true)
    }
}

#Preview("Settings · EN") {
    NavigationStack {
        DKSettingsView(state: .init(notifications: .allowed, timeSensitiveOn: true, contacts: .denied, shortcutAdded: true)) {
            Text("Developer tools")
        }
    }
}
#Preview("Settings · DE · dark") {
    NavigationStack { DKSettingsView(state: .init()) }.environment(\.dkLanguage, .de).preferredColorScheme(.dark)
}

/// Settings › Trusted senders: the list, swipe or tap Remove to stop trusting a sender.
struct DKTrustedSendersView: View {
    @State var rows: [DKTrustedRow]
    var remove: (String) -> Void
    @Environment(\.dkLanguage) private var lang
    private func t(_ en: String, _ de: String) -> String { lang == .de ? de : en }

    var body: some View {
        List {
            ForEach(rows) { r in
                LabeledContent {
                    Button(t("Remove", "Entfernen"), role: .destructive) { drop(r.id) }.buttonStyle(.borderless)
                } label: {
                    Text(r.sender)
                    Text(DKCopy(lang).appName(r.app))
                }
            }
            .onDelete { idx in idx.map { rows[$0].id }.forEach(drop) }
        }
        .overlay {
            if rows.isEmpty {
                ContentUnavailableView(t("No trusted senders", "Keine vertrauten Absender"), systemImage: "checkmark.seal",
                                       description: Text(t("Open a check and tap \"This is genuine\" to trust its sender.",
                                                           "Öffne eine Prüfung und tippe auf „Das ist echt“, um dem Absender zu vertrauen.")))
            }
        }
        .navigationTitle(t("Trusted senders", "Vertraute Absender"))
    }

    private func drop(_ id: String) { remove(id); rows.removeAll { $0.id == id } }
}
