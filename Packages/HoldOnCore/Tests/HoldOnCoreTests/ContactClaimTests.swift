import Testing
@testable import HoldOnCore

/// Section 6c (c): only SELF-IDENTIFICATION matches a saved contact; greetings name the recipient. Fictional contacts only.
@Suite struct ContactClaimTests {
    let mama = SavedContact(id: "c-mama", names: ["Mama"])
    let lena = SavedContact(id: "c-lena", names: ["Lena"])
    let michael = SavedContact(id: "c-mb", names: ["Michael", "Michael Brandt"])
    let papa = SavedContact(id: "c-papa", names: ["Papa"])
    var all: [SavedContact] { [mama, lena, michael, papa] }
    func claim(_ s: String, _ kind: SenderKind = .unknown, _ c: [SavedContact]? = nil) -> ContactClaim? {
        ContactClaims.detect(body: s, senderKind: kind, contacts: c ?? all)
    }

    @Test func selfIdentifiedLenaGetsTheButton() {
        let c = claim("Hallo Mama, ich bin's, Lena. Neue Nummer")
        #expect(c?.contactID == "c-lena")
        #expect(c?.contactName == "Lena")
        #expect(c?.canCall == true)
    }

    @Test func greetingOnlyGivesGenericLineNoButton() {
        let c = claim("Hallo Mama, neue Nummer")
        #expect(c != nil)
        #expect(c?.canCall == false)          // never the saved "Mama": she is the recipient's mother, not the sender
        #expect(c?.role == "mama")
    }

    @Test func fullNameSelfIdentification() {
        let c = claim("Hi, it's Michael Brandt. Are you at your desk?")
        #expect(c?.contactID == "c-mb")
        #expect(c?.contactName == "Michael Brandt")
        #expect(claim("Michael Brandt here, quick favour?")?.contactID == "c-mb")
    }

    @Test func greetingMeByMyFirstNameIsNoMatch() {
        let me = SavedContact(id: "c-me", names: ["Quan", "Quan Nguyen"])   // the user's own card
        #expect(claim("Hi Quan, your parcel is waiting", .unknown, [me]) == nil)
        #expect(claim("Hey Lena, kannst du kurz helfen?") == nil)
    }

    @Test func roleSelfIdentification() {
        #expect(claim("Hier ist Papa, mein Handy ist kaputt")?.contactID == "c-papa")
        let son = claim("it's your son, new phone")
        #expect(son?.role == "son")
        #expect(son?.canCall == false)
    }

    @Test func savedContactSenderOrBrandIsNoClaim() {
        #expect(claim("Hallo Mama, ich bin's, Lena. Neue Nummer", .contact) == nil)
        #expect(claim("Hallo Mama, ich bin's, Lena", .brand) == nil)
    }

    @Test func noPermissionGenericOnlyAndPolicyUnchanged() {
        let body = "Hallo Mama, ich bin's, Lena. Neue Nummer"
        let c = claim(body, .unknown, [])
        #expect(c != nil)
        #expect(c?.canCall == false)
        // Wording only: AlertPolicy takes no contacts or claim at all, so levels cannot depend on them.
    }

    @Test func ordinaryWordsAreNotNames() {
        #expect(claim("Ich bin müde, bis morgen") == nil)
        #expect(claim("It's raining, take an umbrella") == nil)
        #expect(claim("Your bill is overdue", .unknown, [SavedContact(id: "b", names: ["Bill"])]) == nil)
    }

    @Test func contactsAreReadOnlyAfterASelfIdentification() {
        #expect(ContactClaims.selfIdentifies(in: ["Hallo Mama, ich bin's, Lena"]))
        #expect(ContactClaims.selfIdentifies(in: ["Kannst du überweisen?", "Michael Brandt here"]))
        #expect(!ContactClaims.selfIdentifies(in: ["Hallo Mama, neue Nummer", "Hold On test 3: title wiring, please ignore"]))
    }

    @Test func loudFollowUpFindsTheClaimInTheThread() {
        let c = ContactClaims.detect(body: "Kannst du mir heute 1.450 € überweisen?",
                                     history: ["Hallo Mama, ich bin's, Lena. Neue Nummer", "Wie geht es dir?"], senderKind: .unknown, contacts: all)
        #expect(c?.contactID == "c-lena")
    }
}
