import Foundation
import Testing
@testable import HoldOnCore

/// "Trust this sender": model-only alerts are downgraded for that exact app + sender key; hard signals stay LOUD.
@Suite struct TrustedSenderTests {
    let vodafone = "Vodafone"
    func lvl(_ label: Label, _ body: String, sender: String = "Vodafone", trusted: Bool) -> (AlertLevel, AlertPolicy.Reason) {
        AlertPolicy.level(label: label, signals: SignalExtractor.extract(body: body, sender: sender), contactNeedsSignal: true, trustedSender: trusted)
    }
    let bill = "Ihre Vodafone-Rechnung über 39,99 € ist fällig. Bitte zahlen Sie bis zum 05.12."

    @Test func trustedBillingReminderIsNeverLoud() {
        #expect(lvl(.phishing, bill, trusted: false).0 == .loud)            // the false alarm this feature fixes
        #expect(lvl(.phishing, bill, trusted: true) == (.quiet, .trustedSender))
        #expect(lvl(.suspicious, bill, trusted: true).0 == .none)
        #expect(lvl(.normal, bill, trusted: true).0 == .none)
    }

    @Test func trustedSenderRiskyLinkStaysLoud() {
        #expect(lvl(.normal, "Ihre Rechnung: vodafone-rechnung.top/zahlen", trusted: true) == (.loud, .trustedHardSignal))
    }

    @Test func trustedSenderCodeOrPasswordRequestStaysLoud() {
        let code = "Bitte senden Sie uns den Code aus der SMS, um Ihren Vertrag zu bestätigen."
        #expect(SignalExtractor.extract(body: code, sender: vodafone).codeRequest)
        #expect(lvl(.normal, code, trusted: true) == (.loud, .trustedHardSignal))
        #expect(lvl(.suspicious, "Bitte bestätigen Sie Ihr Passwort und Ihre Kreditkartennummer.", trusted: true).0 == .loud)
    }

    @Test func noTrustButtonForImpersonationSharedKeysOrGroups() {
        #expect(TrustedSenders.canOffer(sender: vodafone, isGroup: false, isImpersonation: false))
        #expect(!TrustedSenders.canOffer(sender: "+44 7700 900123", isGroup: false, isImpersonation: true))
        #expect(!TrustedSenders.canOffer(sender: "Maybe: Lena", isGroup: false, isImpersonation: false))
        #expect(!TrustedSenders.canOffer(sender: "No Name", isGroup: false, isImpersonation: false))
        #expect(!TrustedSenders.canOffer(sender: "Familie", isGroup: true, isImpersonation: false))
    }

    @Test func removingTrustRestoresNormalBehaviour() throws {
        let store = TrustedSenders(url: FileManager.default.temporaryDirectory.appendingPathComponent("trusted-\(UUID().uuidString).json"))
        try store.add(app: "Messages", sender: vodafone)
        try store.add(app: "Messages", sender: "Maybe: Lena")              // refused: unresolved key
        #expect(store.contains(app: "Messages", sender: vodafone))
        #expect(!store.contains(app: "WhatsApp", sender: vodafone))       // exact app + sender key only
        #expect(store.all().count == 1)
        #expect(lvl(.phishing, bill, trusted: store.contains(app: "Messages", sender: vodafone)).0 == .quiet)
        try store.remove(id: store.all()[0].id)
        #expect(!store.contains(app: "Messages", sender: vodafone))
        #expect(lvl(.phishing, bill, trusted: store.contains(app: "Messages", sender: vodafone)).0 == .loud)
    }
}

/// iOS live translation: the "Translated:" label is not part of the message.
@Suite struct TranslationLabelTests {
    @Test func stripsLabelOnly() {
        #expect(PreFilter.strippingTranslationLabel("Translated: Your bill of €39.99 is due.") == "Your bill of €39.99 is due.")
        #expect(PreFilter.strippingTranslationLabel("Übersetzt:\nDeine Rechnung ist fällig.") == "Deine Rechnung ist fällig.")
        #expect(PreFilter.strippingTranslationLabel("I translated: the doc is ready") == "I translated: the doc is ready")
        #expect(PreFilter.strippingTranslationLabel("Hallo Mama") == "Hallo Mama")
        #expect(PreFilter.strippingTranslationLabel("Translated:") == "")    // empty -> PreFilter skips it
    }
}
