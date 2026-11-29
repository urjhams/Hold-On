import Foundation

/// Message history, results and trusted senders stay on this iPhone: excluded from iCloud / Finder backups
/// (Aikido: backups contradicted the on-device privacy claim). Called after every write (an atomic write replaces the file).
public enum BackupExclusion {
    public static func apply(_ url: URL) {
        var u = url
        var v = URLResourceValues()
        v.isExcludedFromBackup = true
        try? u.setResourceValues(v)
    }
}
