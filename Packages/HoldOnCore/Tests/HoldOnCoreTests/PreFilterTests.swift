import Testing
@testable import HoldOnCore

@Suite struct PreFilterTests {
    @Test(arguments: ["", "   ", "\n\t"]) func empty(_ s: String) { #expect(PreFilter.decide(s) == .skip("empty")) }

    @Test(arguments: [
        "Liked “See you at 8”", "Loved \"ok\"", "Laughed at “haha”", "Reacted 👍 to “Bin gleich da”",
        "Gefällt „Bis später“", "Hat „Danke!“ mit ❤️ markiert",
    ]) func reactions(_ s: String) { #expect(PreFilter.decide(s) == .skip("reaction")) }

    @Test(arguments: [
        "Messages and calls are end-to-end encrypted. No one outside of this chat can read them.",
        "Missed voice call", "Verpasster Sprachanruf", "This message was deleted", "Diese Nachricht wurde gelöscht",
    ]) func notices(_ s: String) { #expect(PreFilter.decide(s) == .skip("system_notice")) }

    @Test(arguments: ["📷 Photo", "📷 Foto", "Sticker", "Sprachnachricht", "image omitted"])
    func media(_ s: String) { #expect(PreFilter.decide(s) == .skip("media_placeholder")) }

    @Test(arguments: [
        "Liked your post? Pay the fee here first", "Hallo Mama, das ist meine neue Nummer", "ok", "👍",
        "Photo of the parcel: dhl-check.top/x", "Missed call? Call back on 0137 1234567 to claim your prize",
    ]) func checked(_ s: String) { #expect(PreFilter.decide(s) == .check) }
}
