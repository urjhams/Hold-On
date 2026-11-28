import Testing
@testable import HoldOnCore

@Suite struct SenderDerivationTests {
    @Test(arguments: ["+44 7700 900123", "+447700900123", "07700 900123", "+49 151 23456789"])
    func noNameWithNumberInTitleUsesTheNumber(_ title: String) {
        let d = SenderDerivation.derive(sender: "No Name", title: title)
        #expect(d.source == .titleNumber)
        #expect(d.sender == title)
        #expect(SignalExtractor.senderKind(d.sender) == .unknown)
        #expect(!SignalExtractor.isPlaceholder(d.sender))   // so the v1 stand-in is NOT applied
    }

    @Test(arguments: [nil, "", "No Name", "Mama", "Hold On"] as [String?])
    func noNameWithoutNumberKeepsPlaceholder(_ title: String?) {
        let d = SenderDerivation.derive(sender: "No Name", title: title)
        #expect(d == ("No Name", .placeholder))
        #expect(SignalExtractor.senderKind(d.sender) == .unknown)   // a name-like Title never makes a stranger a contact
    }

    @Test func unknownShapedTitles() {
        #expect(SenderDerivation.derive(sender: "No Name", title: "~Kevin") == ("~Kevin", .titleUnknownShape))
        #expect(SenderDerivation.derive(sender: "Unknown", title: "someone@example.com") == ("someone@example.com", .titleUnknownShape))
    }

    @Test func realSenderWins() {
        #expect(SenderDerivation.derive(sender: "Lena", title: "Lena") == ("Lena", .sender))
        #expect(SenderDerivation.derive(sender: "+44 7700 900123", title: "+44 7700 900123") == ("+44 7700 900123", .sender))
    }

    @Test func shortCodesAndDatesAreNotNumbers() {
        #expect(SenderDerivation.phoneNumber(in: "DHL") == nil)
        #expect(SenderDerivation.phoneNumber(in: "12345") == nil)
    }
}
