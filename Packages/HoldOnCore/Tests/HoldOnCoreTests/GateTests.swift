import Testing
@testable import HoldOnCore

/// Section 6d confidence gate + policy, section 10 notification copy, new deterministic signals.
@Suite struct GateTests {
    @Test(arguments: ["Mi h via", "lol ok", "Anh oi em toi roi", "Ciao come stai oggi", "Selam nasılsın kanka"])
    func untrusted(_ s: String) { #expect(!ConfidenceGate.assess(s).trusted) }

    @Test(arguments: ["Kannst du mir bitte 1500 € überweisen? Ist dringend", "Hallo Mama, das ist meine neue Nummer",
                      "Your parcel is waiting, pay the fee", "Treffen wir uns um 8 am Bahnhof", "ok see you at 7"])
    func trusted(_ s: String) { #expect(ConfidenceGate.assess(s).trusted) }

    func decide(_ body: String, sender: String, label: Label, needs: Bool = false) -> (AlertLevel, AlertPolicy.Reason) {
        AlertPolicy.level(label: label, signals: SignalExtractor.extract(body: body, sender: sender),
                          modelTrusted: ConfidenceGate.assess(body).trusted, contactNeedsSignal: needs)
    }

    @Test(arguments: Label.allCases) func miHViaFromContactNeverAlerts(_ l: Label) {
        #expect(decide("Mi h via", sender: "Linh", label: l) == (.none, l == .normal ? .untrustedNoSignal : .untrustedNoSignal))
    }

    @Test func germanMoneyRequestFromContactIsLoud() {
        #expect(decide("Mama, kannst du mir bitte 1500 € überweisen? Ist dringend", sender: "Lena", label: .impersonation).0 == .loud)
        // Even untrusted (short), the money signal lets the label through for a contact.
        #expect(decide("500€ schnell bitte", sender: "Lena", label: .money_bait).0 == .loud)
    }

    @Test func untrustedUnknownIsAtMostQuietUnlessDeterministic() {
        #expect(decide("Mi h via", sender: "No Name", label: .impersonation) == (.quiet, .untrustedCapped))
        #expect(decide("Mi h via", sender: "No Name", label: .normal) == (.none, .normal))
        #expect(decide("Gift card 100", sender: "No Name", label: .suspicious) == (.loud, .suspiciousStrongSignal))
        #expect(decide("Gift card 100", sender: "No Name", label: .money_bait) == (.loud, .untrustedStrongSignal))
        // Aikido round 3: a guessed "normal" no longer hides a deterministic signal (was (.none, .normal)).
        #expect(decide("500€ ok", sender: "No Name", label: .normal) == (.quiet, .untrustedCapped))
        #expect(decide("ok bit.ly/3xYz", sender: "No Name", label: .normal) == (.loud, .riskyLinkUnknownSender))
    }

    @Test func safeCandidateRuleOnlyGatesSuspiciousFromContacts() {
        let b = "Hast du heute Abend kurz Zeit für mich?"
        #expect(decide(b, sender: "Lena", label: .suspicious, needs: true) == (.none, .contactNoSignal))
        #expect(decide(b, sender: "Lena", label: .impersonation, needs: true) == (.loud, .scamLabel))
        #expect(decide(b, sender: "No Name", label: .suspicious, needs: true) == (.quiet, .suspicious))
        #expect(decide("Schick mir bitte den Code aus der SMS, danke", sender: "Lena", label: .suspicious, needs: true) == (.quiet, .suspicious))
    }

    @Test func newSignals() {
        #expect(SignalExtractor.extract(body: "Hallo Mama, das ist meine neue Nummer", sender: "x").newNumber)
        #expect(SignalExtractor.extract(body: "My phone is broken, this is my new number", sender: "x").newNumber)
        #expect(SignalExtractor.extract(body: "Bitte bestätige dein Passwort und Geburtsdatum", sender: "x").personalData)
        #expect(SignalExtractor.extract(body: "Bitte rufen Sie uns an: 0800 123 4567", sender: "x").callback)
        #expect(!SignalExtractor.extract(body: "Ruf mich zurück wenn du kannst", sender: "x").callback)
        #expect(!SignalExtractor.extract(body: "Bin um 8 da, bis gleich", sender: "x").deterministic)
    }

    @Test func noDuplicatedSenderPrefix() {
        #expect(NotificationCopy.senderLine(sender: "DHL", excerpt: "DHL: Ihr Paket wartet") == "DHL: Ihr Paket wartet")
        #expect(NotificationCopy.senderLine(sender: "DHL", excerpt: "dhl: Ihr Paket wartet") == "dhl: Ihr Paket wartet")
        #expect(NotificationCopy.senderLine(sender: "DHL", excerpt: "Ihr Paket wartet") == "DHL: Ihr Paket wartet")
        #expect(NotificationCopy.senderLine(sender: "Lena", excerpt: "Lenas Geburtstag ist morgen") == "Lena: Lenas Geburtstag ist morgen")
    }
}
