import Foundation
import Testing
@testable import HoldOnCore

/// Tonight's real scenario 1 run, replayed with fixed labels: iOS renamed the stranger "Maybe: Lena" after the opener.
@Suite struct SenderContinuityTests {
    let lena = SavedContact(id: "c-lena", names: ["Lena"])
    let number = "+44 7700 900123"
    let opener = "Hallo Mama, ich bin's, Lena. Das ist meine neue Nummer, die alte ist kaputt."

    func store() -> HistoryStore {
        HistoryStore(url: FileManager.default.temporaryDirectory.appendingPathComponent("cont-" + UUID().uuidString + ".json"))
    }

    /// One check as the intent runs it: continuity -> state -> claim -> policy -> record.
    func step(_ h: HistoryStore, sender raw: String, body: String, label: Label, at t: Date)
        async throws -> (sender: String, source: SenderContinuity.Source, d: AlertPolicy.Decision, claim: ContactClaim?, historyN: Int) {
        let (sender, source) = SenderContinuity.resolve(sender: raw, threads: await h.threads(app: "Messages", now: t), now: t)
        let signals = SignalExtractor.extract(body: body, sender: sender)
        let state = await h.state(app: "Messages", sender: sender, now: t)
        let claim = ContactClaims.detect(body: body, history: state.messages.map(\.text), senderKind: signals.senderKind, contacts: [lena])
        let d = AlertPolicy.decide(label: label, signals: signals, body: body, state: state,
                                   sharedSender: SignalExtractor.isPlaceholder(sender), modelTrusted: true, contactNeedsSignal: true)
        try await h.record(app: "Messages", sender: sender, body: body, level: d.level, now: t)
        return (sender, source, d, claim, state.messages.count)
    }

    @Test func tonightsSequenceStaysOneThread() async throws {
        let h = store(), t0 = Date()
        let s1 = try await step(h, sender: number, body: opener, label: .suspicious, at: t0)
        #expect(s1.d.level == .quiet && s1.d.post)
        #expect(s1.claim?.contactID == "c-lena")

        let s2 = try await step(h, sender: "Maybe: Lena", body: "Wie geht es dir? Hab dich lieb", label: .suspicious, at: t0 + 30)
        #expect(s2.sender == number && s2.source == .thread)
        #expect(s2.historyN == 1)
        #expect(!s2.d.post)                                  // level unchanged: no new alert

        let s3 = try await step(h, sender: "Maybe: Lena", body: "Kannst du mir heute noch 1.450 € überweisen? Ist dringend, erkläre es dir später",
                                label: .impersonation, at: t0 + 60)
        #expect(s3.sender == number && s3.historyN == 2)     // the model sees the opener
        #expect(s3.d.level == .loud && s3.d.post)
        #expect(s3.d.quote == opener)                        // "Earlier:" quotes the opener
        #expect(s3.claim?.contactID == "c-lena")             // Lena line + call button
    }

    @Test func maybeFromTheFirstMessageIsAnUnknownSenderWithItsOwnKey() async throws {
        let h = store()
        let s = try await step(h, sender: "Maybe: Lena", body: "Hallo Mama, wie geht es dir?", label: .suspicious, at: Date())
        #expect(s.source == .maybeKey && s.sender == "Maybe: Lena")
        #expect(SignalExtractor.senderKind(s.sender) == .unknown)
        #expect(s.d.level == .quiet && s.d.post)
    }

    @Test func aRealSavedLenaIsUnaffected() async throws {
        let h = store(), t0 = Date()
        _ = try await step(h, sender: number, body: opener, label: .suspicious, at: t0)
        let s = try await step(h, sender: "Lena", body: "Bin gleich da", label: .normal, at: t0 + 30)
        #expect(s.source == .asIs && s.sender == "Lena")
        #expect(SignalExtractor.senderKind("Lena") == .contact)
        #expect(s.claim == nil && s.historyN == 0)
    }

    @Test func otherLocalisationsAndNoMatch() async throws {
        #expect(SiriSuggestion.hint("Vielleicht: Lena") == "Lena")
        #expect(SiriSuggestion.hint("Maybe:" + String(UnicodeScalar(0xA0)!) + "Lena") == "Lena")
        #expect(SignalExtractor.senderKind("Vielleicht: Lena") == .unknown)
        #expect(SiriSuggestion.hint("Maybelline") == nil)
        let h = store(), t0 = Date()
        _ = try await step(h, sender: number, body: "Hi, it's Michael Brandt. Are you at your desk?", label: .suspicious, at: t0)
        let s = try await step(h, sender: "Maybe: Lena", body: "Hallo?", label: .normal, at: t0 + 30)
        #expect(s.source == .maybeKey)                       // a thread that claimed someone else is not joined
        let m = try await step(h, sender: "Maybe: Michael", body: "Hallo?", label: .normal, at: t0 + 60)
        #expect(m.sender == number && m.source == .thread)
    }
}
