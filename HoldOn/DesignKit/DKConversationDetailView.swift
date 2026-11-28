import SwiftUI

/// Conversation detail (CLAUDE.md section 10). Order is fixed so a stressed user can read it in 3 seconds:
/// 1. verdict (level word + question + one sentence + fact chips), 2. the ONE action, 3. the timeline with every
/// message's level, the message where it started marked, and the signal spans highlighted.
/// Style: tokens in DKTokens (direction S1): grouped grey screen, cards on surface, level colour only where it means something.
struct DKConversationDetailView: View {
    var detail: DKConversationDetail
    /// Called with the SAVED phone number for `.callSavedContact`. Default: open a tel: URL (handled by the system).
    var onCall: ((String) -> Void)?

    @Environment(\.dkLanguage) private var lang
    @Environment(\.openURL) private var openURL
    @Environment(\.dynamicTypeSize) private var typeSize
    private var copy: DKCopy { DKCopy(lang) }
    private typealias T = DKTokens

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: T.Space.l) {
                if typeSize.isAccessibilitySize {
                    // Huge text: keep the one action on the first screen (headline, action, then the why).
                    verdictCard(compact: true)
                    actionView
                    whyCard
                } else {
                    verdictCard(compact: false)
                    actionView
                }
                timeline.padding(.top, T.Space.s)
                Label(copy.privacyFooter, systemImage: "lock.fill")
                    .font(.footnote).foregroundStyle(T.Palette.neutral)
                    .frame(maxWidth: .infinity, alignment: .center).padding(.vertical, T.Space.s)
            }
            .padding(.horizontal, T.Space.l)
            .padding(.top, T.Space.s)
        }
        .background(T.Palette.background)
        .navigationTitle(detail.sender ?? copy.unknownSender)
        .navigationSubtitle(detail.isGroup ? "\(copy.appName(detail.app)) · \(copy.groupChat)" : copy.appName(detail.app))
        .navigationBarTitleDisplayMode(.inline)
    }

    // MARK: 1. Verdict

    private func verdictCard(compact: Bool) -> some View {
        let tint = DKTheme.color(detail.status)
        let level = detail.status.normalised.level
        return VStack(alignment: .leading, spacing: T.Space.m) {
            DKLevelBadge(status: detail.status, copy: copy)
            Text(copy.headline(detail.status, detail.verdict))
                .font(T.Typeface.verdict)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
            if !compact { why(tint) }
        }
        .padding(T.Space.l)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background {
            RoundedRectangle(cornerRadius: T.Radius.card, style: .continuous).fill(T.Palette.surface)
                .overlay(RoundedRectangle(cornerRadius: T.Radius.card, style: .continuous)
                    .fill(tint.opacity(level == .none ? 0 : T.cardTint)))
        }
        .overlay(alignment: .leading) {
            // Level edge: a solid bar for loud and quiet, so the level reads before any word.
            if level > .none { Rectangle().fill(tint).frame(width: 6) }
        }
        .clipShape(.rect(cornerRadius: T.Radius.card, style: .continuous))
        .overlay {
            RoundedRectangle(cornerRadius: T.Radius.card, style: .continuous)
                .strokeBorder(tint.opacity(level == .loud ? 0.55 : 0.25), lineWidth: level == .loud ? 1.5 : 1)
        }
        .accessibilityElement(children: .contain)
    }

    private func why(_ tint: Color) -> some View {
        VStack(alignment: .leading, spacing: T.Space.m) {
            Text(copy.explanation(detail.status, detail.verdict))
                .font(T.Typeface.support)
                .fixedSize(horizontal: false, vertical: true)
            if !detail.facts.isEmpty {
                DKFlowLayout(spacing: T.Space.s) {
                    ForEach(detail.facts, id: \.self) { DKChip(text: copy.fact($0), tint: tint) }
                }
            }
        }
        .accessibilityElement(children: .combine)
    }

    private var whyCard: some View {
        why(DKTheme.color(detail.status))
            .padding(T.Space.l)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(T.Palette.surface, in: .rect(cornerRadius: T.Radius.card, style: .continuous))
    }

    // MARK: 2. The one action

    @ViewBuilder private var actionView: some View {
        if case .callSavedContact(let name, let number) = detail.action {
            Button {
                if let onCall { onCall(number) }
                else if let url = URL(string: "tel:" + number.filter { $0.isNumber || $0 == "+" }) { openURL(url) }
            } label: {
                HStack(spacing: T.Space.m) {
                    // Huge text: no disc (it would push the action off the first screen); the icon goes inline.
                    if !typeSize.isAccessibilitySize {
                        Image(systemName: "phone.fill")
                            .font(.title3.weight(.semibold))
                            .foregroundStyle(T.Palette.action)
                            .padding(T.Space.s + 2)
                            .background(.white, in: .circle)
                            .accessibilityHidden(true)
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        if typeSize.isAccessibilitySize {
                            Label(copy.actionTitle(detail.action) ?? "", systemImage: "phone.fill").font(T.Typeface.action)
                        } else {
                            Text(copy.actionTitle(detail.action) ?? "").font(T.Typeface.action)
                        }
                        if let d = copy.actionDetail(detail.action) { Text(d).font(.footnote) }
                    }
                    Spacer(minLength: 0)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .multilineTextAlignment(.leading)
                .foregroundStyle(.white)
                .padding(.vertical, T.Space.m + 2).padding(.horizontal, T.Space.l)
                .frame(maxWidth: .infinity, minHeight: 64)
                .background(T.Palette.action, in: .rect(cornerRadius: T.Radius.button, style: .continuous))
            }
            .buttonStyle(.plain)
            .accessibilityHint(copy.callHint(name))
        } else if let title = copy.actionTitle(detail.action) {
            HStack(alignment: .top, spacing: T.Space.m) {
                Image(systemName: "hand.raised.fill").font(.title2).foregroundStyle(DKTheme.color(detail.status))
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: T.Space.xs) {
                    Text(title).font(T.Typeface.action)
                    if let d = copy.actionDetail(detail.action) { Text(d).font(T.Typeface.support) }
                }
                Spacer(minLength: 0)
            }
            .padding(T.Space.l)
            .background(T.Palette.surface, in: .rect(cornerRadius: T.Radius.card, style: .continuous))
            .accessibilityElement(children: .combine)
        }
    }

    // MARK: 3. Timeline

    private var timeline: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(copy.timelineHeader)
                .font(T.Typeface.section).foregroundStyle(T.Palette.neutral).textCase(.uppercase)
                .accessibilityAddTraits(.isHeader)
                .padding(.bottom, T.Space.m)
            ForEach(Array(detail.messages.enumerated()), id: \.element.id) { i, m in
                let isLast = i == detail.messages.count - 1
                DKTimelineRow(message: m, isLast: isLast, copy: copy, lang: lang,
                              nextStatus: isLast ? nil : detail.messages[i + 1].status)
            }
        }
    }
}

