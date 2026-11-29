import Foundation

// DesignKit view data. Plain values only: the app maps its HoldOnCore results into these (see HANDOFF.md).
// Every type is prefixed "DK" because the app target compiles this folder next to HoldOnCore (Label, Span, ...).

/// Language of all DesignKit copy. Default follows the phone: German if the first preferred language is German.
enum DKLanguage: String, CaseIterable, Sendable {
    case en, de
    static var current: DKLanguage { Locale.preferredLanguages.first?.hasPrefix("de") == true ? .de : .en }
    var locale: Locale { Locale(identifier: self == .de ? "de_DE" : "en_GB") }
}

enum DKApp: String, Codable, Sendable { case messages, whatsapp }

/// Alert level decided by the policy (mirror of HoldOnCore.AlertLevel).
enum DKLevel: Int, Comparable, Codable, Sendable {
    case none, quiet, loud
    static func < (a: DKLevel, b: DKLevel) -> Bool { a.rawValue < b.rawValue }
}

/// How a message or a check ended. There is deliberately no "safe" case.
enum DKStatus: Hashable, Codable, Sendable {
    /// Judged. `rulesOnly` = the model was skipped or not trusted, so only deterministic rules could raise this level.
    case level(DKLevel, rulesOnly: DKRulesOnly? = nil)
    /// Never judged: no model, no alert (a group without a risky link, media / emoji / reaction, an error).
    case notChecked(DKNotChecked)
    /// Model output ignored (section 6d) and no deterministic signal fired: no alert.
    case notJudged(DKNotJudged)
}

enum DKRulesOnly: Hashable, Codable, Sendable { case groupChat, languageNotSupported, tooShort, tooLong }
enum DKNotChecked: Hashable, Codable, Sendable { case groupChat, noText, checkFailed }
enum DKNotJudged: Hashable, Codable, Sendable { case languageNotSupported, tooShort, tooLong }

/// Why the conversation is at its level, in user terms.
enum DKVerdict: Hashable, Codable, Sendable {
    /// Label impersonation. `claimedContact` = the saved contact the stranger claims to be (section 6c), if matched.
    case impersonation(claimedContact: String?)
    case phishing
    case moneyBait
    /// Label suspicious + money or gift card + unknown sender (policy reason suspicious_strong_signal): loud.
    case strangerAsksForMoney
    /// Safety rule (reason risky_link_unknown_sender). `brand` = the spoofable brand sender ID ("DHL"), else nil.
    case riskyLink(brand: String?)
    /// Label suspicious without a strong signal: quiet.
    case suspicious
    /// Section 6d: a SAVED contact, model not trusted, but a deterministic signal fired (money, code, data, link...).
    /// Makes no claim about who the sender is: a contact's account can be hacked.
    case signalOnly
    case nothingFound
}

/// One plain fact shown as a chip next to the verdict ("Not in your contacts", "Asks for money").
enum DKFact: Hashable, Sendable {
    case notInContacts
    case brandNameCanBeFaked(String)
    case claimsToBe(String)
    case newNumber, asksForMoney, giftCards, asksForCode, personalData, callbackNumber, riskyLink
}

/// A highlighted signal span. UTF-16 offsets, the same as HoldOnCore.Span (NSRange compatible).
struct DKHighlight: Hashable, Sendable {
    var location: Int
    var length: Int
}

struct DKMessage: Identifiable, Hashable, Sendable {
    var id: String
    var text: String
    var date: Date
    var status: DKStatus
    var highlights: [DKHighlight] = []
    /// The message that first made the conversation risky (HoldOnCore SenderState.firstRisky).
    var isTurningPoint = false
    /// The message that triggered this check (the newest one).
    var isNew = false
}

/// The ONE verification action. Only `callSavedContact` is a button; the others are instructions.
enum DKAction: Hashable, Sendable {
    /// Section 6c: a stranger claims to be this saved contact. `phoneNumber` = the number saved in Contacts.
    case callSavedContact(name: String, phoneNumber: String)
    case callNumberYouKnow
    /// Phishing or a risky link that claims a company. Never says a link exists (phishing often has none).
    case useOfficialApp(brand: String?)
    /// A risky link with no company behind it (a stranger, a group).
    case dontOpenLink
    case neverPayToReceive
    case holdOffMoneyAndCodes
    case none
}

struct DKConversationDetail: Hashable, Sendable {
    /// Display name: contact name, number, "~Name", group name, or nil for a placeholder sender ("No Name").
    var sender: String?
    var app: DKApp
    var isGroup = false
    var status: DKStatus
    var verdict: DKVerdict
    var facts: [DKFact] = []
    /// Oldest first; the last one is normally `isNew`.
    var messages: [DKMessage]
    var action: DKAction
}

struct DKResultRow: Identifiable, Hashable, Codable, Sendable {
    var id: String
    var sender: String?
    var app: DKApp
    var isGroup = false
    var date: Date
    var excerpt: String
    var status: DKStatus
    var verdict: DKVerdict
}

enum DKPermission: Hashable, Sendable { case notAsked, allowed, limited, denied }

struct DKOnboardingState: Hashable, Sendable {
    var notifications: DKPermission = .notAsked
    var timeSensitiveOn = false
    var contacts: DKPermission = .notAsked
    var shortcutAdded = false
    /// true once the Check Message intent has run at least once (any ResultsStore entry). The only machine-verified
    /// proof that the automation works; the setup hub says "Checking is on" only when this is true.
    var automationRan = false
}

extension DKOnboardingState {
    /// Needed steps still open: warnings allowed, shortcut added, automation seen running. Home shows
    /// "Setup not finished · N steps left" while this is > 0.
    var neededStepsLeft: Int {
        [notifications == .allowed, shortcutAdded, automationRan].filter { !$0 }.count
    }
    /// true when the shortcut or automation is missing (nothing gets checked); false when only notifications are
    /// missing (messages are checked but Hold On can't warn). Drives the "Setup not finished" copy.
    var cannotCheck: Bool { !shortcutAdded || !automationRan }
}

extension DKStatus {
    /// `.level(.none, rulesOnly: x)` is shown as the honest not-judged / not-checked state, never as "nothing found".
    var normalised: DKStatus {
        guard case .level(.none, let r?) = self else { return self }
        switch r {
        case .groupChat: return .notChecked(.groupChat)
        case .languageNotSupported: return .notJudged(.languageNotSupported)
        case .tooShort: return .notJudged(.tooShort)
        case .tooLong: return .notJudged(.tooLong)
        }
    }

    /// The level this status alerts at (not-checked / not-judged never alert).
    var level: DKLevel {
        if case .level(let l, _) = self { return l }
        return .none
    }
}

/// "Trust this sender" offer on the detail screen. `trusted` = already on the list.
struct DKTrust {
    var trusted: Bool
    var onTrust: () -> Void
}

/// One row of Settings › Trusted senders.
struct DKTrustedRow: Identifiable, Hashable, Sendable {
    var id: String
    var sender: String
    var app: DKApp
}
