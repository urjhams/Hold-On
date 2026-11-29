import Foundation
import HoldOnCore

/// HoldOnCore -> DesignKit mapping. Pure functions; the app calls these when it builds the detail screen,
/// the results list and the notification. Contacts (section 6c) arrive as `savedContact`: nil when access is denied,
/// limited without a match, or no claim was found. Nothing here stores or logs contact data.
enum DKMap {
    struct SavedContact { var name: String; var phoneNumber: String }

    static func level(_ l: AlertLevel) -> DKLevel {
        switch l { case .none: .none; case .quiet: .quiet; case .loud: .loud }
    }

    static func app(_ normalisedApp: String) -> DKApp { normalisedApp == "WhatsApp" ? .whatsapp : .messages }

    /// Display sender: nil for a placeholder ("No Name"), so the UI says "Unknown sender".
    static func sender(_ s: String) -> String? { SignalExtractor.isPlaceholder(s) ? nil : Senders.normalised(s) }

    /// `modelTrusted` = ConfidenceGate.Result.trusted.
    static func verdict(label: Label, reason: AlertPolicy.Reason, signals: Signals, sender: String,
                        claimedContact: String?, modelTrusted: Bool = true) -> DKVerdict {
        // Section 6d: a saved contact with an untrusted model only alerts on a deterministic signal. Don't show the guess.
        if !modelTrusted && signals.senderKind == .contact && reason != .normal && reason != .untrustedNoSignal { return .signalOnly }
        switch reason {
        case .groupLinkRule: return .riskyLink(brand: nil)
        case .groupNoModel: return .nothingFound
        // Trusted sender: a scam label is only a quiet note; a hard signal (risky link, code / password request) stays loud.
        case .trustedSender: return .suspicious
        case .trustedHardSignal:
            return signals.hasRiskyLink ? .riskyLink(brand: signals.senderKind == .brand ? Senders.normalised(sender) : nil) : .signalOnly
        case .riskyLinkUnknownSender: return .riskyLink(brand: signals.senderKind == .brand ? Senders.normalised(sender) : nil)
        case .suspiciousStrongSignal, .untrustedStrongSignal:
            return claimedContact != nil ? .impersonation(claimedContact: claimedContact) : .strangerAsksForMoney
        case .untrustedCapped, .suspicious:
            return claimedContact != nil ? .impersonation(claimedContact: claimedContact) : .suspicious
        case .normal, .untrustedNoSignal, .contactNoSignal: return .nothingFound
        case .scamLabel:
            switch label {
            case .impersonation: return .impersonation(claimedContact: claimedContact)
            case .phishing: return .phishing
            case .money_bait: return .moneyBait
            case .suspicious: return .suspicious
            case .normal: return .nothingFound
            }
        }
    }

    /// `skip` = the PreFilter skip reason (nil when checked); `failed` = the model errored (safety rule only).
    static func status(level l: AlertLevel, gate: ConfidenceGate.Result?, isGroup: Bool, skip: String?, failed: Bool) -> DKStatus {
        if skip != nil { return .notChecked(.noText) }
        let lv = level(l)
        if isGroup { return lv == .none ? .notChecked(.groupChat) : .level(lv, rulesOnly: .groupChat) }
        if failed { return lv == .none ? .notChecked(.checkFailed) : .level(lv) }
        if let gate, !gate.trusted {
            let why: DKRulesOnly = gate.reason == "too_short" ? .tooShort : gate.reason == "too_long" ? .tooLong : .languageNotSupported
            if lv == .none { return DKStatus.level(.none, rulesOnly: why).normalised }
            return .level(lv, rulesOnly: why)
        }
        return .level(lv)
    }

    static func facts(_ s: Signals, sender: String, isGroup: Bool, claimedContact: String?) -> [DKFact] {
        var f: [DKFact] = []
        if !isGroup {
            if s.senderKind == .unknown { f.append(.notInContacts) }
            if s.senderKind == .brand { f.append(.brandNameCanBeFaked(Senders.normalised(sender))) }
        }
        if let claimedContact { f.append(.claimsToBe(claimedContact)) }
        if s.newNumber { f.append(.newNumber) }
        if s.money { f.append(.asksForMoney) }
        if s.giftCard { f.append(.giftCards) }
        if s.codeRequest { f.append(.asksForCode) }
        if s.personalData { f.append(.personalData) }
        if s.callback { f.append(.callbackNumber) }
        if s.hasRiskyLink { f.append(.riskyLink) }
        return f
    }

    static func action(_ v: DKVerdict, level: DKLevel, savedContact: SavedContact?) -> DKAction {
        guard level > .none else { return .none }
        if let c = savedContact { return .callSavedContact(name: c.name, phoneNumber: c.phoneNumber) }
        return switch v {
        case .impersonation, .signalOnly: .callNumberYouKnow
        case .phishing: .useOfficialApp(brand: nil)
        case .riskyLink(let brand?): .useOfficialApp(brand: brand)
        case .riskyLink(nil): .dontOpenLink
        case .moneyBait: .neverPayToReceive
        case .strangerAsksForMoney, .suspicious, .nothingFound: .holdOffMoneyAndCodes
        }
    }

    /// Signal spans for one message (money / gift card / code / personal data / new number / callback + risky links).
    static func highlights(_ text: String, sender: String) -> [DKHighlight] {
        let s = SignalExtractor.extract(body: text, sender: sender)
        return (s.spans + s.links.filter(\.risky).map(\.span)).filter { $0.length > 0 }.map { DKHighlight(location: $0.location, length: $0.length) }
    }

    /// Timeline from the sender's history AFTER this check was recorded (oldest first, last = the new message).
    static func messages(_ history: [StoredMessage], sender: String) -> [DKMessage] {
        let turning = history.firstIndex { $0.level > .none }
        return history.enumerated().map { i, m in
            DKMessage(id: "\(m.date.timeIntervalSince1970)-\(i)", text: DKNotificationCopy.displaySafe(m.text), date: m.date, status: .level(level(m.level)),
                      highlights: highlights(m.text, sender: sender), isTurningPoint: i == turning, isNew: i == history.count - 1)
        }
    }
}
