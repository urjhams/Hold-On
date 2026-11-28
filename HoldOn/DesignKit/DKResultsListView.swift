import SwiftUI

/// Results list: recent checks, newest first. Skipped and untrusted checks are shown honestly, never as "safe".
struct DKResultsListView: View {
    var rows: [DKResultRow]
    var onOpen: (DKResultRow) -> Void = { _ in }

    @Environment(\.dkLanguage) private var lang
    private var copy: DKCopy { DKCopy(lang) }

    var body: some View {
        Group {
            if rows.isEmpty {
                ContentUnavailableView(copy.emptyTitle, systemImage: "tray", description: Text(copy.emptyBody))
            } else {
                List {
                    Section {
                        ForEach(rows.sorted { $0.date > $1.date }) { row in
                            Button { onOpen(row) } label: { DKResultRowView(row: row, copy: copy, lang: lang) }
                                .buttonStyle(.plain)
                        }
                    } footer: {
                        Label(copy.resultsFooter, systemImage: "info.circle").font(.footnote).foregroundStyle(DKTheme.neutral)
                            .padding(.top, DKTokens.Space.xs)
                    }
                }
                .listStyle(.insetGrouped)
            }
        }
        .navigationTitle(copy.resultsTitle)
    }
}

struct DKResultRowView: View {
    var row: DKResultRow
    var copy: DKCopy
    var lang: DKLanguage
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
                    Text(row.date.dkShort(lang)).font(T.Typeface.meta).foregroundStyle(DKTheme.neutral)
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
