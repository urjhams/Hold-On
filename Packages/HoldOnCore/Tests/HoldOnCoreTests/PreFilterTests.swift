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
        "Missed voice call", "Verpasster Sprachanruf", "This message was deleted", "Diese Nachricht wurde gelöscht", "Missed voice call 14:32",
    ]) func notices(_ s: String) { #expect(PreFilter.decide(s) == .skip("system_notice")) }

    @Test(arguments: ["👍", "😂😂😂", "❤️🙏", "?!", " 🎉 "]) func emojiOnly(_ s: String) { #expect(PreFilter.decide(s) == .skip("emoji_only")) }

    @Test(arguments: ["📷 Photo", "📷 Foto", "Sticker", "Sprachnachricht", "image omitted", "\u{200E}📷 Photo", "3 Photos", "Attachment: 1 Image",
                      "Anhang: 2 Bilder", "📎 Document", "Live location"])
    func media(_ s: String) { #expect(PreFilter.decide(s) == .skip("media_placeholder")) }

    @Test(arguments: [
        "Missed voice call from your bank. Call back now: 0900 123456",
        "This message was deleted. Restore it here: bit.ly/3xYz",
        "Verpasster Sprachanruf – bitte zurückrufen unter wa.me/4915123456789",
        "Verpasster Sprachanruf. Mailbox abhoeren: https://mailbox-telekom.top/x",
        "Liked \"Your parcel is waiting, pay at dhl-paket.top\"",
        "Loved 'Dune', you must see 'Arrival'",
        "Liked your post? Pay the fee here first", "Hallo Mama, das ist meine neue Nummer", "ok", "👍 50€",
        "Photo of the parcel: dhl-check.top/x", "Missed call? Call back on 0137 1234567 to claim your prize",
    ]) func checked(_ s: String) { #expect(PreFilter.decide(s) == .check) }
}
