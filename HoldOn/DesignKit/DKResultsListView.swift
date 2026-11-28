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
                        Text(copy.resultsFooter)
                    }
                }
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
    @ScaledMetric(relativeTo: .title3) private var iconWidth: CGFloat = 28

    var body: some View {
        let tint = DKTheme.color(row.status)
        let header = typeSize.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading, spacing: 2))
                                                  : AnyLayout(HStackLayout(alignment: .firstTextBaseline))
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: DKTheme.symbol(row.status))
                .font(.title3.weight(.semibold)).foregroundStyle(tint)
                .frame(width: iconWidth)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 3) {
                header {
                    Text(row.sender ?? copy.unknownSender).font(.headline).lineLimit(typeSize.isAccessibilitySize ? 3 : 1)
                    if !typeSize.isAccessibilitySize { Spacer(minLength: 8) }
                    Text(row.date.dkShort(lang)).font(.caption).foregroundStyle(DKTheme.neutral)
                }
                Text(copy.statusLine(row.status, row.verdict))
                    .font(.subheadline.weight(.semibold)).foregroundStyle(tint)
                Text(row.excerpt).font(.subheadline).foregroundStyle(DKTheme.neutral).lineLimit(2)
                Text(row.isGroup ? "\(copy.appName(row.app)) · \(copy.groupChat)" : copy.appName(row.app))
                    .font(.caption).foregroundStyle(DKTheme.neutral)
            }
        }
        .padding(.vertical, 4)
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
