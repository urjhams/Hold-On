import Contacts
import Foundation

/// Section 6c probe ONLY: can the intent read contacts while the phone is locked? Logs success or the exact error.
/// Never logs contact data (no names, numbers, counts beyond "read 1").
enum ContactsProbe {
    static func requestAccess() async -> String {
        do { return try await CNContactStore().requestAccess(for: .contacts) ? "granted (\(status()))" : "denied" }
        catch { return "error: \(error)" }
    }

    static func status() -> String {
        switch CNContactStore.authorizationStatus(for: .contacts) {
        case .authorized: "full"
        case .limited: "limited"
        case .denied: "denied"
        case .restricted: "restricted"
        case .notDetermined: "not_asked"
        @unknown default: "unknown"
        }
    }

    /// Reads ONE contact (given name key only) and returns log fields.
    static func probe() -> [String: String] {
        var f = ["event": "contacts_probe", "auth": status(), "protected_data": "\(ProtectedData.available)"]
        guard f["auth"] == "full" || f["auth"] == "limited" else { f["result"] = "skipped_no_permission"; return f }
        let req = CNContactFetchRequest(keysToFetch: [CNContactGivenNameKey as CNKeyDescriptor])
        var n = 0
        do {
            try CNContactStore().enumerateContacts(with: req) { _, stop in n += 1; stop.pointee = true }
            f["result"] = n > 0 ? "read_ok" : "read_ok_empty"
        } catch let e as NSError {
            f["result"] = "error"; f["error_domain"] = e.domain; f["error_code"] = "\(e.code)"; f["error"] = e.localizedDescription
        }
        return f
    }
}

/// Locked or not, without the main actor: a file with complete protection is unreadable while the phone is locked.
enum ProtectedData {
    static var available: Bool {
        let url = FileProtection.appSupport.appendingPathComponent("lockprobe")
        if !FileManager.default.fileExists(atPath: url.path) {
            try? Data("x".utf8).write(to: url, options: [.atomic, .completeFileProtection])
        }
        return (try? Data(contentsOf: url)) != nil
    }
}
