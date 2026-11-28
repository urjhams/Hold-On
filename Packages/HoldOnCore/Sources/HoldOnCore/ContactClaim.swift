import Foundation

/// Section 6c, deterministic layer only: an UNKNOWN sender whose message names a saved contact or a family / boss role.
/// Contact names stay on the user's own screen: never in the model prompt, logs, history files (hard rule 8).
/// The claim does not change the alert level (scenario 1: the "neue Nummer" opener stays quiet); it names the saved
/// contact in the alert and gives ONE action: call that contact on the SAVED number.
public struct SavedContact: Sendable, Equatable {
    public var id: String          // CNContact.identifier: the call action resolves the SAVED number from it
    public var names: [String]     // given name, nickname, "given family" (display only on the user's screen)
    public init(id: String, names: [String]) { self.id = id; self.names = names }
}

public struct ContactClaim: Sendable, Equatable {
    public var role: String?           // family / boss word found ("mama"), lower-cased
    public var contactID: String?      // a saved contact named in the message
    public var contactName: String?    // shown on the user's screen only
    public var span: Span
    public var canCall: Bool { contactID != nil }
}

public enum ContactClaims {
    static let roles: Set<String> = [
        "mama", "mami", "mutti", "mum", "mom", "mommy", "mummy", "papa", "papi", "vati", "dad", "daddy",
        "oma", "opa", "omi", "grandma", "grandpa", "granny", "nana",
        "sohn", "tochter", "son", "daughter", "bruder", "schwester", "brother", "sister",
        "onkel", "tante", "uncle", "auntie", "aunt", "schatz", "chef", "chefin", "boss",
    ]
    static let minNameLength = 3   // ponytail: shorter names ("Jo") match too much text

    /// Words of a text, lower-cased, with UTF-16 ranges (letters and digits only).
    static func words(_ s: String) -> [(String, NSRange)] {
        guard let re = try? NSRegularExpression(pattern: #"[\p{L}\p{N}'’]+"#) else { return [] }   // "don't" is one word
        let ns = s as NSString
        return re.matches(in: s, range: NSRange(location: 0, length: ns.length)).map { (ns.substring(with: $0.range).lowercased(), $0.range) }
    }

    /// The new message first, then the earlier messages of the thread (newest first): the loud money request of scenario 1
    /// usually doesn't repeat the name, the opener does. Span refers to the text it was found in.
    public static func detect(body: String, history: [String], senderKind: SenderKind, contacts: [SavedContact]) -> ContactClaim? {
        for t in [body] + history.reversed() {
            if let c = detect(body: t, senderKind: senderKind, contacts: contacts) { return c }
        }
        return nil
    }

    public static func detect(body: String, senderKind: SenderKind, contacts: [SavedContact]) -> ContactClaim? {
        guard senderKind == .unknown else { return nil }   // a saved contact or a brand ID cannot "claim" to be someone
        let w = words(body)
        guard !w.isEmpty else { return nil }
        let ns = body as NSString
        // 1. a saved contact's name as whole word(s), written with a capital (a name, not "your bill" for a saved "Bill").
        //    Earliest position in the text wins, not contact order.
        var best: ContactClaim?
        for c in contacts {
            for name in c.names {
                let nw = words(name).map(\.0)
                guard !nw.isEmpty, nw.joined().count >= minNameLength, nw.count <= w.count else { continue }
                for i in 0...(w.count - nw.count) where Array(w[i..<i + nw.count].map(\.0)) == nw {
                    guard ns.substring(with: w[i].1).first?.isUppercase == true else { continue }
                    let r = NSUnionRange(w[i].1, w[i + nw.count - 1].1)
                    if let b = best, b.span.location <= r.location { break }
                    let role = nw.count == 1 && roles.contains(nw[0]) ? nw[0] : nil
                    best = ContactClaim(role: role, contactID: c.id, contactName: name, span: Span(location: r.location, length: r.length))
                    break
                }
            }
        }
        if let best { return best }
        // 2. a family / boss role without a matching saved contact (no permission, or no such contact)
        if let (word, r) = w.first(where: { roles.contains($0.0) }) {
            return ContactClaim(role: word, contactID: nil, contactName: nil, span: Span(location: r.location, length: r.length))
        }
        return nil
    }
}
