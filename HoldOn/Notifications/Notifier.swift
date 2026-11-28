import Foundation
import HoldOnCore
import UserNotifications

/// Local notifications posted by the app (KB§15). The delegate is set at launch so a cold-start tap is not lost.
enum Notifier {
    static let delegate = NotificationDelegate()

    static let claimCategory = "contact_claim", callAction = "call_saved"

    static func installDelegate() {
        UNUserNotificationCenter.current().delegate = delegate
        let call = UNNotificationAction(identifier: callAction, title: "Call on the saved number", options: [.foreground])
        UNUserNotificationCenter.current().setNotificationCategories([UNNotificationCategory(identifier: claimCategory, actions: [call], intentIdentifiers: [])])
    }

    static func requestAuthorization() async -> Bool {
        (try? await UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound, .badge])) ?? false
    }

    static func status() async -> String {
        let s = await UNUserNotificationCenter.current().notificationSettings()
        let auth = switch s.authorizationStatus {
        case .authorized: "allowed"
        case .denied: "denied"
        case .notDetermined: "not asked"
        default: "limited"
        }
        let ts = s.timeSensitiveSetting == .enabled ? "on" : "off"
        return "Notifications: \(auth) · Time Sensitive: \(ts)"
    }

    /// Debug switch (app screen): when on, every check also posts a DEBUG notification. Default off.
    static let debugKey = "debugNotifyEveryCheck"
    static var debugEveryCheck: Bool { UserDefaults.standard.bool(forKey: debugKey) }

    /// Real alert (policy B + safety rule): loud = Time Sensitive, quiet = passive (Notification Center only).
    /// Minimal copy for A3 (title = scam type, sender + excerpt + one action); polished in A4.
    static func postAlert(level: AlertLevel, reason: AlertPolicy.Reason, label: Label, sender: String, senderKind: SenderKind,
                          body: String, quote: String?, claim: ContactClaim? = nil) async {
        guard level > .none else { return }
        let c = UNMutableNotificationContent()
        if reason == .riskyLinkUnknownSender {
            // A brand sender ID can be spoofed: don't call "DHL" an unknown sender.
            c.title = senderKind == .brand ? "Risky link in a message claiming to be \(sender)" : "Risky link from an unknown sender"
        } else {
            c.title = title(label)
        }
        var text = NotificationCopy.senderLine(sender: sender, excerpt: excerpt(body))
        if let quote, quote != body { text += "\nEarlier: “\(excerpt(quote, 60))”" }
        text += "\n" + action(label, reason: reason)
        if let claim, let name = claim.contactName, claim.canCall {
            // Section 6c: added on top of the reason's action (never replaces "Don't open the link"). The sender identified
            // as a saved contact: name shown on the user's own screen only, ONE call on the SAVED number.
            text += "\nClaims to be \(name): call \(name) on the number you saved."
            c.categoryIdentifier = claimCategory
            c.userInfo = ["contact_id": claim.contactID ?? ""]
        } else if claim != nil {
            // Self-identified without a saved match, or a family greeting ("Hallo Mama"): generic advice, no button.
            text += "\nCall them on the number you already have."
        }
        c.body = text
        c.interruptionLevel = level == .loud ? .timeSensitive : .passive
        c.threadIdentifier = sender
        if level == .loud { c.sound = .default }
        try? await UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: UUID().uuidString, content: c, trigger: nil))
    }

    static func excerpt(_ s: String, _ n: Int = 90) -> String {
        let t = PromptBuilder.oneLine(s)
        return t.count <= n ? t : String(t.prefix(n - 1)) + "…"
    }

    static func title(_ l: Label) -> String {
        switch l {
        case .impersonation: "Possible impersonation"
        case .phishing: "Possible phishing"
        case .money_bait: "Possible money scam"
        case .suspicious: "Suspicious message"
        case .normal: "Check this message"
        }
    }

    static func action(_ l: Label, reason: AlertPolicy.Reason) -> String {
        if reason == .riskyLinkUnknownSender { return "Don't open the link. Check in the company's official app." }
        return switch l {
        case .impersonation: "Call them on their old number before sending anything."
        case .phishing: "Don't tap links or share codes. Contact the company yourself."
        case .money_bait: "Never pay a fee to receive money."
        default: "Don't send money or codes until you've checked who this is."
        }
    }

    /// DEBUG ONLY (switchable): one notification per check (label + total time). Replaced by alert policy B in A3.
    static func postDebug(label: String, totalMs: Double, sender: String, body: String) async {
        let c = UNMutableNotificationContent()
        c.title = String(format: "DEBUG: %@ · %.2f s", label, totalMs / 1000)
        c.body = "\(sender): \(body.prefix(80))"
        c.interruptionLevel = .timeSensitive
        c.threadIdentifier = "debug"
        c.sound = .default
        let req = UNNotificationRequest(identifier: UUID().uuidString, content: c, trigger: nil)
        try? await UNUserNotificationCenter.current().add(req)
    }
}

final class NotificationDelegate: NSObject, UNUserNotificationCenterDelegate, Sendable {
    func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification)
        async -> UNNotificationPresentationOptions { [.banner, .list, .sound] }

    func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse) async {
        if response.actionIdentifier == Notifier.callAction, let id = response.notification.request.content.userInfo["contact_id"] as? String, !id.isEmpty {
            await ContactsIndex.callSaved(id: id)
            return
        }
        RunLog.write(["event": "tap", "id": response.notification.request.identifier]) // detail screen comes in A4
    }
}
