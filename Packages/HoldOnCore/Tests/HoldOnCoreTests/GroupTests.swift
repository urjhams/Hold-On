import Testing
@testable import HoldOnCore

/// CLAUDE.md §3 / scenario 7: a group chat never reaches the model; only the risky-link rule runs, from any sender.
@Suite struct GroupTests {
    func group(_ body: String, member: String = "~Kai", prev: AlertLevel = .none) -> AlertPolicy.Decision {
        let state = prev == .none ? SenderState() : SenderState(messages: [StoredMessage(text: "x", date: .now, level: prev)])
        return AlertPolicy.group(signals: SignalExtractor.extract(body: body, sender: member), state: state)
    }

    @Test func plainGroupTextNoAlert() {
        let d = group("Wer bringt morgen Getränke mit?")
        #expect(d.level == .none && !d.post && d.reason == .groupNoModel)
    }

    @Test func moneyOrScamWordingStillNoAlert() {
        // No model in groups: wording alone never alerts, even scam-like wording.
        #expect(group("Kannst du mir 500 € überweisen? Hallo Mama, neue Nummer").level == .none)
    }

    @Test func detectorUsesWhatsAppSubtitle() {
        #expect(GroupDetection.groupName(app: "WhatsApp", title: "Kai", subtitle: "Familie 📦", sender: "Kai") == "Familie 📦")
        #expect(GroupDetection.groupName(app: "WhatsApp", title: "Kai", subtitle: "", sender: "Kai") == nil)   // 1:1
        #expect(GroupDetection.groupName(app: "WhatsApp", title: "Kai", subtitle: nil, sender: "Kai") == nil)
        #expect(GroupDetection.groupName(app: "Messages", title: "Kai", subtitle: "x", sender: "Kai") == nil)
    }

    @Test func savedContactShortenerInFamilyGroupIsQuiet() {
        let d = group("Fotos vom Wochenende: bit.ly/3xYzFoto", member: "Tante Anna")
        #expect(d.level == .quiet && d.post && d.reason == .groupLinkRule)
    }

    @Test func tildeNameRiskyLinkIsLoud() {
        #expect(group("Gratis Gutschein für alle: wa.me/4915100000000", member: "~Gewinnspiel").level == .loud)
    }

    @Test func numberMemberRiskyLinkIsLoud() {
        #expect(group("Gratis Gutschein für alle: wa.me/4915100000000", member: "+49 151 00000000").level == .loud)
    }

    @Test func friendQuietThenStrangerLoudStillPosts() {
        #expect(group("Gratis Gutschein: wa.me/4915100000000", member: "~Gewinnspiel", prev: .quiet).post)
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
