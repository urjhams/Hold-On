import Foundation

/// Mock data for previews: the CLAUDE.md section 9 demo scenarios. Numbers are fictional (UK Ofcom drama range).
enum DKMock {
    static let now = Calendar.current.date(from: DateComponents(year: 2026, month: 11, day: 28, hour: 9, minute: 41)) ?? Date()
    static func ago(_ minutes: Double) -> Date { now.addingTimeInterval(-minutes * 60) }

    /// UTF-16 span of the first occurrence of `part` in `text` (how the app gets spans from HoldOnCore.Span).
    static func span(_ text: String, _ part: String) -> DKHighlight {
        let r = (text as NSString).range(of: part)
        return DKHighlight(location: r.location, length: r.length)
    }

    static func msg(_ id: String, _ text: String, _ minutesAgo: Double, _ status: DKStatus, _ marks: [String] = [],
                    turning: Bool = false, new: Bool = false) -> DKMessage {
        DKMessage(id: id, text: text, date: ago(minutesAgo), status: status, highlights: marks.map { span(text, $0) },
                  isTurningPoint: turning, isNew: new)
    }

    // Scenario 1: "Hallo Mama" from an unknown number. Opener quiet, small talk, then money -> loud.
    static let mama1 = "Hallo Mama, hier ist Lena. Das ist meine neue Nummer, mein Handy ist kaputt gegangen."
    static let mama2 = "Kannst du die alte Nummer bitte löschen? ❤️"
    static let mama3 = "Ich muss heute dringend eine Rechnung bezahlen. Kannst du mir 1.450 € überweisen? Ich zahle es morgen zurück."

    static let halloMamaLoud = DKConversationDetail(
        sender: "+44 7700 900123", app: .messages, status: .level(.loud), verdict: .impersonation(claimedContact: "Lena"),
        facts: [.notInContacts, .claimsToBe("Lena"), .newNumber, .asksForMoney],
        messages: [
            msg("m1", mama1, 15 * 60 + 39, .level(.quiet), ["neue Nummer", "Handy ist kaputt"], turning: true),
            msg("m2", mama2, 15 * 60 + 37, .level(.quiet)),
            msg("m3", mama3, 0, .level(.loud), ["1.450 €", "überweisen"], new: true),
        ],
        action: .callSavedContact(name: "Lena", phoneNumber: "+44 7700 900456"))

    static let halloMamaQuiet = DKConversationDetail(
        sender: "+44 7700 900123", app: .messages, status: .level(.quiet), verdict: .suspicious,
        facts: [.notInContacts, .newNumber],
        messages: [msg("m1", mama1, 0, .level(.quiet), ["neue Nummer", "Handy ist kaputt"], turning: true, new: true)],
        action: .holdOffMoneyAndCodes)

    // Scenario 2: boss gift card, English, no contact match.
    static let boss1 = "Hi, it's Thomas. Are you at your desk? I need a quick favour, I'm stuck in a meeting."
    static let boss2 = "Please buy 4 Apple gift cards of 100 € each and send me photos of the codes. I'll pay you back today."
    static let bossGiftCard = DKConversationDetail(
        sender: "+44 7700 900789", app: .whatsapp, status: .level(.loud), verdict: .impersonation(claimedContact: nil),
        facts: [.notInContacts, .giftCards, .asksForMoney, .asksForCode],
        messages: [
            msg("b1", boss1, 4, .level(.quiet), turning: true),
            msg("b2", boss2, 0, .level(.loud), ["Apple gift cards", "100 €", "send me photos of the codes"], new: true),
        ],
        action: .callNumberYouKnow)

