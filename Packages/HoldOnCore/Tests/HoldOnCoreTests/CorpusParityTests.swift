import Foundation
import Testing
@testable import HoldOnCore

/// Swift vs Python extractor on a large private corpus (path in HOLDON_PARITY_CORPUS; skipped when unset).
@Suite struct CorpusParityTests {
    struct Row: Decodable { let body, sender: String; let shapes: [[Item]]; let money, gift_card, code_request: Bool; let kind: String
                       let personal_data, callback, new_number: Bool }
    enum Item: Decodable { case s(String), a([String])
        init(from d: Decoder) throws { let c = try d.singleValueContainer(); if let s = try? c.decode(String.self) { self = .s(s) } else { self = .a(try c.decode([String].self)) } }
    }

    @Test func pythonAndSwiftAgree() throws {
        guard let path = ProcessInfo.processInfo.environment["HOLDON_PARITY_CORPUS"] else { return }
        let lines = try String(contentsOfFile: path, encoding: .utf8).split(separator: "\n")
        var mismatches = 0
        for l in lines {
            let r = try JSONDecoder().decode(Row.self, from: Data(l.utf8))
            let s = SignalExtractor.extract(body: r.body, sender: r.sender)
            let py = r.shapes.map { pair -> String in
                var host = "", shapes: [String] = []
                for it in pair { switch it { case .s(let h): host = h; case .a(let a): shapes = a } }
                return host + ":" + shapes.joined(separator: "+")
            }
            let sw = s.links.map { $0.host + ":" + $0.shapes.joined(separator: "+") }
            if py != sw || r.money != s.money || r.gift_card != s.giftCard || r.code_request != s.codeRequest || r.kind != s.senderKind.rawValue
                || r.personal_data != s.personalData || r.callback != s.callback || r.new_number != s.newNumber {
                mismatches += 1
                if mismatches <= 5 { print("MISMATCH py=\(py) sw=\(sw) money \(r.money)/\(s.money) gift \(r.gift_card)/\(s.giftCard) code \(r.code_request)/\(s.codeRequest) kind \(r.kind)/\(s.senderKind)") }
            }
        }
        print("corpus parity: \(lines.count - mismatches)/\(lines.count)")
        #expect(mismatches == 0)
    }
}
