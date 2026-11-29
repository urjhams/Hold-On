import SwiftUI
import UIKit

/// Actions the app wires up. DesignKit itself never calls system APIs except for opening URLs it is handed.
struct DKOnboardingActions {
    var requestNotifications: () -> Void = {}
    var openNotificationSettings: () -> Void = {}   // Time Sensitive + "Show Previews: Always" live in Settings
    var requestContacts: () -> Void = {}
    var addShortcut: () -> Void = {}                // opens the shared shortcut link
    var openSettings: () -> Void = {}
    var finish: () -> Void = {}
    var openShortcuts: () -> Void = {}            // shortcuts:// (automation page)
}

/// Onboarding: welcome, warnings (notifications + Time Sensitive), contacts (optional), shortcut, automation,
/// unknown-senders filter, done. One topic per page; every optional step has a real "Not now".
struct DKOnboardingView: View {
    var state: DKOnboardingState
    var actions = DKOnboardingActions()
    /// Screenshots for the automation steps (asset names), in step order. Missing ones show a labelled placeholder.
    var automationShots: [String?] = []
    @State var page = 0
    @AppStorage("dk.unknownSendersDone") private var unknownSendersDone = false   // self-reported: iOS doesn't tell apps

    @Environment(\.dkLanguage) private var lang
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @AccessibilityFocusState private var headerFocused: Bool
    private func t(_ en: String, _ de: String) -> String { lang == .de ? de : en }

    var body: some View {
        VStack(spacing: 0) {
            ScrollView {
                content
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(24)
            }
            .id(page)   // each page starts at the top
            .scrollBounceBehavior(.basedOnSize)
            footer
        }
        .background(DKTokens.Palette.background)
        .tint(DKTokens.Palette.brand)
        .animation(reduceMotion ? nil : .default, value: page)
        .onChange(of: page) { headerFocused = true }   // VoiceOver reads the new page's title
    }

    @ViewBuilder private var content: some View {
        switch page {
        case 0: welcome
        case 1: notifications
        case 2: contacts
        case 3: shortcut
        case 4: automation
        case 5: unknownSenders
        default: hub
        }
    }

    // MARK: Pages

    private var welcome: some View {
        VStack(alignment: .leading, spacing: DKTokens.Space.xl) {
            DKAppGlyph().frame(width: 96, height: 96)
                .shadow(color: DKTokens.Palette.brand.opacity(0.25), radius: 12, y: 6)
            VStack(alignment: .leading, spacing: DKTokens.Space.m) {
                Text(t("Hold on.\nIs that really Mum?", "Moment mal.\nIst das wirklich Mama?"))
                    .font(DKTokens.Typeface.display).accessibilityAddTraits(.isHeader)
                    .accessibilityFocused($headerFocused)
                Text(t("Hold On checks new messages for scam signs and warns you within seconds.",
                       "Hold On prüft neue Nachrichten auf Betrugszeichen und warnt Sie innerhalb von Sekunden."))
                    .font(.title3)
            }
            VStack(alignment: .leading, spacing: DKTokens.Space.l) {
                point("lock.fill", t("Everything happens on this iPhone. No message ever leaves it, and it works offline.",
                                 "Alles passiert auf diesem iPhone. Keine Nachricht verlässt es, und es funktioniert auch ohne Internet."))
            point("bubble.left.and.text.bubble.right", t("Works with Messages and WhatsApp, in German and English.",
                                                         "Funktioniert mit der App „Nachrichten“ und mit WhatsApp, auf Deutsch und Englisch."))
                point("phone.fill", t("When something looks wrong, it tells you the one thing to do next.",
                                      "Wenn etwas nicht stimmt, sagt Hold On Ihnen, was Sie als Nächstes tun sollten."))
            }
            .padding(DKTokens.Space.l)
            .background(DKTokens.Palette.surface, in: .rect(cornerRadius: DKTokens.Radius.card, style: .continuous))
        }
    }

