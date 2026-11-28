import SwiftUI

/// Conversation detail (CLAUDE.md section 10). Order is fixed so a stressed user can read it in 3 seconds:
/// 1. verdict (level word + question + one sentence + fact chips), 2. the ONE action, 3. the timeline with every
/// message's level, the message where it started marked, and the signal spans highlighted.
struct DKConversationDetailView: View {
    var detail: DKConversationDetail
    /// Called with the SAVED phone number for `.callSavedContact`. Default: open a tel: URL (handled by the system).
    var onCall: ((String) -> Void)?

    @Environment(\.dkLanguage) private var lang
    @Environment(\.openURL) private var openURL
    @Environment(\.dynamicTypeSize) private var typeSize
    private var copy: DKCopy { DKCopy(lang) }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if typeSize.isAccessibilitySize {
                    // Huge text: keep the one action on the first screen (headline, action, then the why).
                    verdictCard(compact: true)
                    actionView
                    whyCard
                } else {
                    verdictCard(compact: false)
                    actionView
                }
                timeline
                Label(copy.privacyFooter, systemImage: "lock.fill")
                    .font(.footnote).foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, alignment: .center).padding(.top, 4)
            }
            .padding()
        }
        .navigationTitle(detail.sender ?? copy.unknownSender)
        .navigationSubtitle(detail.isGroup ? "\(copy.appName(detail.app)) · \(copy.groupChat)" : copy.appName(detail.app))
        .navigationBarTitleDisplayMode(.inline)
    }

    // MARK: 1. Verdict

    private func verdictCard(compact: Bool) -> some View {
        let tint = DKTheme.color(detail.status)
        return VStack(alignment: .leading, spacing: 10) {
            DKLevelBadge(status: detail.status, copy: copy)
            Text(copy.headline(detail.status, detail.verdict))
                .font(.title2.weight(.bold))
                .accessibilityAddTraits(.isHeader)
            if !compact { why(tint) }
        }
        .accessibilityElement(children: .contain)
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(tint.opacity(detail.status.level == .none ? 0.08 : 0.12), in: .rect(cornerRadius: DKTheme.cardRadius))
        .overlay {
            RoundedRectangle(cornerRadius: DKTheme.cardRadius)
                .strokeBorder(tint.opacity(0.6), lineWidth: detail.status.level == .loud ? 2 : 1)
        }
    }

    private func why(_ tint: Color) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(copy.explanation(detail.status, detail.verdict))
                .font(.subheadline)
            if !detail.facts.isEmpty {
                DKFlowLayout {
                    ForEach(detail.facts, id: \.self) { DKChip(text: copy.fact($0), tint: tint) }
                }
            }
        }
        .accessibilityElement(children: .combine)
    }

    private var whyCard: some View {
        why(DKTheme.color(detail.status))
            .padding(16)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Color(.secondarySystemBackground), in: .rect(cornerRadius: DKTheme.cardRadius))
    }

    // MARK: 2. The one action

    @ViewBuilder private var actionView: some View {
        if case .callSavedContact(let name, let number) = detail.action {
            Button {
                if let onCall { onCall(number) }
                else if let url = URL(string: "tel:" + number.filter { $0.isNumber || $0 == "+" }) { openURL(url) }
            } label: {
                VStack(spacing: 4) {
                    Label(copy.actionTitle(detail.action) ?? "", systemImage: "phone.fill")
                        .font(.headline)
                    if let d = copy.actionDetail(detail.action) {
                        Text(d).font(.footnote)
                    }
                }
                .multilineTextAlignment(.center)
                .foregroundStyle(.white)
                .frame(maxWidth: .infinity, minHeight: 56)
                .padding(.vertical, 10).padding(.horizontal, 12)
                .background(DKTheme.call, in: .rect(cornerRadius: 16))
            }
            .buttonStyle(.plain)
            .accessibilityHint(copy.callHint(name))
        } else if let title = copy.actionTitle(detail.action) {
            HStack(alignment: .top, spacing: 12) {
                Image(systemName: "hand.raised.fill").font(.title2).foregroundStyle(DKTheme.color(detail.status))
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 4) {
                    Text(title).font(.headline)
                    if let d = copy.actionDetail(detail.action) { Text(d).font(.subheadline) }
                }
                Spacer(minLength: 0)
            }
            .padding(14)
            .background(Color(.secondarySystemBackground), in: .rect(cornerRadius: 16))
            .accessibilityElement(children: .combine)
        }
    }

    // MARK: 3. Timeline

    private var timeline: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(copy.timelineHeader)
                .font(.footnote.weight(.semibold)).foregroundStyle(.secondary).textCase(.uppercase)
                .accessibilityAddTraits(.isHeader)
                .padding(.bottom, 10)
            ForEach(Array(detail.messages.enumerated()), id: \.element.id) { i, m in
                DKTimelineRow(message: m, isLast: i == detail.messages.count - 1, copy: copy, lang: lang)
            }
        }
    }
}

