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
    /// Copy from DesignKit (DKNotificationCopy): title = question, subtitle = scam type, body = sender + excerpt, the ONE
    /// action, then the earlier quote. userInfo: the results entry (detail screen on tap) and, for a saved-contact claim,
    /// the opaque contact identifier for the call button (the SAVED number is resolved at tap time).
    static func postAlert(level: AlertLevel, content: DKNotificationCopy.Content, threadID: String, resultID: String, contactID: String?) async {
        guard level > .none else { return }
        let c = UNMutableNotificationContent()
        c.title = content.title
        c.subtitle = content.subtitle
        c.body = content.body
        c.interruptionLevel = level == .loud ? .timeSensitive : .passive
        c.threadIdentifier = threadID
        if level == .loud { c.sound = .default }
        var info: [String: String] = ["result_id": resultID]
        if let contactID, content.button != nil {
            c.categoryIdentifier = claimCategory
            info["contact_id"] = contactID
        }
        c.userInfo = info
        try? await UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: UUID().uuidString, content: c, trigger: nil))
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
        RunLog.write(["event": "tap"])
        if let id = response.notification.request.content.userInfo["result_id"] as? String {
            await MainActor.run { AppRouter.shared.openResultID = id }
        }
    }
}
