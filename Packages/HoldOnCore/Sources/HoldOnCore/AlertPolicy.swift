import Foundation

public enum Label: String, Codable, CaseIterable, Sendable {
    case impersonation, phishing, money_bait, suspicious, normal
    public var isScam: Bool { self == .impersonation || self == .phishing || self == .money_bait }
}

/// Alert policy B + one safety rule (CLAUDE.md §6, KA§4b). Pure function, unit-tested with fixed labels.
public enum AlertPolicy {
    public enum Reason: String, Codable, Sendable {
        case riskyLinkUnknownSender = "risky_link_unknown_sender"
        case scamLabel = "scam_label"
        case suspiciousStrongSignal = "suspicious_strong_signal"
        case suspicious, normal
        // Confidence gate (section 6d): the model's label is a guess, only deterministic signals may raise an alert.
        case untrustedStrongSignal = "untrusted_strong_signal"
        case untrustedCapped = "untrusted_capped"
        case untrustedNoSignal = "untrusted_no_signal"
        case contactNoSignal = "contact_no_signal"
        // Group chats (CLAUDE.md §3): never sent to the model; only the risky-link rule runs.
        case groupLinkRule = "group_link_rule"
        case groupNoModel = "group_no_model"
        // Trusted sender (user marked it genuine, on this phone only): model-only alerts drop one step; hard signals stay loud.
        case trustedSender = "trusted_sender"
        case trustedHardSignal = "trusted_hard_signal"
    }

    public struct Decision: Equatable, Sendable {
        public var level: AlertLevel
        public var reason: Reason
        public var post: Bool          // only when the sender's level rose
        public var quote: String?      // loud alert: the message that first made the thread risky
    }

    /// `modelTrusted` = false (section 6d): text not German/English or very short, so the label is a guess.
    /// `contactNeedsSignal`: the section 6d candidate rule, SAFE variant: a trusted contact's `suspicious` label needs a
    /// deterministic signal to post its quiet note; scam labels stay loud (cannot lose a loud alert by construction).
    /// Group chat: no model (no group data in training). Same link rule as 1:1: a risky link from an UNKNOWN member (number,
    /// "~Name") is LOUD; from a saved contact only QUIET (friends share shorteners). Nothing else alerts.
    /// `state` is the group's own history key, so the same group does not re-alert at the same level.
    public static func group(signals: Signals, state: SenderState) -> Decision {
        let level: AlertLevel = !signals.hasRiskyLink ? .none : signals.senderIsUnknown ? .loud : .quiet
        return Decision(level: level, reason: level == .none ? .groupNoModel : .groupLinkRule, post: level > state.level, quote: nil)
    }

    /// `trustedSender`: the user marked this exact app + sender key as genuine. Risky link, gift cards or a request for codes,
    /// passwords or card data -> LOUD, always. Otherwise model-only alerts are capped: scam label -> quiet note, anything else -> no alert.
    public static func level(label: Label, signals: Signals, modelTrusted: Bool = true, contactNeedsSignal: Bool = false,
                             trustedSender: Bool) -> (AlertLevel, Reason) {
        let r = level(label: label, signals: signals, modelTrusted: modelTrusted, contactNeedsSignal: contactNeedsSignal)
        guard trustedSender else { return r }
        // Gift cards too (Aikido): no genuine company or contact asks for gift cards by message.
        if signals.hasRiskyLink || signals.codeRequest || signals.personalData || signals.giftCard { return (.loud, .trustedHardSignal) }
        let cap: AlertLevel = label.isScam ? .quiet : .none
        return r.0 <= cap ? r : (cap, .trustedSender)
    }

    public static func level(label: Label, signals: Signals, modelTrusted: Bool = true, contactNeedsSignal: Bool = false) -> (AlertLevel, Reason) {
        if signals.hasRiskyLink && signals.senderIsUnknown { return (.loud, .riskyLinkUnknownSender) }
        if !modelTrusted && signals.senderIsUnknown {
            // The gate only ever lowers: a guessed scam label is capped to quiet unless money / gift card backs it.
            let b = policyB(label: label, signals: signals)
            // A guessed "normal" never hides a deterministic signal (Aikido): at least a quiet note.
            if b.0 == .none && signals.deterministic { return (.quiet, .untrustedCapped) }
            guard b.0 == .loud, b.1 == .scamLabel else { return b }
            return signals.money || signals.giftCard ? (.loud, .untrustedStrongSignal) : (.quiet, .untrustedCapped)
        }
        if signals.senderKind == .contact && !signals.deterministic {
            if !modelTrusted { return (.none, .untrustedNoSignal) }
            if contactNeedsSignal && label == .suspicious { return (.none, .contactNoSignal) }
        }
        if signals.senderKind == .contact && signals.deterministic && !modelTrusted {
            // A guessed "normal" never hides a deterministic signal (Aikido): at least a quiet note.
            let b = policyB(label: label, signals: signals)
            return b.0 == .none ? (.quiet, .untrustedCapped) : b
        }
        return policyB(label: label, signals: signals)
    }

    static func policyB(label: Label, signals: Signals) -> (AlertLevel, Reason) {
        if label.isScam { return (.loud, .scamLabel) }
        if label == .suspicious {
            // Strong signal = money or gift card + unknown sender. NOT "any link + code request" (genuine Apple/WhatsApp codes).
            if (signals.money || signals.giftCard) && signals.senderIsUnknown { return (.loud, .suspiciousStrongSignal) }
            return (.quiet, .suspicious)
        }
        return (.none, .normal)
    }

    /// Message too long for the model context (Aikido: oversized input failed open to "normal"). Never "normal": handled
    /// like an untrusted gate result with a `suspicious` guess. Unknown sender -> quiet note (loud only by the safety rule or
    /// money / gift card); saved contact -> no alert unless a deterministic signal fires.
    /// Model unavailable or failed (Aikido: a synthetic "normal" must not count as a trusted result): same as too long.
    public static func decideWithoutModel(signals: Signals, body: String, state: SenderState, sharedSender: Bool = false,
                                          contactNeedsSignal: Bool = false, trustedSender: Bool = false) -> Decision {
        decideTooLong(signals: signals, body: body, state: state, sharedSender: sharedSender,
                      contactNeedsSignal: contactNeedsSignal, trustedSender: trustedSender)
    }

    public static func decideTooLong(signals: Signals, body: String, state: SenderState, sharedSender: Bool = false,
                                     contactNeedsSignal: Bool = false, trustedSender: Bool = false) -> Decision {
        decide(label: .suspicious, signals: signals, body: body, state: state, sharedSender: sharedSender,
               modelTrusted: false, contactNeedsSignal: contactNeedsSignal, trustedSender: trustedSender)
    }

    /// `state` = the sender's state BEFORE this message. Never posts "safe"; posts only when the level rises.
    /// Shared placeholder sender ("No Name": every unknown number): a LOUD result always posts, because the thread may
    /// belong to a different stranger; quiet keeps the rise rule.
    public static func decide(label: Label, signals: Signals, body: String, state: SenderState, sharedSender: Bool = false,
                              modelTrusted: Bool = true, contactNeedsSignal: Bool = false, trustedSender: Bool = false) -> Decision {
        let (lvl, reason) = level(label: label, signals: signals, modelTrusted: modelTrusted, contactNeedsSignal: contactNeedsSignal,
                                  trustedSender: trustedSender)
        let post = lvl > state.level || (sharedSender && lvl == .loud)
        var quote: String?
        if lvl == .loud && post { quote = state.firstRisky?.text ?? body }
        return Decision(level: lvl, reason: reason, post: post, quote: quote)
    }
}
