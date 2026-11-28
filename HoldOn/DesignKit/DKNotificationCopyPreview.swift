import SwiftUI

/// Review sheet for the notification copy: every label, English and German, as lock-screen banners.
struct DKNotificationCopyPreview: View {
    var lang: DKLanguage

    static func cases(_ lang: DKLanguage) -> [(String, DKNotificationCopy.Content, Bool)] {
        let m = DKMock.self
        let list: [(String, DKVerdict, DKStatus, String?, String, String?, DKAction)] = [
            ("impersonation + saved contact", .impersonation(claimedContact: "Lena"), .level(.loud), "+44 7700 900123", m.mama3, m.mama1,
             .callSavedContact(name: "Lena", phoneNumber: "+44 7700 900456")),
            ("impersonation, no contact", .impersonation(claimedContact: nil), .level(.loud), nil, m.boss2, m.boss1, .callNumberYouKnow),
            ("phishing", .phishing, .level(.loud), "+44 7700 900321", "Ihr Konto wurde gesperrt. Bitte senden Sie uns den TAN-Code aus der SMS.", nil, .useOfficialApp(brand: nil)),
            ("money_bait", .moneyBait, .level(.loud), "+44 7700 900654", "Glückwunsch! Sie haben 5.000 € gewonnen. Bearbeitungsgebühr 19,99 € per Gutschein.", nil, .neverPayToReceive),
            ("suspicious + money (loud)", .strangerAsksForMoney, .level(.loud), nil, "Kannst du mir kurz 200 € leihen?", nil, .holdOffMoneyAndCodes),
            ("risky link, brand ID (no DHL: DHL:)", .riskyLink(brand: "DHL"), .level(.loud), "DHL", m.dhl2, nil, .useOfficialApp(brand: "DHL")),
            ("risky link, stranger", .riskyLink(brand: nil), .level(.loud), "+44 7700 900987", "Your parcel is waiting: bit.ly/3pkg", nil, .dontOpenLink),
            ("risky link in a group (link rule only)", .riskyLink(brand: nil), .level(.loud, rulesOnly: .groupChat), "Familie 🏡", "Gratis 500 € Gutschein für alle! Nur heute: bit.ly/4xGratis", nil, .dontOpenLink),
            ("saved contact, language not supported, money signal", .signalOnly, .level(.loud, rulesOnly: .languageNotSupported), "Minh", "Gửi giúp mẹ 200 € qua PayPal nhé", nil, .callNumberYouKnow),
            ("suspicious (quiet)", .suspicious, .level(.quiet), nil, m.mama1, nil, .holdOffMoneyAndCodes),
        ]
        return list.map { (name, v, l, s, b, e, a) in
            (name, DKNotificationCopy.make(verdict: v, status: l, sender: s, body: b, earlier: e, action: a, lang: lang)!, l.level == .loud)
        }
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                ForEach(Array(Self.cases(lang).enumerated()), id: \.offset) { _, c in
                    Text(c.0).font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                    DKNotificationBanner(content: c.1, loud: c.2)
                }
            }
            .padding()
        }
        .environment(\.dkLanguage, lang)
        .background(LinearGradient(colors: [.indigo.opacity(0.5), .teal.opacity(0.4)], startPoint: .top, endPoint: .bottom))
    }
}

#Preview("Notification copy · EN") { DKNotificationCopyPreview(lang: .en) }
#Preview("Notification copy · DE") { DKNotificationCopyPreview(lang: .de) }
