import Contacts
import Foundation
import HoldOnCore
import UIKit

/// Section 6c: saved contacts, read-only, in memory for one check. Never logged, stored or put in the prompt (hard rule 8).
/// No permission (denied / not asked) -> empty list: the app works exactly as without contacts.
enum ContactsIndex {
    static func load() -> [SavedContact] {
        let st = CNContactStore.authorizationStatus(for: .contacts)
        guard st == .authorized || st == .limited else { return [] }
        let keys = [CNContactGivenNameKey, CNContactFamilyNameKey, CNContactNicknameKey] as [CNKeyDescriptor]
        var out: [SavedContact] = []
        try? CNContactStore().enumerateContacts(with: CNContactFetchRequest(keysToFetch: keys)) { c, _ in
            var names = [c.givenName, c.nickname].filter { !$0.isEmpty }
            if !c.givenName.isEmpty && !c.familyName.isEmpty { names.append(c.givenName + " " + c.familyName) }
            if c.givenName.isEmpty && !c.familyName.isEmpty { names.append(c.familyName) }   // "Mama" saved as a family name
            if !names.isEmpty { out.append(SavedContact(id: c.identifier, names: names)) }
        }
        return out
    }

    /// Name + SAVED number for the detail screen (opened by the user; never stored).
    static func nameAndNumber(id: String) -> (String?, String?) {
        let keys = [CNContactGivenNameKey, CNContactFamilyNameKey, CNContactPhoneNumbersKey] as [CNKeyDescriptor]
        guard let c = try? CNContactStore().unifiedContact(withIdentifier: id, keysToFetch: keys) else { return (nil, nil) }
        let name = [c.givenName, c.familyName].filter { !$0.isEmpty }.joined(separator: " ")
        return (name.isEmpty ? nil : name, savedNumber(id: id))
    }

    /// The SAVED number of a contact (never the sender's), for the one-tap call.
    static func savedNumber(id: String) -> String? {
        let c = try? CNContactStore().unifiedContact(withIdentifier: id, keysToFetch: [CNContactPhoneNumbersKey as CNKeyDescriptor])
        let phones = c?.phoneNumbers ?? []
        let mobile = phones.first { $0.label == CNLabelPhoneNumberMobile || $0.label == CNLabelPhoneNumberiPhone } ?? phones.first
        return mobile?.value.stringValue
    }

    @MainActor static func callSaved(id: String) async {
        guard let n = savedNumber(id: id) else { RunLog.write(["event": "call_saved", "result": "no_number"]); return }
        // Cut extensions / pauses ("ext. 89", ",89"), keep ASCII digits and "+".
        let main = n.lowercased().split(whereSeparator: { ",;x".contains($0) }).first.map(String.init) ?? n
        let digits = main.components(separatedBy: "ext").first!.filter { ($0.isASCII && $0.isNumber) || $0 == "+" }
        guard let url = URL(string: "tel:" + digits) else { return }
        let ok = await UIApplication.shared.open(url)
        RunLog.write(["event": "call_saved", "result": ok ? "opened" : "failed"])   // no number, no name
    }
}
