#if DEBUG
import Foundation

/// Runnable copy checks (no test target needed): call `DKCopyChecks.run()` from a unit test or a debug button.
/// Fails loudly if any copy says "safe", duplicates a sender prefix, or pushes the action out of a collapsed banner.
enum DKCopyChecks {
    static func run() {
        for lang in DKLanguage.allCases {
            let c = DKCopy(lang)
            let verdicts: [DKVerdict] = [.impersonation(claimedContact: "Lena"), .impersonation(claimedContact: nil), .phishing, .moneyBait,
                                         .strangerAsksForMoney, .riskyLink(brand: "DHL"), .riskyLink(brand: nil), .signalOnly, .suspicious, .nothingFound]
            let statuses: [DKStatus] = [.level(.loud), .level(.quiet), .level(.none), .level(.loud, rulesOnly: .groupChat),
                                        .level(.none, rulesOnly: .languageNotSupported), .notChecked(.groupChat), .notChecked(.noText),
                                        .notChecked(.checkFailed), .notJudged(.languageNotSupported), .notJudged(.tooShort), .notJudged(.tooLong),
                                        .level(.quiet, rulesOnly: .tooLong)]
            for v in verdicts {
                for s in statuses {
                    for text in [c.headline(s, v), c.explanation(s, v), c.statusLine(s, v)] {
                        let l = text.lowercased()
                        precondition(!l.contains("safe") && !l.contains(" sicher") && !l.contains("verified"), "says safe/verified: \(text)")
                    }
                }
            }
            // A .level(.none, rulesOnly:) state must read as not judged, never as "nothing found".
            precondition(c.statusLine(.level(.none, rulesOnly: .languageNotSupported), .nothingFound) == c.statusLine(.notJudged(.languageNotSupported), .nothingFound))

            // No "DHL: DHL:"; the action is the 2nd body line.
            let n = DKNotificationCopy.make(verdict: .riskyLink(brand: "DHL"), status: .level(.loud), sender: "DHL",
                                            body: "DHL: Ihr Paket wartet: dhl-paket-hilfe.top", earlier: nil, action: .useOfficialApp(brand: "DHL"), lang: lang)!
            precondition(!n.body.hasPrefix("DHL: DHL"), "duplicated prefix: \(n.body)")
            let m = DKNotificationCopy.make(verdict: .impersonation(claimedContact: "Lena"), status: .level(.loud), sender: nil,
                                            body: String(repeating: "Bitte überweise mir schnell Geld ", count: 6), earlier: "Hallo Mama, neue Nummer",
                                            action: .callSavedContact(name: "Lena", phoneNumber: "+44 7700 900456"), lang: lang)!
            let lines = m.body.components(separatedBy: "\n")
            precondition(lines.count == 3 && lines[1] == c.notificationAction(.callSavedContact(name: "Lena", phoneNumber: "")), "action not 2nd: \(m.body)")
            precondition(lines[0].count <= 80 && lines.allSatisfy { $0.count <= 80 }, "banner line too long: \(m.body)")
            precondition(DKNotificationCopy.make(verdict: .nothingFound, status: .level(.none), sender: "Jonas", body: "Hi", earlier: nil,
                                                 action: .none, lang: lang) == nil, "a 'nothing found' check must never notify")
        }
    }
}
#endif
