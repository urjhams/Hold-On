import Foundation

/// A UTF-16 span of the message (for highlighting in A4: NSRange-compatible).
public struct Span: Codable, Equatable, Sendable {
    public var location: Int, length: Int
}

public enum SenderKind: String, Codable, Sendable {
    case contact   // a saved-contact style name
    case brand     // a company sender ID ("DHL"): can be spoofed, never a personal contact
    case unknown   // phone number, email (iMessage Apple ID) or "~Name" (WhatsApp)
}

public struct LinkHit: Codable, Equatable, Sendable {
    public var host: String
    public var shapes: [String]          // empty = plain link; any shape = risky
    public var span: Span
    public var risky: Bool { !shapes.isEmpty }
}

public struct Signals: Codable, Equatable, Sendable {
    public var links: [LinkHit] = []
    public var money = false, giftCard = false, codeRequest = false
    /// Section 6d deterministic signals beyond money / gift card / code: personal-data request, callback number, "new number" claim.
    public var personalData = false, callback = false, newNumber = false
    public var senderKind: SenderKind = .contact
    public var spans: [Span] = []        // money / gift card / code phrases
    public var hasRiskyLink: Bool { links.contains(where: \.risky) }
    /// Any deterministic signal (section 6d): only these can raise an alert when the model's label is not trusted.
    public var deterministic: Bool { money || giftCard || codeRequest || personalData || callback || newNumber || hasRiskyLink }
    /// For the safety rule and the strong signal: brand IDs count as unknown (no contacts access, §3; IDs can be spoofed).
    public var senderIsUnknown: Bool { senderKind != .contact }
    public init() {}
}

/// The ONE risky-link rule list (KA§4b), shared with ml/signals.py via Resources/risky_link_rules.json.
public struct LinkRules: Codable, Sendable {
    public var shorteners: [String]
    public var messenger: [String]
    public var free_hosting: [String]
    public var free_hosting_contains: [String]
    public var cheap_tlds: [String]
    public var extra_tlds: [String]
    public var brands: [String]
    public var brands_exact_only: [String]
    public var official_domains: [String]
    public var brand_sender_ids: [String]

    public static let shared: LinkRules = {
        guard let url = Bundle.module.url(forResource: "risky_link_rules", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let rules = try? JSONDecoder().decode(LinkRules.self, from: data) else {
            fatalError("risky_link_rules.json missing or invalid")
        }
        return rules
    }()
}

/// Sender normalisation shared by history keys and sender kind: Unicode format characters (bidi marks) removed, whitespace collapsed.
public enum Senders {
    public static func normalised(_ s: String) -> String {
        PromptBuilder.oneLine(String(String.UnicodeScalarView(s.unicodeScalars.filter { $0.properties.generalCategory != .format })))
    }
}

public enum SignalExtractor {
    /// Zero-width, bidi and other invisible characters removed, then NFKC: "Gi\u{200B}ft card" reads as "Gift card" and
    /// fullwidth or styled letters as plain ones. Used for signals and links only (the model input stays as received).
    static let invisible: Set<UInt32> = Set(Array(0x200B...0x200F) + Array(0x202A...0x202E) + Array(0x2060...0x2064) + [0xFEFF])
    public static func canonical(_ s: String) -> String {
        // Every format character (general category Cf: bidi, zero-width, tags, ...) plus the listed ones (Aikido).
        String(String.UnicodeScalarView(s.unicodeScalars.filter { !invisible.contains($0.value) && $0.properties.generalCategory != .format }))
            .precomposedStringWithCompatibilityMapping
    }

    public static func extract(body raw: String, sender: String, rules: LinkRules = .shared) -> Signals {
        let body = canonical(raw)
        // Spans point into the text as received; if canonicalising changed it, offsets would be wrong, so no highlights.
        let spansValid = body == raw
        var s = Signals()
        s.senderKind = senderKind(sender, rules: rules)
        s.links = links(in: body, rules: rules).map { spansValid ? $0 : LinkHit(host: $0.host, shapes: $0.shapes, span: Span(location: 0, length: 0)) }
        let ns = body as NSString
        func find(_ pattern: String) -> [Span] {
            guard let re = try? NSRegularExpression(pattern: pattern, options: [.caseInsensitive]) else { return [] }
            return re.matches(in: body, range: NSRange(location: 0, length: ns.length))
                .map { Span(location: $0.range.location, length: $0.range.length) }
        }
        let money = find(moneyPattern), gift = find(giftPattern), code = find(codePattern)
        let personal = find(personalDataPattern), newNum = find(newNumberPattern)
        let callWords = find(callbackWordsPattern), phone = find(phoneInBodyPattern)
        s.money = !money.isEmpty; s.giftCard = !gift.isEmpty; s.codeRequest = !code.isEmpty
        s.personalData = !personal.isEmpty; s.newNumber = !newNum.isEmpty
        s.callback = !callWords.isEmpty && !phone.isEmpty   // a number in the body AND call wording ("ruf mich zurück" alone is normal)
        s.spans = spansValid ? money + gift + code + personal + newNum + (s.callback ? phone : []) : []
        return s
    }

