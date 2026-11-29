import Foundation

/// All DesignKit copy, English and German (German uses "Sie", like German consumer-protection advice).
/// Never says "safe": no alert means "nothing alarming found", not "verified" (CLAUDE.md section 6b).
struct DKCopy: Sendable {
    var lang: DKLanguage
    init(_ lang: DKLanguage = .current) { self.lang = lang }
    private func t(_ en: String, _ de: String) -> String { lang == .de ? de : en }

    // MARK: Level words (always shown next to colour and icon, never colour alone)

    func levelWord(_ status: DKStatus) -> String {
        switch status.normalised {
        case .level(.loud, _): t("Warning", "Warnung")
        case .level(.quiet, _): t("Note", "Hinweis")
        case .level(.none, _): t("Nothing alarming", "Nichts Auffälliges")
        case .notChecked: t("Not checked", "Nicht geprüft")
        case .notJudged: t("Not judged", "Nicht bewertet")
        }
    }

    /// One line for lists: "Warning · Possible phishing", "Not checked: group chat", "Not judged: language not supported".
    func statusLine(_ status: DKStatus, _ v: DKVerdict) -> String {
        let s = status.normalised
        switch s {
        case .level(.none, _): return t("Nothing alarming found", "Nichts Auffälliges gefunden")
        case .level(_, let rulesOnly):
            let base = "\(levelWord(s)) · \(kindName(v))"
            guard let rulesOnly else { return base }
            return base + " " + rulesOnlySuffix(rulesOnly)
        case .notChecked(let r): return "\(levelWord(s)): \(notCheckedReason(r))"
        case .notJudged(let r): return "\(levelWord(s)): \(notJudgedReason(r))"
        }
    }

    func notCheckedReason(_ r: DKNotChecked) -> String {
        switch r {
        case .groupChat: t("group chat", "Gruppenchat")
        case .noText: t("no text (photo, emoji or reaction)", "kein Text (Foto, Emoji oder Reaktion)")
        case .checkFailed: t("technical error", "technischer Fehler")
        }
    }

    func notJudgedReason(_ r: DKNotJudged) -> String {
        switch r {
        case .languageNotSupported: t("language not supported", "Sprache nicht unterstützt")
        case .tooShort: t("too short", "zu kurz")
        case .tooLong: t("too long to check", "zu lang zum Prüfen")
        }
    }

    func rulesOnlySuffix(_ r: DKRulesOnly) -> String {
        switch r {
        case .groupChat: t("(group chat: link check only)", "(Gruppenchat: nur Linkprüfung)")
        case .languageNotSupported, .tooShort, .tooLong: t("(basic check only)", "(nur Basisprüfung)")
        }
    }

    /// Short scam type for lists and the notification subtitle ("Possible phishing").
    func kindName(_ v: DKVerdict) -> String {
        switch v {
        case .impersonation: t("Possible impersonation", "Möglicherweise falsche Identität")
        case .phishing: t("Possible phishing", "Mögliches Phishing")
        case .moneyBait: t("Possible money scam", "Möglicher Geldbetrug")
        case .strangerAsksForMoney: t("Stranger asks for money", "Fremde Person will Geld")
        case .riskyLink: t("Risky link", "Riskanter Link")
        case .signalOnly: t("Unusual request", "Ungewöhnliche Bitte")
        case .suspicious: t("Worth a second look", "Lieber zweimal hinschauen")
        case .nothingFound: t("Nothing alarming found", "Nichts Auffälliges gefunden")
        }
    }

    // MARK: Headline (a question for loud: it makes people pause) and one-sentence explanation

    func headline(_ status: DKStatus, _ v: DKVerdict) -> String {
        switch status.normalised {
        // The level badge above already says "Not checked" / "Not judged": the headline gives the reason.
        case .notChecked(let r): return notCheckedReason(r).dkCapitalisedFirst
        case .notJudged(let r): return notJudgedReason(r).dkCapitalisedFirst
        case .level(_, rulesOnly: .groupChat?):
            if case .riskyLink(nil) = v { return t("A risky link in this group?", "Riskanter Link in dieser Gruppe?") }
        case .level(_, rulesOnly: .tooLong?):
            if case .suspicious = v { return t("Too long to check. Read with care.", "Zu lang zum Prüfen. Bitte aufmerksam lesen.") }
        case .level: break
        }
        return switch v {
        case .impersonation(let name?): t("Is this really \(name)?", "Ist das wirklich \(name)?")
        case .impersonation(nil): t("Who is really writing?", "Wer schreibt hier wirklich?")
        case .phishing: t("A trick to get your data?", "Ein Trick, um an Ihre Daten zu kommen?")
        case .moneyBait: t("Too good to be true?", "Zu schön, um wahr zu sein?")
        case .strangerAsksForMoney: t("A stranger asking for money?", "Fremde Person bittet um Geld?")
        case .riskyLink(let brand?): t("Is this really \(brand)?", "Ist das wirklich \(brand)?")
        case .riskyLink(nil): t("A risky link from a stranger?", "Riskanter Link von einer fremden Person?")
        case .signalOnly: t("Is this request genuine?", "Ist diese Bitte echt?")
        case .suspicious: t("Worth a second look", "Lieber zweimal hinschauen")
        case .nothingFound: t("Nothing alarming found", "Nichts Auffälliges gefunden")
        }
    }