struct DKTimelineRow: View {
    var message: DKMessage
    var isLast: Bool
    var copy: DKCopy
    var lang: DKLanguage
    @ScaledMetric(relativeTo: .body) private var iconSide: CGFloat = 24

    var body: some View {
        let tint = DKTheme.color(message.status)
        HStack(alignment: .top, spacing: 12) {
            VStack(spacing: 2) {
                Image(systemName: DKTheme.symbol(message.status))
                    .font(.body.weight(.semibold)).foregroundStyle(tint)
                    .frame(width: iconSide, height: iconSide)
                if !isLast { Rectangle().fill(.quaternary).frame(width: 2).frame(maxHeight: .infinity) }
            }
            .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 6) {
                DKFlowLayout(spacing: 6) {
                    Text(copy.levelWord(message.status)).font(.caption.weight(.bold)).foregroundStyle(tint)
                    Text(message.date.dkShort(lang)).font(.caption).foregroundStyle(.secondary)
                    if message.isTurningPoint { tag(copy.turningPoint, tint) }
                    if message.isNew { tag(copy.newTag, DKTheme.neutral) }
                }
                Text(highlighted(tint))
                    .font(.body)
                    .padding(12)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color(.secondarySystemBackground), in: .rect(cornerRadius: DKTheme.bubbleRadius))
                    .overlay {
                        if message.isTurningPoint {
                            RoundedRectangle(cornerRadius: DKTheme.bubbleRadius).strokeBorder(tint, lineWidth: 2)
                        }
                    }
            }
            .padding(.bottom, isLast ? 0 : 16)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(accessibilityText)
    }

    private func tag(_ text: String, _ tint: Color) -> some View {
        Text(text).font(.caption2.weight(.bold))
            .padding(.horizontal, 7).padding(.vertical, 2)
            .foregroundStyle(tint)
            .background(tint.opacity(0.15), in: .capsule)
    }

    private func ranges() -> [Range<String.Index>] {
        message.highlights.compactMap { Range(NSRange(location: $0.location, length: $0.length), in: message.text) }
    }

    private func highlighted(_ tint: Color) -> AttributedString {
        var a = AttributedString(message.text)
        for r in ranges() {
            guard let ar = Range<AttributedString.Index>(r, in: a) else { continue }
            a[ar].backgroundColor = tint.opacity(0.22)
            a[ar].underlineStyle = .single
            a[ar].inlinePresentationIntent = .stronglyEmphasized
        }
        return a
    }

    private var accessibilityText: String {
        var parts = [copy.levelWord(message.status), message.date.dkShort(lang)]
        if message.isTurningPoint { parts.append(copy.turningPoint) }
        if message.isNew { parts.append(copy.newTag) }
        parts.append(message.text)
        let marked = ranges().map { String(message.text[$0]) }
        if !marked.isEmpty { parts.append("\(copy.highlightedPrefix): " + marked.joined(separator: ", ")) }
        return parts.joined(separator: ". ")
    }
}

#Preview("Loud · Hallo Mama · EN") {
    NavigationStack { DKConversationDetailView(detail: DKMock.halloMamaLoud) }.environment(\.dkLanguage, .en)
}
#Preview("Loud · Hallo Mama · DE · dark") {
    NavigationStack { DKConversationDetailView(detail: DKMock.halloMamaLoud) }
        .environment(\.dkLanguage, .de).preferredColorScheme(.dark)
}
#Preview("Quiet · opener only") {
    NavigationStack { DKConversationDetailView(detail: DKMock.halloMamaQuiet) }
}
#Preview("Risky link · DHL") {
    NavigationStack { DKConversationDetailView(detail: DKMock.dhlRiskyLink) }
}
#Preview("Not judged · language") {
    NavigationStack { DKConversationDetailView(detail: DKMock.notJudgedLanguage) }
}
#Preview("Loud · XXXL type") {
    NavigationStack { DKConversationDetailView(detail: DKMock.bossGiftCard) }.dynamicTypeSize(.accessibility3)
}