    private var notifications: some View {
        VStack(alignment: .leading, spacing: 20) {
            header("bell.badge.fill", t("Allow warnings", "Warnungen erlauben"),
                   t("Hold On can only warn you with a notification. This is what a warning looks like:",
                     "Hold On kann Sie nur per Mitteilung warnen. So sieht eine Warnung aus:"))
            DKNotificationBanner(content: DKMock.sampleNotification(lang), loud: true, isExample: true)
            if state.notifications == .denied {
                Text(t("Notifications are off. Turn them on in Settings, or Hold On can’t warn you.",
                       "Mitteilungen sind aus. Schalten Sie sie in den Einstellungen ein, sonst kann Hold On Sie nicht warnen."))
                    .font(.headline).foregroundStyle(DKTheme.loud)
            }
            status(state.notifications == .allowed, t("Notifications allowed", "Mitteilungen erlaubt"))
            Text(t("Turn on Time Sensitive, so urgent warnings get through Do Not Disturb and other Focus modes. Quiet notes never interrupt you.",
                   "Schalten Sie „Dringliche Mitteilungen“ ein, damit wichtige Warnungen auch bei „Nicht stören“ oder einem anderen Fokus ankommen. Leise Hinweise stören Sie nie."))
            status(state.timeSensitiveOn, t("Time Sensitive on", "Dringliche Mitteilungen eingeschaltet"))
            Text(t("Set Settings › Notifications › Hold On › Show Previews to Always, so you can read a warning on the lock screen. Only Hold On’s warnings are affected.",
                   "Stellen Sie unter Einstellungen › Mitteilungen › Hold On › „Vorschauen zeigen“ die Option „Immer“ ein, damit Sie Warnungen auf dem Sperrbildschirm lesen können. Das gilt nur für Hold On."))
        }
    }

    private var contacts: some View {
        VStack(alignment: .leading, spacing: 20) {
            header("person.crop.circle", t("Contacts (optional)", "Kontakte (optional)"),
                   t("Contacts stay on this phone. We only check whether a stranger claims to be someone you know.",
                     "Kontakte bleiben auf diesem iPhone. Wir prüfen nur, ob sich eine fremde Person als jemand ausgibt, den Sie kennen."))
            Text(t("Then the warning screen can offer one button: “Call Lena on the number you saved”.",
                   "Dann kann der Warnbildschirm eine Taste anbieten: „Lena unter der gespeicherten Nummer anrufen“."))
            Text(t("Without it, Hold On still warns you. You just won’t get the call button.",
                   "Ohne Zugriff warnt Hold On trotzdem, nur ohne den Anruf-Knopf."))
                .foregroundStyle(DKTheme.neutral)
            status(state.contacts == .allowed || state.contacts == .limited, t("Contacts allowed", "Kontakte erlaubt"))
        }
    }

    private var shortcut: some View {
        VStack(alignment: .leading, spacing: 20) {
            header("square.stack.3d.up.fill", t("Add the Hold On shortcut", "Hold-On-Kurzbefehl hinzufügen"),
                   t("iPhone’s Shortcuts app starts the check when a message arrives. First add our shortcut.",
                     "Die Kurzbefehle-App startet die Prüfung, wenn eine Nachricht ankommt. Fügen Sie zuerst unseren Kurzbefehl hinzu."))
            status(state.shortcutAdded, t("Shortcut added", "Kurzbefehl hinzugefügt"))
        }
    }

    private var automation: some View {
        let steps = [
            // Matches the real iOS 27 screenshots in DesignKit/Shots (shortcut-<step>.png), Sat 28 Nov.
            t("Open Shortcuts, tap Automation, then +.", "Öffnen Sie Kurzbefehle, tippen Sie auf Automation, dann auf +."),
            t("Choose “When I receive a notification” and pick Messages.",
              "Wählen Sie „Mitteilung“ und dann die App „Nachrichten“."),
            t("Tap + next to Messages and add WhatsApp, so one automation covers both.",
              "Tippen Sie neben „Nachrichten“ auf + und fügen Sie WhatsApp hinzu. So reicht eine Automation für beide."),
            t("Add Hold On’s “Check Message” action. App, Sender, Message, Title and Subtitle fill in from the notification.",
              "Fügen Sie die Hold-On-Aktion „Check Message“ hinzu. App, Absender, Nachricht, Titel und Untertitel kommen aus der Mitteilung."),
            t("Tap ▶ to test it. A tick means Hold On ran.", "Tippen Sie zum Testen auf ▶. Ein Haken heißt: Hold On wurde ausgeführt."),
        ]
        return VStack(alignment: .leading, spacing: 20) {
            header("gearshape.2.fill", t("Run it for every new message", "Bei jeder neuen Nachricht ausführen"),
                   t("One automation for Messages and WhatsApp. It takes about a minute.", "Eine Automation für Nachrichten und WhatsApp. Dauert etwa eine Minute."))
            ForEach(Array(steps.enumerated()), id: \.offset) { i, s in
                VStack(alignment: .leading, spacing: 10) {
                    HStack(alignment: .firstTextBaseline, spacing: 12) {
                        Text("\(i + 1)").font(.headline.monospacedDigit()).foregroundStyle(DKTokens.Palette.brand)
                            .padding(8).frame(minWidth: 30, minHeight: 30).background(DKTokens.Palette.brand.opacity(0.12), in: .circle)
                            .accessibilityHidden(true)
                        Text(s).font(.body)
                    }
                    .accessibilityElement(children: .combine)
                    .accessibilityLabel(t("Step \(i + 1): ", "Schritt \(i + 1): ") + s)
                    shot(i < automationShots.count ? automationShots[i] : nil, step: i + 1)
                }
            }
        }
    }