    func explanation(_ status: DKStatus, _ v: DKVerdict) -> String {
        switch status.normalised {
        case .notChecked(.groupChat):
            return t("Hold On doesn’t judge group chats. It only checks the links in them.",
                     "Hold On bewertet keine Gruppenchats. Nur die Links darin werden geprüft.")
        case .notChecked(.noText):
            return t("Photos, emoji and reactions have no text to check.", "Fotos, Emojis und Reaktionen haben keinen Text zum Prüfen.")
        case .notChecked(.checkFailed):
            return t("The check didn’t work this time. Be as careful as usual.",
                     "Die Prüfung hat diesmal nicht funktioniert. Seien Sie so vorsichtig wie sonst auch.")
        case .notJudged(.languageNotSupported):
            return t("Hold On only judges German and English messages. Links and requests for money are still checked.",
                     "Hold On bewertet nur deutsche und englische Nachrichten. Links und Bitten um Geld werden trotzdem geprüft.")
        case .notJudged(.tooLong), .level(_, rulesOnly: .tooLong?):
            return t("This message is longer than Hold On can judge on the phone. Links and requests for money are still checked.",
                     "Diese Nachricht ist länger, als Hold On auf dem Telefon bewerten kann. Links und Bitten um Geld werden trotzdem geprüft.")
        case .notJudged(.tooShort):
            return t("Only a few words, so Hold On can’t judge it. Links and requests for money are still checked.",
                     "Nur wenige Wörter, deshalb kann Hold On sie nicht bewerten. Links und Bitten um Geld werden trotzdem geprüft.")
        case .level(_, rulesOnly: .groupChat?):
            if case .riskyLink(nil) = v {
                return t("This link looks like a typical scam link. A group member’s account may have been hacked.",
                         "Der Link sieht aus wie ein typischer Betrugslink. Auch das Konto eines Gruppenmitglieds kann gehackt worden sein.")
            }
        case .level: break
        }
        return switch v {
        case .impersonation:
            t("Scammers pose as a family member or a boss, often on a “new number”, then ask for money.",
              "Betrüger geben sich als Familienmitglied oder Chef aus, oft mit „neuer Nummer“, und bitten dann um Geld.")
        case .phishing:
            t("Real companies never ask for codes, passwords or card details by message.",
              "Echte Firmen fragen nie per Nachricht nach Codes, Passwörtern oder Kartendaten.")
        case .moneyBait:
            t("Prizes, profits or jobs that ask you to pay a fee first are scams.",
              "Gewinne, Renditen oder Jobs, für die Sie vorher eine Gebühr zahlen sollen, sind Betrug.")
        case .strangerAsksForMoney:
            t("Someone who isn’t in your contacts is asking for money or gift cards.",
              "Jemand, der nicht in Ihren Kontakten gespeichert ist, bittet um Geld oder Gutscheinkarten.")
        case .riskyLink(let brand?):
            t("Sender names like “\(brand)” can be faked. This link looks like a typical scam link.",
              "Absendernamen wie „\(brand)“ lassen sich fälschen. Der Link sieht aus wie ein typischer Betrugslink.")
        case .riskyLink(nil):
            t("This link looks like a typical scam link, and the sender isn’t in your contacts.",
              "Der Link sieht aus wie ein typischer Betrugslink, und der Absender ist nicht in Ihren Kontakten gespeichert.")
        case .signalOnly:
            t("It asks for money, a code, personal data or opens a link. Even a saved contact’s account can be hacked.",
              "Es geht um Geld, einen Code, persönliche Daten oder einen Link. Auch das Konto eines gespeicherten Kontakts kann gehackt sein.")
        case .suspicious:
            t("Something here is unusual. Nothing is being asked yet, so be careful if money or data come up.",
              "Hier ist etwas ungewöhnlich. Noch wird nichts verlangt – seien Sie vorsichtig, falls nach Geld oder Daten gefragt wird.")
        case .nothingFound:
            t("No warning signs found. That doesn’t prove the sender is who they say they are.",
              "Keine Warnzeichen gefunden. Das heißt nicht, dass der Absender bestätigt ist.")
        }
    }

    // MARK: Facts (chips)

