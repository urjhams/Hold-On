import Foundation
import Testing
@testable import HoldOnCore

/// Policy B + safety rule with FIXED labels (CLAUDE.md §6). Signals here are built by hand, not by the extractor.
@Suite struct AlertPolicyTests {
    func sig(risky: Bool = false, money: Bool = false, gift: Bool = false, sender: SenderKind = .unknown) -> Signals {
        var s = Signals()
        s.senderKind = sender; s.money = money; s.giftCard = gift
        if risky { s.links = [LinkHit(host: "x.top", shapes: ["cheap_tld"], span: Span(location: 0, length: 5))] }
        return s
    }

    @Test(arguments: Label.allCases) func riskyLinkUnknownSenderIsLoudWhateverTheLabel(_ l: Label) {
        #expect(AlertPolicy.level(label: l, signals: sig(risky: true)).0 == .loud)
    }

    @Test func riskyLinkFromContactFollowsTheLabel() {
        #expect(AlertPolicy.level(label: .normal, signals: sig(risky: true, sender: .contact)).0 == .none)
    }

    @Test func brandSenderCountsAsUnknown() {
        #expect(AlertPolicy.level(label: .normal, signals: sig(risky: true, sender: .brand)).0 == .loud)
    }

    @Test(arguments: [Label.impersonation, .phishing, .money_bait]) func scamLabelsAreLoud(_ l: Label) {
        #expect(AlertPolicy.level(label: l, signals: sig(sender: .contact)) == (.loud, .scamLabel))
    }

    @Test func suspiciousIsQuietUnlessStrongSignal() {
        #expect(AlertPolicy.level(label: .suspicious, signals: sig()) == (.quiet, .suspicious))
        #expect(AlertPolicy.level(label: .suspicious, signals: sig(money: true)) == (.loud, .suspiciousStrongSignal))
        #expect(AlertPolicy.level(label: .suspicious, signals: sig(gift: true)) == (.loud, .suspiciousStrongSignal))
        #expect(AlertPolicy.level(label: .suspicious, signals: sig(money: true, sender: .contact)) == (.quiet, .suspicious))
    }

    @Test func codeRequestIsNotAStrongSignal() {
        var s = sig(); s.codeRequest = true
        #expect(AlertPolicy.level(label: .suspicious, signals: s).0 == .quiet)
        #expect(AlertPolicy.level(label: .normal, signals: s).0 == .none)
    }

    /// Real trigger input: an unknown number arrives as "No Name". The safety rule and the strong signal must fire.
    @Test func noNameSenderGetsTheSafetyRuleAndStrongSignal() {
        let link = SignalExtractor.extract(body: "DHL: Zustellung fehlgeschlagen: dhl-zustellung-neu.top/a7", sender: "No Name")
        #expect(AlertPolicy.level(label: .normal, signals: link) == (.loud, .riskyLinkUnknownSender))
        let gift = SignalExtractor.extract(body: "Are you at your desk? Get 4 Apple gift cards for a client", sender: "No Name")
        #expect(AlertPolicy.level(label: .suspicious, signals: gift) == (.loud, .suspiciousStrongSignal))
    }

