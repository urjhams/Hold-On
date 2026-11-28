import Foundation

/// A .gguf in Documents (Finder file sharing) wins over the bundled stock model (KB§14). Log the chosen file name every run.
enum ModelLocator {
    static let bundledName = "scam-qwen3-0.6b-Q8_0" // trained v1 (distil labs, Qwen3-0.6B, Q8_0)

    static func current() -> URL? {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let override = (try? FileManager.default.contentsOfDirectory(at: docs, includingPropertiesForKeys: nil))?
            .filter { $0.pathExtension == "gguf" }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
            .first
        return override ?? Bundle.main.url(forResource: bundledName, withExtension: "gguf")
    }
}
