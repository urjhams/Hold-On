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
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    private var copy: DKCopy { DKCopy(lang) }
    private typealias T = DKTokens

    // Entrance (round 2, option B "read in order" + timeline reveal). Verdict and call button are usable at frame 1;
    // only the reasons, the nudge and the timeline marks animate, once per warning (DKEntranceMemory).
    @State private var revealed: Bool           // why line + chips shown
    @State private var timelineMarked: Bool     // "It started here" outline + signal marks drawn
    @State private var armed: Bool              // timeline reveal pending until it is on screen
    @State private var timelineVisible = false
    @State private var hapticTick = 0
    @State private var wiggleTick = 0
    @State private var nudgeTick = 0
    @AccessibilityFocusState private var verdictFocused: Bool
    private var entranceKey: String { Self.key(detail) }
    private static func key(_ d: DKConversationDetail) -> String { "\(d.sender ?? "-")|\(d.messages.last?.id ?? "-")" }

    /// "Trust this sender" offer (nil = not offered: impersonation, group, "No Name" / "Maybe: …" keys).
    var trust: DKTrust?
    @State private var confirmTrust = false
    @State private var trustedNow = false

    /// true = opened from "Needs a look": the entrance plays every time (loud and quiet). nil = first open of a loud warning only.
    private let fromNeedsLook: Bool

    init(detail: DKConversationDetail, onCall: ((String) -> Void)? = nil, trust: DKTrust? = nil, fromNeedsLook: Bool = false) {
        self.detail = detail
        self.onCall = onCall
        self.trust = trust
        self.fromNeedsLook = fromNeedsLook
        // Decided before the first frame so the reasons start hidden instead of flashing.
        let lvl = detail.status.normalised.level
        let plays = fromNeedsLook ? lvl > .none : lvl == .loud && !DKEntranceMemory.hasPlayed(Self.key(detail))
        _revealed = State(initialValue: !plays)
        _timelineMarked = State(initialValue: !plays)
        _armed = State(initialValue: plays)
    }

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
                if let trust { trustView(trust) }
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
        .sensoryFeedback(.warning, trigger: hapticTick)
        .task { await entrance() }
    }

    private func entrance() async {
        guard armed, DKEntranceMemory.firstOpen(entranceKey) || fromNeedsLook else { return }
        verdictFocused = true
        if detail.status.normalised.level == .loud { hapticTick += 1 }   // a quiet note moves, but does not buzz
        if reduceMotion {   // Reduce Motion: no motion, everything drawn at once; the haptic stays.
            revealed = true; timelineMarked = true; armed = false
            return
        }
        wiggleTick += 1
        try? await Task.sleep(for: .milliseconds(150))
        revealed = true    // DKRise staggers the reasons (fade + rise)
        try? await Task.sleep(for: .milliseconds(550))
        nudgeTick += 1
        // Timeline already on screen (short conversation, big phone): draw its marks now. Otherwise on scroll.
        try? await Task.sleep(for: .milliseconds(300))
        if timelineVisible { markTimeline() }
    }

    private func markTimeline() {
        guard armed else { return }
        armed = false
        withAnimation(.easeOut(duration: 0.6)) { timelineMarked = true }
    }

    // MARK: 1. Verdict

    private func verdictCard(compact: Bool) -> some View {
        let tint = DKTheme.color(detail.status)
        let level = detail.status.normalised.level
        return VStack(alignment: .leading, spacing: T.Space.m) {
            DKLevelBadge(status: detail.status, copy: copy)
                .symbolEffect(.wiggle, options: .nonRepeating, value: wiggleTick)
            Text(copy.headline(detail.status, detail.verdict))
                .font(T.Typeface.verdict)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
                .accessibilityFocused($verdictFocused)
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
                .modifier(DKRise(on: revealed, delay: 0))
            if !detail.facts.isEmpty {
                // ViewThatFits, not DKFlowLayout: the flow layout reported one row while placing two, so the card clipped
                // the second chip (seen on the phone, DHL warning, larger text). One row if it fits, else one chip per line.
                let chips = ForEach(Array(detail.facts.enumerated()), id: \.element) { i, f in
                    DKChip(text: copy.fact(f), tint: tint).modifier(DKRise(on: revealed, delay: 0.07 + 0.07 * Double(i)))
                }
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: T.Space.s) { chips }
                    VStack(alignment: .leading, spacing: T.Space.s) { chips }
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

    // MARK: Trust this sender (on this phone only)

    private func tr(_ en: String, _ de: String) -> String { lang == .de ? de : en }

    @ViewBuilder private func trustView(_ t: DKTrust) -> some View {
        if t.trusted || trustedNow {
            Label(tr("You trust this sender. Hold On still warns about risky links and requests for codes or passwords.",
                     "Du vertraust diesem Absender. Hold On warnt weiter vor riskanten Links und Fragen nach Codes oder Passwörtern."),
                  systemImage: "checkmark.seal")
                .font(.footnote).foregroundStyle(T.Palette.neutral)
        } else {
            // A quiet link-style button: the warning's one action stays the strongest thing on screen.
            Button { confirmTrust = true } label: {
                Text(tr("This is genuine: trust this sender", "Das ist echt: diesem Absender vertrauen"))
                    .font(.footnote).underline()
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderless)
            .confirmationDialog(tr("Trust this sender?", "Diesem Absender vertrauen?"), isPresented: $confirmTrust, titleVisibility: .visible) {
                Button(tr("Trust this sender", "Absender vertrauen")) { t.onTrust(); trustedNow = true }
            } message: {
                Text(tr("Scammers can fake company names. Hold On will still warn about risky links, gift cards and requests for codes or passwords from this sender.",
                        "Betrüger können Firmennamen fälschen. Hold On warnt weiter vor riskanten Links, Gutscheinkarten und Fragen nach Codes oder Passwörtern von diesem Absender."))
            }
        }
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
            // One nudge after the reasons are in (≈ 0.7 s): scale 1 → 1.03 → 1 with a soft green ring. Never loops.
            .phaseAnimator([false, true, false], trigger: nudgeTick) { v, on in
                v.scaleEffect(on ? 1.03 : 1)
                    .shadow(color: T.Palette.action.opacity(on ? 0.45 : 0), radius: on ? 10 : 0)
            } animation: { _ in .spring(duration: 0.4) }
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
                              nextStatus: isLast ? nil : detail.messages[i + 1].status, marked: timelineMarked)
            }
        }
        // First open only: when the timeline is mostly on screen, draw the "It started here" outline and the marks once.
        .onScrollVisibilityChange(threshold: 0.6) { visible in
            timelineVisible = visible
            if visible && revealed { markTimeline() }   // not before the reasons are in
        }
        .task {   // safety net: never leave the marks undrawn (e.g. the visibility callback never fires)
            try? await Task.sleep(for: .seconds(4))
            if armed && timelineVisible { markTimeline() }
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
    /// false only during the first-open entrance, before the timeline is on screen: outline and marks not drawn yet.
    var marked: Bool = true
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
                            RoundedRectangle(cornerRadius: T.Radius.bubble, style: .continuous)
                                .inset(by: 1).trim(from: 0, to: marked ? 1 : 0).stroke(tint, lineWidth: 2)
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
            a[ar].backgroundColor = tint.opacity(marked ? 0.18 : 0)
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


/// Fade + 8 pt rise (entrance stagger). With `on == true` from the start it is a no-op.
struct DKRise: ViewModifier {
    var on: Bool
    var delay: Double
    func body(content: Content) -> some View {
        content.opacity(on ? 1 : 0).offset(y: on ? 0 : 8)
            .animation(on ? .spring(duration: 0.25).delay(delay) : nil, value: on)   // animate the reveal only
    }
}

/// Remembers which warnings already played their entrance (haptic + motion only on the first open).
enum DKEntranceMemory {
    private static let key = "dk.entrance.played"
    /// Row ids tapped in "Needs a look": their detail plays the entrance (once per tap; the row then moves to its day).
    @MainActor private static var fromNeedsLook: Set<String> = []
    @MainActor static func armNeedsLook(_ rowID: String) { fromNeedsLook.insert(rowID) }
    @MainActor static func takeNeedsLook(_ rowID: String) -> Bool { fromNeedsLook.remove(rowID) != nil }
    static func hasPlayed(_ id: String) -> Bool {
        if ProcessInfo.processInfo.arguments.contains("-dkReplayEntrance") { return false }   // demo / screenshots
        return (UserDefaults.standard.stringArray(forKey: key) ?? []).contains(id)
    }

    /// true the first time it is called for `id`; records it. Keeps the last 200 ids.
    static func firstOpen(_ id: String) -> Bool {
        let d = UserDefaults.standard
        var seen = d.stringArray(forKey: key) ?? []
        if ProcessInfo.processInfo.arguments.contains("-dkReplayEntrance") { seen.removeAll { $0 == id } } // demo / screenshots
        guard !seen.contains(id) else { return false }
        seen.append(id)
        d.set(Array(seen.suffix(200)), forKey: key)
        return true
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
