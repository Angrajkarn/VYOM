// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "VYOM",
    platforms: [.macOS(.v14)],
    targets: [
        .target(name: "VyomCore"),
        .executableTarget(name: "VYOM", dependencies: ["VyomCore"]),
        .executableTarget(name: "Measure", dependencies: ["VyomCore"]),
        .testTarget(name: "VyomCoreTests", dependencies: ["VyomCore"])
    ]
)