    private var unknownSenders: some View {
        VStack(alignment: .leading, spacing: 20) {
            header("person.fill.questionmark", t("Let unknown senders through", "Unbekannte Absender durchlassen"),
                   t("If Messages screens unknown senders, their texts don’t show a notification, so Hold On can’t check them. Most scams come from exactly these numbers.",
                     "Wenn die App „Nachrichten“ unbekannte Absender aussortiert, erhalten Sie für deren Nachrichten keine Mitteilung – und Hold On kann sie nicht prüfen. Die meisten Betrugsnachrichten kommen genau von diesen Nummern."))
            Text(t("The trade-off: texts from unknown numbers appear in your main list again, and you get notifications for them.",
                   "Der Nachteil: Nachrichten von unbekannten Nummern erscheinen wieder in der normalen Liste, und Sie erhalten dafür Mitteilungen."))
            Text(t("Settings › Apps › Messages › Screen Unknown Senders: Off",
                   "Einstellungen › Apps › Nachrichten › „Unbekannte Absender:innen überprüfen“: Aus"))
                .font(.callout.weight(.semibold))
                .padding(12).frame(maxWidth: .infinity, alignment: .leading)
                .background(Color(.secondarySystemBackground), in: .rect(cornerRadius: 12))
            // Self-reported (iOS doesn't tell apps); "Not now" in the footer goes back without claiming it.
            if unknownSendersDone {
                status(true, t("You said it’s off", "Laut Ihnen ausgeschaltet"))
            } else {
                Button(t("I’ve turned it off", "Ich habe es ausgeschaltet")) { unknownSendersDone = true; page = Self.hubPage }
                    .buttonStyle(.bordered).frame(minHeight: 44)
            }
        }
    }


    // MARK: Setup hub (round 2, option O2): live state per step; also the finish page

    static let hubPage = 6

    private enum StepState { case done, partial, open, selfReported, skipped }

    private func stepTitle(_ p: Int) -> String {
        switch p {
        case 1: t("Warnings", "Warnungen")
        case 2: t("Contacts", "Kontakte")
        case 3: t("Hold On shortcut", "Hold-On-Kurzbefehl")
        case 4: t("Automation", "Automation")
        default: t("Unknown senders", "Unbekannte Absender")
        }
    }

    private func stepState(_ p: Int) -> StepState {
        switch p {
        case 1: state.notifications != .allowed ? .open : state.timeSensitiveOn ? .done : .partial
        case 2: state.contacts == .allowed || state.contacts == .limited ? .done : .skipped
        case 3: state.shortcutAdded ? .done : .open
        case 4: state.automationRan ? .done : .open
        default: unknownSendersDone ? .selfReported : .open
        }
    }

    /// Next NEEDED step still open (warnings allowed, shortcut, automation). Recommended / optional rows never block
    /// finishing: they stay tappable in the hub.
    private var nextStep: Int? { [1, 3, 4].first { stepState($0) == .open } }

