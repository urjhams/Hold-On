import SwiftUI

/// Results list (round 2, option H3): unopened warnings and notes first in "Needs a look", then every check by day.
/// "Needs a look" disappears when nothing needs the user: the screen never says "all clear". Skipped and untrusted
/// checks are shown honestly, never as "safe". Seen state lives in DesignKit (`DKSeenMemory`), nothing to wire.
struct DKResultsListView: View {
    var rows: [DKResultRow]
    var onOpen: (DKResultRow) -> Void = { _ in }
    /// Setup state; a "Setup not finished" row shows while `neededStepsLeft > 0`. Pass the app's onboarding state.
    var setup: DKOnboardingState? = nil
    var onOpenSetup: () -> Void = {}
    private var setupStepsLeft: Int { setup?.neededStepsLeft ?? 0 }

    @Environment(\.dkLanguage) private var lang
    @State private var seen = DKSeenMemory.load()
    @State private var filter = Filter.all
    private var copy: DKCopy { DKCopy(lang) }
    private func t(_ en: String, _ de: String) -> String { lang == .de ? de : en }

    enum Filter: Hashable { case all, flagged, notChecked }

    private func flagged(_ r: DKResultRow) -> Bool { r.status.normalised.level > .none }
    private func needsLook(_ r: DKResultRow) -> Bool { flagged(r) && !seen.contains(r.id) }

    private var shown: [DKResultRow] {
        rows.filter {
            switch filter {
            case .all: true
            case .flagged: flagged($0)
            case .notChecked: if case .level = $0.status.normalised { false } else { true }
            }
        }
    }

    /// Warnings above notes, newest first within each.
    private var needs: [DKResultRow] {
        shown.filter(needsLook).sorted {
            let (a, b) = ($0.status.normalised.level, $1.status.normalised.level)
            return a != b ? a > b : $0.date > $1.date
        }
    }

    private var days: [(String, [DKResultRow])] {
        let cal = Calendar.current
        let rest = shown.filter { !needsLook($0) }.sorted { $0.date > $1.date }
        let groups: [(String, (Date) -> Bool)] = [
            (t("Today", "Heute"), { cal.isDateInToday($0) }),
            (t("Yesterday", "Gestern"), { cal.isDateInYesterday($0) }),
            (t("Earlier", "Früher"), { !cal.isDateInToday($0) && !cal.isDateInYesterday($0) }),
        ]
        return groups.map { name, test in (name, rest.filter { test($0.date) }) }.filter { !$0.1.isEmpty }
    }

    var body: some View {
        Group {
            if rows.isEmpty && setupStepsLeft == 0 {
                ContentUnavailableView(copy.emptyTitle, systemImage: "tray", description: Text(copy.emptyBody))
            } else {
                List {
                    if setupStepsLeft > 0 {
                        Section {
                            Button(action: onOpenSetup) { setupRow }.buttonStyle(.plain)
                        }
                    }
                    if !needs.isEmpty {
                        Section {
                            ForEach(needs) { row in rowButton(row, unseen: true) }
                        } header: {
                            Text(t("Needs a look (\(needs.count))", "Bitte ansehen (\(needs.count))"))
                                .foregroundStyle(DKTheme.loud).fontWeight(.semibold)
                        } footer: {
                            Text(t("Open a warning to see why, or swipe left and tap Mark as seen.",
                                   "Öffnen Sie eine Warnung, um den Grund zu sehen, oder wischen Sie nach links: „Gesehen“."))
                        }
                    }
                    if shown.isEmpty && filter != .all {
                        Section {
                            Text(t("No checks match this filter.", "Keine Prüfungen für diesen Filter."))
                                .foregroundStyle(DKTheme.neutral)
                            Button(t("Show all checks", "Alle Prüfungen zeigen")) { filter = .all }
                        }
                    }
                    ForEach(days, id: \.0) { day, items in
                        Section(day) { ForEach(items) { row in rowButton(row, unseen: false) } }
                    }
                    Section {} footer: {
                        Label(copy.resultsFooter, systemImage: "info.circle").font(.footnote).foregroundStyle(DKTheme.neutral)
                    }
                }
                .listStyle(.insetGrouped)
                .animation(.default, value: seen)
            }
        }
        .navigationTitle(copy.resultsTitle)
        .navigationSubtitle(filter == .all ? "" : filter == .flagged ? t("Warnings and notes", "Warnungen und Hinweise") : t("Not checked", "Nicht geprüft"))
        .toolbarTitleMenu {   // Messages-style title pull-down
            Picker(t("Show", "Anzeigen"), selection: $filter) {
                Text(t("All checks", "Alle Prüfungen")).tag(Filter.all)
                Text(t("Warnings and notes", "Warnungen und Hinweise")).tag(Filter.flagged)
                Text(t("Not checked", "Nicht geprüft")).tag(Filter.notChecked)
            }
        }
    }

    private func rowButton(_ row: DKResultRow, unseen: Bool) -> some View {
        Button { if unseen { DKEntranceMemory.armNeedsLook(row.id) }; markSeen(row); onOpen(row) } label: { DKResultRowView(row: row, copy: copy, lang: lang, unseen: unseen) }
            .buttonStyle(.plain)
            .swipeActions(edge: .trailing) {
                if unseen {
                    Button(t("Mark as seen", "Gesehen"), systemImage: "eye") { markSeen(row) }.tint(.gray)
                }
            }
    }