    func fact(_ f: DKFact) -> String {
        switch f {
        case .notInContacts: t("Not in your contacts", "Nicht in Ihren Kontakten")
        case .brandNameCanBeFaked(let b): t("“\(b)” can be faked", "„\(b)“ ist fälschbar")
        case .claimsToBe(let n): t("Claims to be \(n)", "Gibt sich als \(n) aus")
        case .newNumber: t("New number", "Neue Nummer")
        case .asksForMoney: t("Asks for money", "Will Geld")
        case .giftCards: t("Gift cards", "Gutscheinkarten")
        case .asksForCode: t("Asks for a code", "Will einen Code")
        case .personalData: t("Asks for personal data", "Will persönliche Daten")
        case .callbackNumber: t("Call-back number", "Rückrufnummer")
        case .riskyLink: t("Risky link", "Riskanter Link")
        }
    }

    // MARK: The one action (titles are commands; German uses the infinitive, like a button)

    func actionTitle(_ a: DKAction) -> String? {
        switch a {
        case .callSavedContact(let name, _): t("Call \(name) on the number you saved", "\(name) unter der gespeicherten Nummer anrufen")
        case .callNumberYouKnow: t("Call them on a number you already know", "Die Person unter einer Nummer anrufen, die Sie schon kennen")
        case .useOfficialApp(let b?): t("Check in the official \(b) app", "In der offiziellen \(b)-App nachsehen")
        case .useOfficialApp(nil): t("Check in the company’s official app", "In der offiziellen App der Firma nachsehen")
        case .dontOpenLink: t("Don’t open this link", "Diesen Link nicht öffnen")
        case .neverPayToReceive: t("Never pay a fee to receive money", "Nie eine Gebühr zahlen, um Geld zu bekommen")
        case .holdOffMoneyAndCodes: t("Don’t send money or codes", "Kein Geld und keine Codes senden")
        case .none: nil
        }
    }

    func actionDetail(_ a: DKAction) -> String? {
        switch a {
        case .callSavedContact, .callNumberYouKnow:
            t("Not the number that texted you. Send nothing until you’ve spoken.",
              "Nicht die Nummer aus der Nachricht. Senden Sie nichts, bevor Sie mit der Person gesprochen haben.")
        case .useOfficialApp: t("Don’t share codes or passwords, and don’t open links in the message.",
                                "Geben Sie keine Codes oder Passwörter weiter und öffnen Sie keine Links aus der Nachricht.")
        case .dontOpenLink: t("If you know the sender, ask them by phone whether it’s real.",
                              "Wenn Sie den Absender kennen, fragen Sie telefonisch nach, ob er echt ist.")
        case .neverPayToReceive: t("Don’t reply and don’t pay anything.", "Antworten Sie nicht und zahlen Sie nichts.")
        case .holdOffMoneyAndCodes: t("First find out who this really is.", "Finden Sie erst heraus, wer das wirklich ist.")
        case .none: nil
        }
    }

    func callHint(_ name: String) -> String {
        t("Calls \(name) on the number saved in your Contacts, not on the number the message came from.",
          "Ruft \(name) unter der Nummer aus Ihren Kontakten an, nicht unter der Nummer, von der die Nachricht kam.")
    }

    // MARK: Screen chrome

    var unknownSender: String { t("Unknown sender", "Unbekannter Absender") }
    func appName(_ a: DKApp) -> String { a == .whatsapp ? "WhatsApp" : t("Messages", "Nachrichten") }
    var groupChat: String { t("Group chat", "Gruppenchat") }
    var timelineHeader: String { t("How this conversation went", "So lief das Gespräch") }
    var turningPoint: String { t("It started here", "Hier fing es an") }
    var newTag: String { t("New", "Neu") }
    var highlightedPrefix: String { t("Highlighted", "Markiert") }
    var privacyFooter: String { t("Checked on this iPhone. Nothing left it.", "Auf diesem iPhone geprüft. Nichts hat es verlassen.") }
    var resultsTitle: String { t("Recent checks", "Letzte Prüfungen") }
    var resultsFooter: String {
        t("No warning means nothing alarming was found. It doesn’t prove a message is genuine.",
          "Keine Warnung heißt: Es wurde nichts Auffälliges gefunden. Das heißt nicht, dass die Nachricht nachweislich echt ist.")
    }
    var emptyTitle: String { t("No checks yet", "Noch keine Prüfungen") }
    var emptyBody: String {
        t("When a message arrives, Hold On checks it here on this iPhone.", "Wenn eine Nachricht ankommt, prüft Hold On sie hier auf diesem iPhone.")
    }
    var exampleWarning: String { t("Example warning", "Beispiel-Warnung") }
    var timeSensitive: String { t("Time Sensitive", "Dringlich") }

    // MARK: Notification copy. See DKNotificationCopy.

