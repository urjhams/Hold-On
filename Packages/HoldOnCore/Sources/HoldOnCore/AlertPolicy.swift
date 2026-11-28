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
    }

    public struct Decision: Equatable, Sendable {
        public var level: AlertLevel
        public var reason: Reason
        public var post: Bool          // only when the sender's level rose
        public var quote: String?      // loud alert: the message that first made the thread risky
    }

    public static func level(label: Label, signals: Signals) -> (AlertLevel, Reason) {
        if signals.hasRiskyLink && signals.senderIsUnknown { return (.loud, .riskyLinkUnknownSender) }
        if label.isScam { return (.loud, .scamLabel) }
        if label == .suspicious {
            // Strong signal = money or gift card + unknown sender. NOT "any link + code request" (genuine Apple/WhatsApp codes).
            if (signals.money || signals.giftCard) && signals.senderIsUnknown { return (.loud, .suspiciousStrongSignal) }
            return (.quiet, .suspicious)
        }
        return (.none, .normal)
    }

    /// `state` = the sender's state BEFORE this message. Never posts "safe"; posts only when the level rises.
    /// Shared placeholder sender ("No Name": every unknown number): a LOUD result always posts, because the thread may
    /// belong to a different stranger; quiet keeps the rise rule.
    public static func decide(label: Label, signals: Signals, body: String, state: SenderState, sharedSender: Bool = false) -> Decision {
        let (lvl, reason) = level(label: label, signals: signals)
        let post = lvl > state.level || (sharedSender && lvl == .loud)
        var quote: String?
        if lvl == .loud && post { quote = state.firstRisky?.text ?? body }
        return Decision(level: lvl, reason: reason, post: post, quote: quote)
    }
}
