// swift-tools-version: 6.0
import PackageDescription

// Pure logic of Hold On: no llama, no UIKit, no networking. `swift test` runs on the Mac
// (the llama.xcframework has no simulator slice, KB§4).
let package = Package(
    name: "HoldOnCore",
    platforms: [.iOS("27.0"), .macOS("15.0")],
    products: [.library(name: "HoldOnCore", targets: ["HoldOnCore"])],
    targets: [
        .target(name: "HoldOnCore", resources: [.copy("Resources/risky_link_rules.json")]),
        .testTarget(name: "HoldOnCoreTests", dependencies: ["HoldOnCore"]),
    ]
)