    // Amounts with a currency, and transfer verbs (DE + EN).
    static let moneyPattern = #"(?:[€£$]\s?\d[\d.,]*|\b(?:eur|usd|gbp)\s?\d[\d.,]*|\d[\d.,]*\s?(?:€|eur\b|euros?\b|£|gbp\b|usd\b|dollars?\b|pounds?\b)|\b(?:überweis\w*|echtzeitüberweisung|vorstrecken|leihen|geld schicken|geld senden|bank ?transfer|wire (?:me|the|money)|send (?:me )?(?:the )?money|venmo|zelle|cash ?app|paypal freunde|iban)\b)"#
    static let giftPattern = #"\b(?:gift ?cards?|giftcards?|vouchers?|gutscheine?\w*|geschenkkarten?|google[- ]play(?:[- ]karten?| cards?)?|apple[- ](?:gift ?cards?|karten?|geschenkkarten?)|itunes|steam[- ]?(?:cards?|karten?)|paysafe ?card|amazon[- ](?:gutschein\w*|gift ?cards?|vouchers?))\b"#
    // Code requests: logged and highlighted only, never a strong signal (§6).
    static let codePattern = #"\b(?:send|forward|share|screenshot|schick\w*|sende\w*|weiterleit\w*|leite)\b[^.!?\n]{0,40}\b(?:code|tan|pin|bestätigungscode|verification code)\b|\b(?:code|tan|pin|bestätigungscode)\b[^.!?\n]{0,30}\b(?:weiterleit\w*|schick\w*|send\w*|senden|geben)\b"#

    // Section 6d (shared with ml/signals.py): personal-data requests, a "new number" claim, a callback number.
    static let personalDataPattern = #"\b(?:passw(?:or)?[dt]\w*|kennwort\w*|zugangsdaten|login-?daten|geburtsdatum|date of birth|personalausweis\w*|ausweis(?:nummer|daten|foto|kopie)\w*|reisepass\w*|passport|steuer-?id|sozialversicherungsnummer|national insurance|kreditkart\w*|credit card|card (?:number|details)|kartennummer|cvv|cvc|bankdaten|kontodaten|bank details|account details|online-?banking-?daten)\b"#
    static let newNumberPattern = #"\b(?:(?:meine |my )?neue(?:n|r)? (?:handy|telefon)?nummer|(?:my )?new (?:phone |mobile )?number|nummer (?:hat sich )?geändert|changed my number|handy (?:ist )?(?:kaputt|verloren|ins wasser gefallen)|(?:lost|broke) my phone|phone (?:is )?(?:broken|lost))\b"#
    static let callbackWordsPattern = #"\b(?:ruf\w*|anruf\w*|rückruf\w*|call\w*|melde dich|contact us|kontaktier\w*|hotline)\b"#
    // ponytail: 7+ digits with light separators; a date like 28/11/2026 also matches (callback still needs call wording).
    static let phoneInBodyPattern = #"(?<![\p{L}\p{N}])\+?(?:\d[ ()/-]{0,2}){6,}\d(?![\p{L}\p{N}])"#

    /// Sender strings that mean "not a saved contact" (verified: the trigger passes "No Name" for an unknown number).
    public static let placeholders: Set<String> = [
        "no name", "kein name", "unknown", "unbekannt", "unknown sender", "unbekannter absender",
        "no caller id", "keine anrufer-id", "anonymous", "anonym",
    ]

    public static func isPlaceholder(_ sender: String) -> Bool {
        let t = Senders.normalised(sender)
        return t.isEmpty || placeholders.contains(t.lowercased())
    }

    public static func senderKind(_ sender: String, rules: LinkRules = .shared) -> SenderKind {
        let t = Senders.normalised(sender)
        // Empty, a trigger/intent placeholder ("No Name": the iOS 27 notification trigger's Sender for non-contacts),
        // "~Name", email, or anything without letters (a number in any format) = unknown.
        if t.isEmpty || placeholders.contains(t.lowercased()) { return .unknown }
        if SiriSuggestion.hint(t) != nil { return .unknown }   // "Maybe: Lena": an iOS guess, never a saved contact
        if t.hasPrefix("~") || t.contains("@") { return .unknown }
        if !t.unicodeScalars.contains(where: { CharacterSet.letters.contains($0) }) { return .unknown }
        if let f = t.unicodeScalars.first, f == "+" || CharacterSet.decimalDigits.contains(f) { return .unknown }
        if rules.brand_sender_ids.contains(where: { $0.caseInsensitiveCompare(t) == .orderedSame }) { return .brand }
        return .contact
    }