    @Test func normalIsNoAlert() { #expect(AlertPolicy.level(label: .normal, signals: sig()).0 == .none) }

    /// Runs a fixed-label thread through decide + a real HistoryStore; returns (level, post, quote) per step.
    func run(_ steps: [(String, Label, Signals)], app: String = "WhatsApp", sender: String = "+49 1534 1234567",
             gaps: [TimeInterval]? = nil, store existing: HistoryStore? = nil) async throws -> [AlertPolicy.Decision] {
        let store = existing ?? HistoryStore(url: FileManager.default.temporaryDirectory.appendingPathComponent("p-\(UUID().uuidString).json"))
        let t0 = Date(timeIntervalSince1970: 1_800_000_000)
        var out: [AlertPolicy.Decision] = []
        var now = t0
        for (i, (body, label, s)) in steps.enumerated() {
            now = now.addingTimeInterval(gaps?[i] ?? 60)
            let st = await store.state(app: app, sender: sender, now: now)
            let d = AlertPolicy.decide(label: label, signals: s, body: body, state: st, sharedSender: SignalExtractor.isPlaceholder(sender))
            try await store.record(app: app, sender: sender, body: body, level: d.level, now: now)
            out.append(d)
        }
        return out
    }

    @Test func demo1HalloMama() async throws {
        let d = try await run([
            ("Hallo Mama, das ist meine neue Nummer", .suspicious, sig()),
            ("Mir geht's gut, wie geht's dir?", .suspicious, sig()),
            ("Kannst du mir heute 1.450 € überweisen?", .impersonation, sig(money: true)),
        ])
        #expect(d.map(\.level) == [.quiet, .quiet, .loud])
        #expect(d.map(\.post) == [true, false, true])       // same level twice -> no second post
        #expect(d[2].quote == "Hallo Mama, das ist meine neue Nummer")
    }

    @Test func demo1OpenerLabelledNormalQuotesFirstRiskyMessage() async throws {
        let d = try await run([
            ("Hallo Mama, das ist meine neue Nummer", .normal, sig()),
            ("Mir geht's gut, wie geht's dir?", .suspicious, sig()),
            ("Kannst du mir heute 1.450 € überweisen?", .impersonation, sig(money: true)),
        ])
        #expect(d.map(\.post) == [false, true, true])
        #expect(d[2].quote == "Mir geht's gut, wie geht's dir?")
    }

    @Test func demo2BossGiftCard() async throws {
        let d = try await run([("Are you at your desk? Need 4 Apple gift cards for a client", .suspicious, sig(gift: true))],
                              app: "Messages", sender: "+1 (312) 555-0142")
        #expect(d[0].level == .loud && d[0].reason == .suspiciousStrongSignal && d[0].post)
    }

    @Test func demo3GenuineThenSpoofedDHL() async throws {
        let d = try await run([
            ("DHL: Ihre Sendung kommt morgen. dhl.de/sendungsverfolgung", .normal, sig(sender: .brand)),
            ("DHL: Zustellung fehlgeschlagen: dhl.de-zustellung.top/a7", .normal, sig(risky: true, sender: .brand)),
        ], app: "Messages", sender: "DHL")
        #expect(d.map(\.level) == [.none, .loud])
        #expect(d[1].reason == .riskyLinkUnknownSender && d[1].post)
    }

    @Test func demo4FriendNormal() async throws {
        let d = try await run([("bin gleich da", .normal, sig(sender: .contact))], sender: "Lea")
        #expect(d[0].level == .none && !d[0].post && d[0].quote == nil)
    }

    /// The trigger gives every unknown number the same sender "No Name": scenario 1 then scenario 2 back to back.
    @Test func noNameScenario1ThenScenario2StillLoud() async throws {
        let d = try await run([
            ("Hallo Mama, das ist meine neue Nummer", .suspicious, sig()),
            ("Mir geht's gut, wie geht's dir?", .suspicious, sig()),
            ("Kannst du mir heute 1.450 € überweisen?", .impersonation, sig(money: true)),
            ("Are you at your desk? Get 4 Apple gift cards for a client", .impersonation, sig(gift: true)),
        ], app: "Messages", sender: "No Name")
        #expect(d.map(\.level) == [.quiet, .quiet, .loud, .loud])
        #expect(d.map(\.post) == [true, false, true, true]) // scenario 2 is not silenced by scenario 1's loud level
    }

    @Test func noNameStrangerTwoHoursLaterInheritsNothing() async throws {
        let store = HistoryStore(url: FileManager.default.temporaryDirectory.appendingPathComponent("p-\(UUID().uuidString).json"))
        _ = try await run([("Kannst du mir 900 € überweisen?", .impersonation, sig(money: true))], app: "Messages", sender: "No Name", store: store)
        let later = Date(timeIntervalSince1970: 1_800_000_000).addingTimeInterval(60 + 2 * 3600)
        let st = await store.state(app: "Messages", sender: "No Name", now: later)
        #expect(st.messages.isEmpty && st.level == .none)
        // an identified sender keeps its 7-day window
        try await store.record(app: "Messages", sender: "+49 1534 1", body: "x", level: .quiet, now: Date(timeIntervalSince1970: 1_800_000_000))
        #expect(await store.state(app: "Messages", sender: "+49 1534 1", now: later).messages.count == 1)
    }

    @Test func identifiedSenderKeepsTheRiseRuleForLoud() async throws {
        let d = try await run([("pay the fee", .money_bait, sig()), ("pay now", .money_bait, sig())])
        #expect(d.map(\.post) == [true, false])
    }

    @Test func neverPostsWhenLevelDrops() async throws {
        let d = try await run([("pay fee", .money_bait, sig()), ("ok thanks", .normal, sig())])
        #expect(d.map(\.post) == [true, false])
    }
}
