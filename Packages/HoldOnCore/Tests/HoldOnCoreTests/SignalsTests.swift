import Foundation
import Testing
@testable import HoldOnCore

/// KA§4b examples + controls in shared/link_cases.jsonl (also checked by ml/test_signals.py: rule parity, §6).
@Suite struct SignalsTests {
    struct Case: Decodable { let text, sender: String; let risky: Bool; let shapes: [String]; let links: Int? }
    static let cases: [Case] = {
        let url = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
            .appendingPathComponent("../../../../shared/link_cases.jsonl").standardized
        return ((try? String(contentsOf: url, encoding: .utf8)) ?? "").split(separator: "\n")
            .compactMap { try? JSONDecoder().decode(Case.self, from: Data($0.utf8)) }
    }()

    @Test func fixtureLoaded() { #expect(Self.cases.count >= 30) }

    @Test(arguments: cases.indices) func linkShapes(_ i: Int) {
        let c = Self.cases[i]
        let s = SignalExtractor.extract(body: c.text, sender: c.sender)
        #expect(s.hasRiskyLink == c.risky, "\(c.text)")
        #expect(s.links.flatMap(\.shapes) == c.shapes, "\(c.text)")
        if let n = c.links { #expect(s.links.count == n, "\(c.text)") }
    }

    @Test func senderKinds() {
        #expect(SignalExtractor.senderKind("+49 1534 1234567") == .unknown)
        #expect(SignalExtractor.senderKind("0176 1234567") == .unknown)
        #expect(SignalExtractor.senderKind("lily@icloud.com") == .unknown)
        #expect(SignalExtractor.senderKind("~Grace") == .unknown)
        #expect(SignalExtractor.senderKind("DHL") == .brand)
        #expect(SignalExtractor.senderKind("Mama") == .contact)
        #expect(SignalExtractor.senderKind("Chef Jan Vogel") == .contact)
        #expect(SignalExtractor.senderKind("(312) 555-0142") == .unknown)
        #expect(SignalExtractor.senderKind("\u{202A}+49 1512 3456789\u{202C}") == .unknown)
        #expect(SignalExtractor.senderKind("") == .unknown)
        #expect(SignalExtractor.senderKind("Unknown") == .unknown)
        // The iOS 27 notification trigger passes "No Name" for a non-contact (verified on the phone, 28 Nov).
        for p in ["No Name", "no name", " No  Name ", "\u{200E}No Name", "Kein Name", "Unbekannt", "Anonymous"] {
            #expect(SignalExtractor.senderKind(p) == .unknown, "\(p)")
            #expect(SignalExtractor.isPlaceholder(p), "\(p)")
        }
        #expect(SignalExtractor.senderKind("Noam") == .contact)
        #expect(SignalExtractor.senderKind("Name Nachname") == .contact)
    }

    @Test func moneyGiftCode() {
        #expect(SignalExtractor.extract(body: "Kannst du mir 1.450 € überweisen?", sender: "x").money)
        #expect(SignalExtractor.extract(body: "can you send $1,200 via Zelle", sender: "x").money)
        #expect(SignalExtractor.extract(body: "buy 4 Apple gift cards", sender: "x").giftCard)
        #expect(SignalExtractor.extract(body: "5 Google-Play-Karten à 100 €", sender: "x").giftCard)
        #expect(SignalExtractor.extract(body: "kannst du mir den Code weiterleiten", sender: "x").codeRequest)
        #expect(!SignalExtractor.extract(body: "bin gleich da", sender: "x").money)
        #expect(SignalExtractor.extract(body: "Can you send me 200 euros", sender: "x").money)
        #expect(SignalExtractor.extract(body: "I need EUR 500 today", sender: "x").money)
        let apple = SignalExtractor.extract(body: "Your Apple Account code is: 482913. Don't share it with anyone. @apple.com #482913", sender: "Apple")
        #expect(!apple.codeRequest && !apple.hasRiskyLink)
    }

    @Test func spansPointAtTheText() {
        let body = "Hi, schau mal: bit.ly/3xR9tQe und 50 €"
        let s = SignalExtractor.extract(body: body, sender: "+49 1534 1")
        let ns = body as NSString
        #expect(ns.substring(with: NSRange(location: s.links[0].span.location, length: s.links[0].span.length)) == "bit.ly/3xR9tQe")
        #expect(s.spans.contains { ns.substring(with: NSRange(location: $0.location, length: $0.length)) == "50 €" })
    }
}
