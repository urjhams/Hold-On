import Foundation

/// Files must stay readable while the phone is locked (KB§13): never .complete.
enum FileProtection {
    static var attr: [FileAttributeKey: Any] { [.protectionKey: FileProtectionType.completeUntilFirstUserAuthentication] }

    static func applyAtLaunch() {
        let fm = FileManager.default
        for dir in [fm.urls(for: .documentDirectory, in: .userDomainMask)[0], appSupport] {
            try? fm.createDirectory(at: dir, withIntermediateDirectories: true, attributes: attr)
            try? fm.setAttributes(attr, ofItemAtPath: dir.path)
            for f in (try? fm.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil)) ?? [] {
                try? fm.setAttributes(attr, ofItemAtPath: f.path) // Finder-copied files arrive with default protection
            }
        }
    }

    static var appSupport: URL { FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0] }
}
