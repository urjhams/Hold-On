import Testing
@testable import HoldOnCore

/// CLAUDE.md §3 / scenario 7: a group chat never reaches the model; only the risky-link rule runs, from any sender.
@Suite struct GroupTests {
    func group(_ body: String, prev: AlertLevel = .none) -> AlertPolicy.Decision {
        let state = prev == .none ? SenderState() : SenderState(messages: [StoredMessage(text: "x", date: .now, level: prev)])
        return AlertPolicy.group(signals: SignalExtractor.extract(body: body, sender: "group:Family"), state: state)
    }

    @Test func plainGroupTextNoAlert() {
        let d = group("Wer bringt morgen Getränke mit?")
        #expect(d.level == .none && !d.post && d.reason == .groupNoModel)
    }

    @Test func moneyOrScamWordingStillNoAlert() {
        // No model in groups: wording alone never alerts, even scam-like wording.
        #expect(group("Kannst du mir 500 € überweisen? Hallo Mama, neue Nummer").level == .none)
    }

    @Test func riskyLinkInGroupIsLoud() {
        let d = group("Gratis Gutschein für alle: wa.me/4915100000000")
        #expect(d.level == .loud && d.post && d.reason == .groupLinkRule)
    }

    @Test func officialLinkNoAlert() {
        #expect(group("Sendungsverfolgung: dhl.de/sendungsverfolgung").level == .none)
    }

    @Test func sameGroupNoRepeatAlert() {
        #expect(!group("noch mal: wa.me/4915100000000", prev: .loud).post)
    }
}
