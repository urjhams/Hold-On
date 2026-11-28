import Testing
@testable import HoldOnCore

/// Section 6c: "claims to be your saved contact". Fictional contacts only.
@Suite struct ContactClaimTests {
    let mama = SavedContact(id: "c-mama", names: ["Mama"])
    let lena = SavedContact(id: "c-lena", names: ["Lena", "Lena Weber"])
    let opener = "Hallo Mama, das ist meine neue Nummer. Mein Handy ist kaputt."

    @Test func unknownSenderNamingSavedMamaIsAClaimWithCall() {
        let s = SignalExtractor.extract(body: opener, sender: "No Name")
        let c = ContactClaims.detect(body: opener, senderKind: s.senderKind, contacts: [lena, mama])
        #expect(c?.contactID == "c-mama")
        #expect(c?.contactName == "Mama")
        #expect(c?.role == "mama")
        #expect(c?.canCall == true)
        #expect(c?.span == Span(location: 6, length: 4))
    }

    @Test func sameTextFromTheSavedContactIsNoClaim() {
        let s = SignalExtractor.extract(body: opener, sender: "Mama")
        #expect(s.senderKind == .contact)
        #expect(ContactClaims.detect(body: opener, senderKind: s.senderKind, contacts: [mama]) == nil)
    }

    @Test func noPermissionKeepsTheRoleButNoCallAndPolicyIsUnchanged() {
        let s = SignalExtractor.extract(body: opener, sender: "No Name")
        let c = ContactClaims.detect(body: opener, senderKind: s.senderKind, contacts: [])
        #expect(c?.role == "mama")
        #expect(c?.canCall == false)
        // The claim never changes the alert level: the opener stays as policy B decides.
        for l in Label.allCases {
            #expect(AlertPolicy.level(label: l, signals: s) == AlertPolicy.level(label: l, signals: s, modelTrusted: true, contactNeedsSignal: true))
        }
    }

    @Test func savedFirstNameAndFullName() {
        #expect(ContactClaims.detect(body: "Hi, hier ist Lena, neue Nummer", senderKind: .unknown, contacts: [lena])?.contactID == "c-lena")
        #expect(ContactClaims.detect(body: "Lena Weber here, new phone", senderKind: .unknown, contacts: [lena])?.contactID == "c-lena")
    }

    @Test func wholeWordsOnlyAndShortNamesIgnored() {
        let ann = SavedContact(id: "c-ann", names: ["Ann"]), jo = SavedContact(id: "c-jo", names: ["Jo"])
        #expect(ContactClaims.detect(body: "Hannah sagt hallo", senderKind: .unknown, contacts: [ann]) == nil)
        #expect(ContactClaims.detect(body: "Jo, kannst du kurz helfen?", senderKind: .unknown, contacts: [jo]) == nil)
    }

    @Test func commonWordsAndOrderDoNotPickTheWrongContact() {
        let bill = SavedContact(id: "c-bill", names: ["Bill"]), don = SavedContact(id: "c-don", names: ["Don"])
        #expect(ContactClaims.detect(body: "Your bill is overdue, pay today", senderKind: .unknown, contacts: [bill])?.contactID == nil)
        #expect(ContactClaims.detect(body: "I don't know", senderKind: .unknown, contacts: [don]) == nil)
        // earliest name in the text wins, whatever the contact order
        #expect(ContactClaims.detect(body: "Hallo Mama, Lena hat mir deine Nummer gegeben", senderKind: .unknown, contacts: [lena, mama])?.contactID == "c-mama")
    }

    @Test func loudFollowUpFindsTheClaimInTheThread() {
        let c = ContactClaims.detect(body: "Kannst du mir heute 1.450 € überweisen?", history: [opener, "Wie geht es dir?"], senderKind: .unknown, contacts: [mama])
        #expect(c?.contactID == "c-mama")
    }

    @Test func brandAndPlainTextAreNoClaim() {
        #expect(ContactClaims.detect(body: "Hallo Mama", senderKind: .brand, contacts: [mama]) == nil)
        #expect(ContactClaims.detect(body: "Ihr Paket kommt morgen", senderKind: .unknown, contacts: [mama, lena]) == nil)
    }

    @Test func bossRoleWithoutContact() {
        let c = ContactClaims.detect(body: "Hi, it's your boss. Are you at your desk?", senderKind: .unknown, contacts: [lena])
        #expect(c?.role == "boss")
        #expect(c?.canCall == false)
    }
}