    private var hub: some View {
        let left = state.neededStepsLeft
        return VStack(alignment: .leading, spacing: DKTokens.Space.l) {
            if left == 0 {
                header("checkmark.circle.fill", t("Checking is on", "Die Prüfung läuft"),
                       t("Hold On has run on this iPhone and checks the messages the automation passes to it.",
                         "Hold On ist auf diesem iPhone gelaufen und prüft die Nachrichten, die die Automation weitergibt."))
            } else {
                header("list.bullet.clipboard", left == 3 ? t("Get set up", "Einrichten") : t("Almost done: \(left) left", "Fast fertig: noch \(left)"),
                       left == 3 ? t("Hold On needs 3 things before it can check messages. About 3 minutes.",
                                     "Hold On braucht 3 Dinge, bevor es Nachrichten prüfen kann. Dauert etwa 3 Minuten.")
                       : state.cannotCheck ? t("Hold On can’t check messages yet.", "Hold On kann noch keine Nachrichten prüfen.")
                       : t("Messages are checked, but Hold On can’t warn you yet: notifications are off.",
                           "Nachrichten werden geprüft, aber Hold On kann Sie noch nicht warnen: Mitteilungen sind aus."))
            }
            hubSection(t("NEEDED", "NÖTIG"), [
                (1, "bell.badge.fill", Color.red, t("Notifications and Time Sensitive", "Mitteilungen und dringliche Mitteilungen")),
                (3, "square.stack.3d.up.fill", Color.indigo, t("Starts the check when a message arrives", "Startet die Prüfung, wenn eine Nachricht kommt")),
                (4, "gearshape.2.fill", Color.gray, t("Runs it for Messages and WhatsApp", "Läuft für Nachrichten und WhatsApp")),
            ])
            hubSection(t("RECOMMENDED", "EMPFOHLEN"), [
                (5, "message.fill", Color.green, t("Most scams come from unknown numbers", "Die meisten Betrugsversuche kommen von unbekannten Nummern")),
            ])
            hubSection(t("OPTIONAL", "OPTIONAL"), [
                (2, "person.crop.circle.fill", Color.gray, t("Adds a “Call Lena” button to warnings", "Fügt Warnungen eine „Lena anrufen“-Taste hinzu")),
            ])
            Text(t("Group chats and languages other than English and German are not checked. No warning means nothing alarming was found. It doesn’t prove a message is genuine.",
                   "Gruppenchats und andere Sprachen als Deutsch und Englisch werden nicht geprüft. Keine Warnung heißt: nichts Auffälliges gefunden. Das beweist nicht, dass eine Nachricht echt ist."))
                .font(.footnote).foregroundStyle(DKTheme.neutral)
        }
    }

    private func hubSection(_ title: String, _ rows: [(Int, String, Color, String)]) -> some View {
        VStack(alignment: .leading, spacing: DKTokens.Space.s) {
            Text(title).font(DKTokens.Typeface.section).foregroundStyle(DKTheme.neutral).accessibilityAddTraits(.isHeader)
            VStack(spacing: 0) {
                ForEach(rows, id: \.0) { p, symbol, color, detail in
                    Button { page = p } label: { hubRow(p, symbol, color, detail) }.buttonStyle(.plain)
                    if p != rows.last?.0 { Divider().padding(.leading, 52) }
                }
            }
            .background(DKTokens.Palette.surface, in: .rect(cornerRadius: DKTokens.Radius.card, style: .continuous))
            .overlay {
                if let next = nextStep, rows.contains(where: { $0.0 == next }) {
                    RoundedRectangle(cornerRadius: DKTokens.Radius.card, style: .continuous)
                        .strokeBorder(DKTokens.Palette.brand.opacity(0.5), lineWidth: 1.5)
                }
            }
        }
    }

