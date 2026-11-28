import Foundation
import UserNotifications

/// Local notifications posted by the app (KB§15). The delegate is set at launch so a cold-start tap is not lost.
enum Notifier {
    static let delegate = NotificationDelegate()

    static func installDelegate() { UNUserNotificationCenter.current().delegate = delegate }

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

    /// A2 DEBUG ONLY: one notification per check (label + total time). Replaced by alert policy B in A3.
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
        RunLog.write(["event": "tap", "id": response.notification.request.identifier]) // detail screen comes in A4
    }
}