    private func markSeen(_ row: DKResultRow) {
        guard flagged(row), !seen.contains(row.id) else { return }
        seen.insert(row.id)
        DKSeenMemory.add(row.id)
    }

    private var setupRow: some View {
        HStack(spacing: DKTokens.Space.m) {
            Image(systemName: "exclamationmark.circle.fill").font(.title3).foregroundStyle(DKTokens.Palette.quiet)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 2) {
                Text(t("Setup not finished", "Einrichtung nicht fertig")).font(.headline)
                Text((setupStepsLeft == 1 ? t("1 step left. ", "Noch 1 Schritt. ") : t("\(setupStepsLeft) steps left. ", "Noch \(setupStepsLeft) Schritte. "))
                     + (setup?.cannotCheck ?? true
                        ? t("Hold On can’t check messages yet.", "Hold On kann noch keine Nachrichten prüfen.")
                        : t("Hold On can’t warn you yet: notifications are off.", "Hold On kann Sie noch nicht warnen: Mitteilungen sind aus.")))
                    .font(DKTokens.Typeface.support).foregroundStyle(DKTheme.neutral)
            }
            Spacer(minLength: 0)
            Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(.tertiary).accessibilityHidden(true)
        }
        .contentShape(.rect)
        .accessibilityElement(children: .combine)
    }
}

/// Which warning / note rows the user has opened or marked as seen (ids only, no message content). Oldest dropped past 500.
enum DKSeenMemory {
    private static let key = "dk.results.seen"
    static func load() -> Set<String> { Set(UserDefaults.standard.stringArray(forKey: key) ?? []) }
    static func add(_ id: String) {
        var order = UserDefaults.standard.stringArray(forKey: key) ?? []
        order.removeAll { $0 == id }
        order.append(id)
        UserDefaults.standard.set(Array(order.suffix(500)), forKey: key)
    }
}

struct DKResultRowView: View {
    var row: DKResultRow
    var copy: DKCopy
    var lang: DKLanguage
    /// Unopened warning or note: small dot before the time (plus "Unread" for VoiceOver).
    var unseen = false
    @Environment(\.dynamicTypeSize) private var typeSize
    @ScaledMetric(relativeTo: .title3) private var badge: CGFloat = 34
    private typealias T = DKTokens

    var body: some View {
        let tint = DKTheme.color(row.status)
        let header = typeSize.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading, spacing: 2))
                                                  : AnyLayout(HStackLayout(alignment: .firstTextBaseline))
        HStack(alignment: .top, spacing: T.Space.m) {
            let loud = row.status.normalised.level == .loud
            Image(systemName: DKTheme.symbol(row.status))
                .font(.body.weight(.semibold)).foregroundStyle(loud ? Color.white : tint)
                .frame(width: min(badge, 40), height: min(badge, 40))   // capped: the text column needs the width at AX sizes
                // Loud rows get a solid disc so warnings stand out in a long list; the rest stay tinted.
                .background(Circle().fill(loud ? Color.dk(light: 0xB3001B, dark: 0xB3001B) : tint.opacity(row.status.normalised.level == .none ? 0.10 : 0.14)))
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: T.Space.xs) {
                header {
                    Text(row.sender ?? copy.unknownSender).font(.headline).lineLimit(typeSize.isAccessibilitySize ? 3 : 1)
                        .fixedSize(horizontal: false, vertical: typeSize.isAccessibilitySize)
                    if !typeSize.isAccessibilitySize { Spacer(minLength: 8) }
                    HStack(spacing: 4) {
                        if unseen { Circle().fill(tint).frame(width: 8, height: 8).accessibilityLabel(lang == .de ? "Ungelesen" : "Unread") }
                        Text(row.date.dkShort(lang)).font(T.Typeface.meta).foregroundStyle(DKTheme.neutral)
                    }
                }
                Text(copy.statusLine(row.status, row.verdict))
                    .font(T.Typeface.chip).foregroundStyle(tint)
                Text(row.excerpt).font(T.Typeface.support).foregroundStyle(.primary.opacity(0.85)).lineLimit(2)
                Text(row.isGroup ? "\(copy.appName(row.app)) · \(copy.groupChat)" : copy.appName(row.app))
                    .font(.caption).foregroundStyle(DKTheme.neutral)
            }
            // Disclosure chevron (HIG): the row opens the conversation.
            Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(.tertiary)
                .frame(maxHeight: .infinity).accessibilityHidden(true)
        }
        .padding(.vertical, T.Space.s)
        .contentShape(.rect)
        .accessibilityElement(children: .combine)
    }
}

#Preview("Results · EN") {
    NavigationStack { DKResultsListView(rows: DKMock.results) }.environment(\.dkLanguage, .en)
}
#Preview("Results · DE · dark") {
    NavigationStack { DKResultsListView(rows: DKMock.results) }.environment(\.dkLanguage, .de).preferredColorScheme(.dark)
}
#Preview("Results · empty") {
    NavigationStack { DKResultsListView(rows: []) }
}