    private func hubRow(_ p: Int, _ symbol: String, _ color: Color, _ detail: String) -> some View {
        let (label, tint): (String, Color) = switch stepState(p) {
        case .done: (p == 4 ? t("Test run received", "Testlauf erhalten") : p == 3 ? t("Added", "Hinzugefügt") : t("On", "Ein"), DKTokens.Palette.success)
        case .partial: (t("On · Time Sensitive off", "Ein · Dringliche Mitteilungen aus"), DKTokens.Palette.quiet)
        case .open: (p == 4 ? t("Waiting for a test run", "Wartet auf Testlauf") : t("Not set up yet", "Noch nicht eingerichtet"), DKTokens.Palette.quiet)
        case .selfReported: (t("You said done", "Laut Ihnen erledigt"), DKTheme.neutral)
        case .skipped: (t("Skipped", "Übersprungen"), DKTheme.neutral)
        }
        // Title + detail on the left, status under them (fits long German labels and accessibility sizes).
        return HStack(alignment: .top, spacing: DKTokens.Space.m) {
            DKSettingsTile(symbol: symbol, color: color)
            VStack(alignment: .leading, spacing: 2) {
                Text(stepTitle(p)).font(.body.weight(.semibold)).foregroundStyle(.primary)
                Text(detail).font(.footnote).foregroundStyle(DKTheme.neutral)
                Text(label).font(.subheadline.weight(.semibold)).foregroundStyle(tint).padding(.top, 2)
            }
            Spacer(minLength: 0)
            Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(.tertiary)
                .frame(maxHeight: .infinity).accessibilityHidden(true)
        }
        .padding(.horizontal, DKTokens.Space.m).padding(.vertical, DKTokens.Space.m - 2)
        .contentShape(.rect)
        .accessibilityElement(children: .combine)
        .accessibilityHint(t("Opens this step", "Öffnet diesen Schritt"))
    }

    // MARK: Footer: one primary button, optional "Not now"

    private var footer: some View {
        // Round 2 (option O2): welcome → setup hub; every step page returns to the hub, which is also the finish page.
        let toHub = { page = Self.hubPage }
        let (title, act, skippable): (String, () -> Void, Bool) = switch page {
        case 0: (t("Continue", "Weiter"), toHub, false)
        case 1:
            if state.notifications == .denied { (t("Open Settings", "Einstellungen öffnen"), actions.openNotificationSettings, true) }
            else if state.notifications != .allowed { (t("Continue", "Weiter"), actions.requestNotifications, false) }
            else if !state.timeSensitiveOn { (t("Turn on Time Sensitive", "Dringliche Mitteilungen einschalten"), actions.openNotificationSettings, true) }
            else { (t("Done", "Fertig"), toHub, false) }
        case 2: state.contacts == .notAsked
            ? (t("Continue", "Weiter"), actions.requestContacts, true)
            : (t("Done", "Fertig"), toHub, false)
        case 3: state.shortcutAdded
            ? (t("Done", "Fertig"), toHub, false)
            : (t("Add shortcut", "Kurzbefehl hinzufügen"), actions.addShortcut, true)
        case 4: (t("Open Shortcuts", "Kurzbefehle öffnen"), actions.openShortcuts, true)
        case 5: unknownSendersDone
            ? (t("Done", "Fertig"), toHub, false)
            : (t("Open Settings", "Einstellungen öffnen"), actions.openSettings, true)   // "I’ve turned it off" is on the page
        default:   // hub: finishing never depends on recommended / optional steps
            if let next = nextStep { (t("Start: ", "Weiter: ") + stepTitle(next), { page = next }, true) }
            else { (t("Go to Recent checks", "Zu den letzten Prüfungen"), actions.finish, false) }
        }
        return VStack(spacing: 8) {
            Button(action: act) {
                Text(title).font(.headline).frame(maxWidth: .infinity, minHeight: 50)
            }
            .buttonStyle(.borderedProminent)
            .buttonBorderShape(.roundedRectangle(radius: DKTokens.Radius.button))
            .foregroundStyle(DKTokens.Palette.onBrand)
            if skippable {
                Button {
                    if page == Self.hubPage { actions.finish() }
                    else { toHub() }
                } label: {
                    Text(page == Self.hubPage ? t("Finish later", "Später fertigstellen")
                         : page == 4 ? t("Back to setup", "Zurück zur Einrichtung")
                         : t("Not now", "Nicht jetzt"))
                        .font(.body).frame(maxWidth: .infinity, minHeight: 44)
                }
                .contentShape(.rect)
            }
        }
        .padding(.horizontal, DKTokens.Space.xl).padding(.bottom, DKTokens.Space.m).padding(.top, DKTokens.Space.s)
        .background(.bar)
        .overlay(alignment: .top) { Divider() }   // pinned footer reads as separate from the scrolling page
    }

    // MARK: Pieces