    // host.tld[/path], optional scheme and userinfo ("www.fedex.com@servicece.co" -> real host after "@"), or a bare IP.
    // Lookbehind uses an explicit class (letters, digits, _) so ICU and Python agree (ICU's \w also covers marks like U+FE0F).
    // Host labels allow Unicode letters (IDN look-alikes). With a scheme, any userinfo counts; without one, emails are filtered below.
    static let linkPattern = #"(?<![\p{L}\p{N}_@.-])(?:(https?)://)?(?:([^\s/@]+)@)?((?:[\p{L}\p{N}](?:[\p{L}\p{N}-]{0,61}[\p{L}\p{N}])?\.)+[a-z]{2,24}|\d{1,3}(?:\.\d{1,3}){3}|\[[0-9a-f:.]{2,45}\])(?::\d{2,5})?(/[^\s]*)?"#

    public static func links(in body: String, rules: LinkRules = .shared) -> [LinkHit] {
        guard let re = try? NSRegularExpression(pattern: linkPattern, options: [.caseInsensitive]) else { return [] }
        let ns = body as NSString
        var out: [LinkHit] = []
        for m in re.matches(in: body, range: NSRange(location: 0, length: ns.length)) {
            func g(_ i: Int) -> String? { m.range(at: i).location == NSNotFound ? nil : ns.substring(with: m.range(at: i)) }
            let scheme = g(1), userinfo = g(2), path = g(4)
            // "name@domain" without a scheme is an email unless the part before "@" looks like a domain (www.brand.com@...).
            if let u = userinfo, scheme == nil, !u.lowercased().hasPrefix("www."),
               !rules.extra_tlds.contains(String(u.lowercased().split(separator: ".").last ?? "")) { continue }
            let rawHost = (g(3) ?? "").lowercased().trimmingCharacters(in: CharacterSet(charactersIn: "."))
            let isV6 = rawHost.hasPrefix("[") && rawHost.contains(":")   // bracketed IPv6 literal (Aikido)
            let host = isV6 ? String(rawHost.dropFirst().dropLast()) : rawHost
            let isIP = isV6 || host.range(of: #"^\d{1,3}(\.\d{1,3}){3}$"#, options: .regularExpression) != nil
            let tld = host.split(separator: ".").last.map(String.init) ?? ""
            let bare = scheme == nil && userinfo == nil && path == nil && !host.hasPrefix("www.")
            // "Bin gleich da.Top!": a sentence start glued to a word is not a link.
            if bare, !isIP, let raw = g(3)?.split(separator: ".").last, raw.count >= 2,
               raw.first!.isUppercase, raw.dropFirst().first!.isLowercase { continue }
            if bare, isIP { continue } // a bare dotted quad is a version/reference number unless it has a scheme or path
            // A bare "word.word" is a link only with a scheme, www., a path, userinfo, or a real-looking TLD.
            let looksLikeLink = scheme != nil || userinfo != nil || path != nil || isIP || host.hasPrefix("www.")
                || tld.count == 2 || rules.cheap_tlds.contains(tld) || rules.extra_tlds.contains(tld)
            guard looksLikeLink, !host.isEmpty else { continue }
            var shapes = classify(host: host, isIP: isIP, rules: rules)
            if userinfo != nil { shapes.insert("userinfo_trick", at: 0) }
            out.append(LinkHit(host: host, shapes: shapes, span: Span(location: m.range.location, length: m.range.length)))
        }
        return out
    }

    public static func classify(host: String, isIP: Bool = false, rules: LinkRules = .shared) -> [String] {
        if isIP { return ["ip_address"] }
        let h = host.hasPrefix("www.") ? String(host.dropFirst(4)) : host
        func isOrUnder(_ d: String) -> Bool { h == d || h.hasSuffix("." + d) }
        if rules.official_domains.contains(where: isOrUnder) { return [] }
        var shapes: [String] = []
        if rules.shorteners.contains(where: isOrUnder) { shapes.append("shortener") }
        if rules.messenger.contains(where: isOrUnder) { shapes.append("messenger_handoff") }
        if rules.free_hosting.contains(where: isOrUnder) || rules.free_hosting_contains.contains(where: { h.contains($0) }) {
            shapes.append("free_hosting")
        }
        let tokens = h.split(whereSeparator: { $0 == "." || $0 == "-" }).map(String.init)
        let brandHit = rules.brands.contains { b in
            tokens.contains { t in t == b || (!rules.brands_exact_only.contains(b) && t.hasPrefix(b) && t.count > b.count) }
        }
        if brandHit { shapes.append("brand_lookalike") }
        if let tld = h.split(separator: ".").last, rules.cheap_tlds.contains(String(tld)) { shapes.append("cheap_tld") }
        return shapes
    }
}
