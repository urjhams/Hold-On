import Foundation

/// Section 6c, deterministic layer only: an UNKNOWN sender whose message names a saved contact or a family / boss role.
/// Contact names stay on the user's own screen: never in the model prompt, logs, history files (hard rule 8).
/// The claim does not change the alert level (scenario 1: the "neue Nummer" opener stays quiet); it only changes wording
/// and, when a saved contact matches, gives ONE action: call that contact on the SAVED number.
/// Only SELF-IDENTIFICATION counts ("ich bin's, Lena", "hier ist Papa", "it's your son", "Michael Brandt here").
/// A greeting ("Hallo Mama", "Hi Lena") names the RECIPIENT and never matches a contact.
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

    static let word = #"[\p{L}][\p{L}'’-]*"#
    /// "ich bin's, X" / "ich bin X" / "hier ist X" / "it's X" / "this is X" (+ optional "dein / your / my"), then 1-2 words.
    static let lead = #"(?i:\b(?:ich bin['’]?s|ich bins|ich bin|hier ist|hier spricht|it['’]?s|it is|this is))[\s,:–-]+(?i:(?:dein|deine|your|my|mein|meine)\s+)?("# + word + #")(?:\s+("# + word + #"))?"#
    /// "X here" / "X hier" (names written with a capital).
    static let trail = #"\b(\p{Lu}[\p{L}'’-]*)(?:\s+(\p{Lu}[\p{L}'’-]*))?\s+(?:here|hier)\b"#
    /// A greeting naming the recipient by a family / boss role ("Hallo Mama", "Hi Dad"): generic advice only.
    static let greetingRole = #"(?i)\b(?:hallo|hi|hey|hej|moin|servus|liebe|lieber|dear)\s+("# + word + #")"#

    /// Names (or roles) a message uses to identify its sender: "ich bin's, Lena" -> ["Lena"], "it's Michael Brandt" ->
    /// ["Michael Brandt"]. Text only, no contacts.
    public static func selfIdentifiedNames(in text: String) -> [String] {
        let ns = text as NSString
        var out: [String] = []
        for pattern in [lead, trail] {
            guard let re = try? NSRegularExpression(pattern: pattern) else { continue }
            for m in re.matches(in: text, range: NSRange(location: 0, length: ns.length)) {
                let g = (1...2).compactMap { m.range(at: $0).location == NSNotFound ? nil : ns.substring(with: m.range(at: $0)) }
                guard let first = g.first, roles.contains(first.lowercased()) || first.first?.isUppercase == true else { continue }
                let capitalised = g.prefix { roles.contains($0.lowercased()) || $0.first?.isUppercase == true }
                out.append(capitalised.joined(separator: " "))
            }
        }
        return out
    }

    /// Cheap pre-check: is there any self-identification phrase? Only then are contacts read at all.
    public static func selfIdentifies(in texts: [String]) -> Bool {
        let res = [lead, trail].compactMap { try? NSRegularExpression(pattern: $0) }
        return texts.contains { t in res.contains { $0.firstMatch(in: t, range: NSRange(location: 0, length: (t as NSString).length)) != nil } }
    }

    static func words(_ s: String) -> [String] {
        guard let re = try? NSRegularExpression(pattern: #"[\p{L}\p{N}'’]+"#) else { return [] }
        let ns = s as NSString
        return re.matches(in: s, range: NSRange(location: 0, length: ns.length)).map { ns.substring(with: $0.range).lowercased() }
    }

    /// The new message first, then the earlier messages of the thread (newest first): the loud money request of scenario 1
    /// usually doesn't repeat the name, the opener does. Span refers to the text it was found in.
    public static func detect(body: String, history: [String], senderKind: SenderKind, contacts: [SavedContact]) -> ContactClaim? {
        var fallback: ContactClaim?
        for t in [body] + history.reversed() {
            guard let c = detect(body: t, senderKind: senderKind, contacts: contacts) else { continue }
            if c.canCall { return c }
            fallback = fallback ?? c
        }
        return fallback
    }

    public static func detect(body: String, senderKind: SenderKind, contacts: [SavedContact]) -> ContactClaim? {
        guard senderKind == .unknown else { return nil }   // a saved contact or a brand ID cannot "claim" to be someone
        let ns = body as NSString
        var generic: ContactClaim?
        for pattern in [lead, trail] {
            guard let re = try? NSRegularExpression(pattern: pattern) else { continue }
            for m in re.matches(in: body, range: NSRange(location: 0, length: ns.length)) {
                let g = (1...2).compactMap { m.range(at: $0).location == NSNotFound ? nil : (ns.substring(with: m.range(at: $0)), m.range(at: $0)) }
                guard let first = g.first else { continue }
                let isRole = roles.contains(first.0.lowercased())
                // A self-identified NAME is written with a capital ("ich bin müde" is not a name); a role may be lower case.
                guard isRole || first.0.first?.isUppercase == true else { continue }
                let cand = g.map { $0.0.lowercased() }
                // Full name first ("Michael Brandt"), then the first word ("Lena", "Papa").
                for n in [cand, [cand[0]]] where n.joined().count >= minNameLength {
                    if let c = contacts.first(where: { $0.names.contains { words($0) == n } }) {
                        let r = n.count == 2 ? NSUnionRange(g[0].1, g[1].1) : g[0].1
                        let name = c.names.first { words($0) == n } ?? ns.substring(with: r)
                        return ContactClaim(role: isRole ? cand[0] : nil, contactID: c.id, contactName: name, span: Span(location: r.location, length: r.length))
                    }
                }
                generic = generic ?? ContactClaim(role: isRole ? cand[0] : nil, contactID: nil, contactName: nil,
                                                  span: Span(location: g[0].1.location, length: g[0].1.length))
            }
        }
        if let generic { return generic }
        // A greeting with a family / boss role: someone poses as the recipient's relative. Generic advice, never a contact.
        if let re = try? NSRegularExpression(pattern: greetingRole),
           let m = re.firstMatch(in: body, range: NSRange(location: 0, length: ns.length)),
           roles.contains(ns.substring(with: m.range(at: 1)).lowercased()) {
            let r = m.range(at: 1)
            return ContactClaim(role: ns.substring(with: r).lowercased(), contactID: nil, contactName: nil, span: Span(location: r.location, length: r.length))
        }
        return nil
    }
}