struct DKTimelineRow: View {
    var message: DKMessage
    var isLast: Bool
    var copy: DKCopy
    var lang: DKLanguage
    /// Level of the next message: the connector fades from this level's colour to the next one, so escalation reads at a glance.
    var nextStatus: DKStatus? = nil
    @ScaledMetric(relativeTo: .body) private var iconSide: CGFloat = 28
    private typealias T = DKTokens

    private var level: DKLevel { message.status.normalised.level }

    private func connector(_ s: DKStatus) -> Color {
        s.normalised.level == .none ? Color(.separator) : DKTheme.color(s).opacity(0.55)
    }

    var body: some View {
        let tint = DKTheme.color(message.status)
        HStack(alignment: .top, spacing: T.Space.m) {
            VStack(spacing: T.Space.xs) {
                Image(systemName: DKTheme.symbol(message.status))
                    .font(.subheadline.weight(.bold)).foregroundStyle(tint)
                    .frame(width: iconSide, height: iconSide)
                    .background(Circle().fill(T.Palette.surface).overlay(Circle().fill(tint.opacity(level == .none ? 0.10 : 0.16))))
                if let nextStatus {
                    Capsule()
                        .fill(LinearGradient(colors: [connector(message.status), connector(nextStatus)], startPoint: .top, endPoint: .bottom))
                        .frame(width: 3).frame(maxHeight: .infinity)
                }
            }
            .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: T.Space.s) {
                DKFlowLayout(spacing: T.Space.s) {
                    Text(copy.levelWord(message.status)).font(.caption.weight(.bold)).foregroundStyle(tint)
                    Text(message.date.dkShort(lang)).font(T.Typeface.meta).foregroundStyle(T.Palette.neutral)
                    if message.isTurningPoint { tag(copy.turningPoint, tint) }
                    if message.isNew { tag(copy.newTag, T.Palette.neutral) }
                }
                Text(highlighted(tint))
                    .font(T.Typeface.body)
                    .padding(T.Space.m)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background {
                        // Bubble tinted by its level: quiet → quiet → loud reads as a colour ramp down the timeline.
                        RoundedRectangle(cornerRadius: T.Radius.bubble, style: .continuous).fill(T.Palette.surface)
                            .overlay(RoundedRectangle(cornerRadius: T.Radius.bubble, style: .continuous)
                                .fill(tint.opacity(level == .none ? 0 : T.cardTint)))
                    }
                    .overlay {
                        if message.isTurningPoint {
                            RoundedRectangle(cornerRadius: T.Radius.bubble, style: .continuous).strokeBorder(tint, lineWidth: 2)
                        }
                    }
            }
            .padding(.bottom, isLast ? 0 : T.Space.l + T.Space.xs)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(accessibilityText)
    }

    private func tag(_ text: String, _ tint: Color) -> some View {
        Text(text).font(.caption2.weight(.bold))
            .padding(.horizontal, T.Space.s).padding(.vertical, 2)
            .foregroundStyle(tint)
            .background { Capsule().fill(T.Palette.surface).overlay(Capsule().fill(tint.opacity(0.12))) }
    }

    private func ranges() -> [Range<String.Index>] {
        message.highlights.compactMap { Range(NSRange(location: $0.location, length: $0.length), in: message.text) }
    }

    private func highlighted(_ tint: Color) -> AttributedString {
        var a = AttributedString(message.text)
        for r in ranges() {
            guard let ar = Range<AttributedString.Index>(r, in: a) else { continue }
            a[ar].backgroundColor = tint.opacity(0.18)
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