    private func header(_ symbol: String, _ title: String, _ body: String) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Image(systemName: symbol).font(.largeTitle).foregroundStyle(DKTokens.Palette.brand).accessibilityHidden(true)
            Text(title).font(.title.weight(.bold)).accessibilityAddTraits(.isHeader)
                .accessibilityFocused($headerFocused)
            Text(body).font(.title3)
        }
    }

    @ScaledMetric(relativeTo: .body) private var pointBadge: CGFloat = 36

    private func point(_ symbol: String, _ text: String) -> some View {
        HStack(alignment: .top, spacing: DKTokens.Space.m) {
            Image(systemName: symbol).font(.body.weight(.semibold)).foregroundStyle(DKTokens.Palette.brand)
                .frame(width: min(pointBadge, 48), height: min(pointBadge, 48))
                .background(Circle().fill(DKTokens.Palette.brand.opacity(0.12)))
                .accessibilityHidden(true)
            Text(text).font(DKTokens.Typeface.body).fixedSize(horizontal: false, vertical: true)
        }
    }

    @ViewBuilder private func status(_ ok: Bool, _ text: String) -> some View {
        if ok {
            Label(text, systemImage: "checkmark.circle.fill").font(.headline).foregroundStyle(DKTokens.Palette.success)
        }
    }

    /// A passed asset name wins; otherwise a bundled `shortcut-<step>.png` (drop it into DesignKit/Shots/: the synchronized
    /// folder bundles it, no code change), else the labelled placeholder. The real screenshots are not in the repo yet.
    @ViewBuilder private func shot(_ name: String?, step: Int) -> some View {
        if let image = UIImage(named: name ?? "shortcut-\(step)") {
            Image(uiImage: image).resizable().scaledToFit()
                .clipShape(.rect(cornerRadius: 18, style: .continuous))      // border hugs the screenshot, not the column
                .overlay(RoundedRectangle(cornerRadius: 18, style: .continuous).strokeBorder(Color(.separator), lineWidth: 1))
                .frame(maxHeight: 420)
                .frame(maxWidth: .infinity)
                .accessibilityHidden(true)
        } else {
            RoundedRectangle(cornerRadius: 12).strokeBorder(style: StrokeStyle(lineWidth: 1, dash: [5]))
                .foregroundStyle(.tertiary)
                .frame(height: 64)
                .overlay { Text(t("Screenshot \(step)", "Bildschirmfoto \(step)")).font(.caption).foregroundStyle(DKTheme.neutral) }
                .accessibilityHidden(true)
        }
    }
}

/// Lock-screen-style preview of a warning notification (used in onboarding and to review notification copy).
struct DKNotificationBanner: View {
    var content: DKNotificationCopy.Content
    var loud: Bool
    var isExample = false
    @Environment(\.dkLanguage) private var lang
    var body: some View {
        let copy = DKCopy(lang)
        HStack(alignment: .top, spacing: 10) {
            DKAppGlyph().frame(width: 38, height: 38).accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 2) {
                HStack {
                    Text("Hold On").textCase(.uppercase).font(.caption2.weight(.semibold)).foregroundStyle(DKTheme.neutral)
                    Spacer()
                    if loud { Text(copy.timeSensitive).textCase(.uppercase).font(.caption2.weight(.semibold)).foregroundStyle(DKTheme.neutral) }
                }
                Text(content.title).font(.subheadline.weight(.semibold))
                Text(content.subtitle).font(.subheadline.weight(.semibold))
                Text(content.body).font(.subheadline)
            }
        }
        .padding(12)
        .background(.regularMaterial, in: .rect(cornerRadius: 20))
        .overlay { RoundedRectangle(cornerRadius: 20).strokeBorder(.quaternary) }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel((isExample ? copy.exampleWarning + ". " : "") + [content.title, content.subtitle, content.body].joined(separator: ". "))
    }
}

#Preview("Onboarding · welcome") { DKOnboardingView(state: .init()) }
#Preview("Onboarding · warnings · DE") { DKOnboardingView(state: .init(), page: 1).environment(\.dkLanguage, .de) }
#Preview("Onboarding · contacts") { DKOnboardingView(state: .init(notifications: .allowed, timeSensitiveOn: true), page: 2) }
#Preview("Onboarding · automation") { DKOnboardingView(state: .init(), page: 4) }
#Preview("Onboarding · notifications denied") { DKOnboardingView(state: .init(notifications: .denied), page: 1) }
#Preview("Onboarding · almost done") { DKOnboardingView(state: .init(notifications: .allowed), page: 6) }
#Preview("Onboarding · unknown senders · dark") { DKOnboardingView(state: .init(), page: 5).preferredColorScheme(.dark) }
