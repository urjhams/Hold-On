import SwiftUI
import llama

@main
struct HoldOnApp: App {
    var body: some Scene {
        WindowGroup { ContentView() }
    }
}

struct ContentView: View {
    // ponytail: S0b smoke check only; proves llama.xcframework links and loads at launch.
    private let systemInfo = String(cString: llama_print_system_info())

    var body: some View {
        VStack(spacing: 16) {
            Text("Hold On").font(.largeTitle.bold())
            Text("Is that really Mom?").foregroundStyle(.secondary)
            Text(systemInfo).font(.caption2.monospaced()).foregroundStyle(.tertiary).padding()
        }
        .padding()
    }
}