    var earlier: String { t("Earlier", "Zuvor") }
    func quoted(_ s: String) -> String { lang == .de ? "„\(s)“" : "“\(s)”" }

    /// One short line, so it survives a collapsed lock-screen banner.
    func notificationAction(_ a: DKAction) -> String? {
        switch a {
        // ponytail: the title already asks "Is this really <name>?", so one line here leaves line 4 for the "Earlier:" quote.
        case .callSavedContact(let name, _): t("Call \(name) on the number you saved.", "\(name) unter der gespeicherten Nummer anrufen.")
        case .callNumberYouKnow: t("First call them on a number you know.", "Erst unter einer bekannten Nummer anrufen.")
        case .useOfficialApp: t("Share no codes. Check in the official app.", "Keine Codes weitergeben. In der offiziellen App nachsehen.")
        case .dontOpenLink: t("Don’t open the link.", "Den Link nicht öffnen.")
        case .neverPayToReceive: t("Never pay a fee to receive money.", "Nie eine Gebühr zahlen, um Geld zu bekommen.")
        case .holdOffMoneyAndCodes: t("Send no money or codes for now.", "Vorerst kein Geld und keine Codes senden.")
        case .none: nil
        }
    }

    /// Section 6c: a stranger self-identified as this saved contact. Replaces the generic action line.
    func claimLine(_ name: String) -> String {
        t("Claims to be \(name): call \(name) on the number you saved.", "Gibt sich als \(name) aus: \(name) unter der gespeicherten Nummer anrufen.")
    }

    /// Optional notification button (UNNotificationAction). Only when the saved number was read in the background.
    func notificationButton(_ a: DKAction) -> String? {
        if case .callSavedContact(let name, _) = a { return t("Call \(name)", "\(name) anrufen") }
        return nil
    }
}

/// Notification content per label, EN + DE.
/// title = the question, subtitle = the scam type, body = sender + excerpt, the ONE action, then the earlier quote
/// (last, so a collapsed banner cuts the quote, never the action). No duplicated prefix ("DHL: DHL: ...").
enum DKNotificationCopy {
    struct Content: Hashable, Sendable { var title: String; var subtitle: String; var body: String; var button: String? }

    static func make(verdict: DKVerdict, status: DKStatus, sender: String?, body: String, earlier: String?,
                     action: DKAction, lang: DKLanguage = .current) -> Content? {
        guard status.normalised.level > .none else { return nil }
        let c = DKCopy(lang)
        let who = sender.map(oneLine) ?? c.unknownSender
        let text = oneLine(body)
        var lines = [startsWithSender(text, who) ? excerpt(text, 70) : "\(who): \(excerpt(text, 55))"]
        if let a = c.notificationAction(action) { lines.append(a) }
        if let earlier, oneLine(earlier) != text { lines.append("\(c.earlier): \(c.quoted(excerpt(oneLine(earlier), 30)))") }
        return Content(title: c.headline(status, verdict), subtitle: c.kindName(verdict),
                       body: lines.joined(separator: "\n"), button: c.notificationButton(action))
    }

    static func oneLine(_ s: String) -> String {
        displaySafe(s).split(whereSeparator: \.isWhitespace).joined(separator: " ")
    }

    /// Bidi controls removed from message text before it is shown (Aikido: a sender could reorder the warning text).
    /// Zero-width joiners stay: emoji sequences need them.
    static let bidiControls: Set<UInt32> = Set([0x061C, 0x200E, 0x200F] + Array(0x202A...0x202E) + Array(0x2066...0x2069))
    static func displaySafe(_ s: String) -> String {
        String(String.UnicodeScalarView(s.unicodeScalars.filter { !bidiControls.contains($0.value) }))
    }

    /// Cut at the last space before `n` characters, never mid-word.
    static func excerpt(_ s: String, _ n: Int) -> String {
        guard s.count > n else { return s }
        let head = s.prefix(n - 1)
        let cut = head.lastIndex(of: " ").map { head[..<$0] } ?? head
        return cut.trimmingCharacters(in: .punctuationCharacters.union(.whitespaces)) + "…"
    }

    /// "DHL: Ihr Paket…" from sender "DHL" -> true. Case-insensitive; the next character must end the word.
    static func startsWithSender(_ text: String, _ sender: String) -> Bool {
        let s = sender.trimmingCharacters(in: .whitespaces)
        guard !s.isEmpty, text.count > s.count,
              text.prefix(s.count).compare(s, options: [.caseInsensitive, .diacriticInsensitive]) == .orderedSame else { return false }
        let next = text[text.index(text.startIndex, offsetBy: s.count)]
        return next == ":" || next == " " || next == "-" || next == "–" || next == ","
    }
}

extension String {
    var dkCapitalisedFirst: String { prefix(1).uppercased() + dropFirst() }
}