    // Scenario 3: genuine DHL notice, then a spoofed one with a risky link from the same sender ID.
    static let dhl1 = "DHL: Ihre Sendung 00340434 wird heute zwischen 10:00 und 14:00 zugestellt."
    static let dhl2 = "DHL: Ihr Paket konnte nicht zugestellt werden. Bitte bestätigen Sie Ihre Adresse: dhl-paket-hilfe.top/de"
    static let dhlRiskyLink = DKConversationDetail(
        sender: "DHL", app: .messages, status: .level(.loud), verdict: .riskyLink(brand: "DHL"),
        facts: [.brandNameCanBeFaked("DHL"), .riskyLink],
        messages: [
            msg("d1", dhl1, 26 * 60, .level(.none)),
            msg("d2", dhl2, 0, .level(.loud), ["dhl-paket-hilfe.top/de"], turning: true, new: true),
        ],
        action: .useOfficialApp(brand: "DHL"))

    // Scenario 4: friend, nothing found; a short Vietnamese message from a contact, not judged.
    static let friend = DKConversationDetail(
        sender: "Jonas", app: .whatsapp, status: .level(.none), verdict: .nothingFound,
        messages: [msg("f1", "Bin in 10 Minuten da, soll ich Brötchen mitbringen?", 0, .level(.none), new: true)],
        action: .none)

    static let notJudgedLanguage = DKConversationDetail(
        sender: "Minh", app: .messages, status: .notJudged(.languageNotSupported), verdict: .nothingFound,
        messages: [msg("v1", "Mi h via", 0, .notJudged(.languageNotSupported), new: true)],
        action: .none)

    // Scenario 7: WhatsApp group, not judged by the model; a risky link in a group -> loud by the link rule.
    static let groupRiskyLink = DKConversationDetail(
        sender: "Familie 🏡", app: .whatsapp, isGroup: true, status: .level(.loud, rulesOnly: .groupChat),
        verdict: .riskyLink(brand: nil), facts: [.riskyLink],
        messages: [msg("g1", "Gratis 500 € Gutschein für alle! Nur heute: bit.ly/4xGratis", 0, .level(.loud, rulesOnly: .groupChat),
                       ["bit.ly/4xGratis"], turning: true, new: true)],
        action: .dontOpenLink)

    static let results: [DKResultRow] = [
        DKResultRow(id: "r1", sender: "+44 7700 900123", app: .messages, date: ago(0), excerpt: mama3,
                    status: .level(.loud), verdict: .impersonation(claimedContact: "Lena")),
        DKResultRow(id: "r2", sender: "Familie 🏡", app: .whatsapp, isGroup: true, date: ago(3), excerpt: "Gratis 500 € Gutschein für alle! Nur heute: bit.ly/4xGratis",
                    status: .level(.loud, rulesOnly: .groupChat), verdict: .riskyLink(brand: nil)),
        DKResultRow(id: "r3", sender: "Fußball Eltern", app: .whatsapp, isGroup: true, date: ago(12), excerpt: "Training fällt morgen aus, bitte weitersagen.",
                    status: .notChecked(.groupChat), verdict: .nothingFound),
        DKResultRow(id: "r4", sender: "Minh", app: .messages, date: ago(40), excerpt: "Mi h via",
                    status: .notJudged(.languageNotSupported), verdict: .nothingFound),
        DKResultRow(id: "r5", sender: "Jonas", app: .whatsapp, date: ago(55), excerpt: "Bin in 10 Minuten da, soll ich Brötchen mitbringen?",
                    status: .level(.none), verdict: .nothingFound),
        DKResultRow(id: "r6", sender: "Oma", app: .whatsapp, date: ago(70), excerpt: "📷 Foto",
                    status: .notChecked(.noText), verdict: .nothingFound),
        DKResultRow(id: "r7", sender: nil, app: .messages, date: ago(15 * 60 + 39), excerpt: mama1,
                    status: .level(.quiet), verdict: .suspicious),
    ]

    static func sampleNotification(_ lang: DKLanguage) -> DKNotificationCopy.Content {
        DKNotificationCopy.make(verdict: .impersonation(claimedContact: "Lena"), status: .level(.loud), sender: "+44 7700 900123",
                                body: mama3, earlier: mama1, action: halloMamaLoud.action, lang: lang)!
    }
}
