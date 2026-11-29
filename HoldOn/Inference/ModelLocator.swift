import Foundation

/// Release: only the bundled model. Debug builds: a .gguf in Documents (Finder file sharing) wins (KB§14), for model
/// comparisons on the phone. Aikido: a writable override in a release build could swap the detector. Log the file every run.
enum ModelLocator {
    static let bundledName = "scam-qwen3-0.6b-Q8_0" // trained v1 (distil labs, Qwen3-0.6B, Q8_0)

    static func current() -> URL? {
        #if DEBUG
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let override = (try? FileManager.default.contentsOfDirectory(at: docs, includingPropertiesForKeys: nil))?
            .filter { $0.pathExtension == "gguf" }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
            .first
        if let override { return override }
        #endif
        return Bundle.main.url(forResource: bundledName, withExtension: "gguf")
    }
}
