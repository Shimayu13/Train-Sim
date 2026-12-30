// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "TrainSimKit",
    platforms: [.macOS(.v15), .iOS(.v18)],
    products: [
        .library(name: "TrainSimCore", targets: ["TrainSimCore"]),
        .library(name: "TrainSimDrive", targets: ["TrainSimDrive"]),
        .library(name: "TrainSimLink", targets: ["TrainSimLink"]),
        .library(name: "TrainSimScenery", targets: ["TrainSimScenery"]),
        .library(name: "TrainSimViewModel3D", targets: ["TrainSimViewModel3D"]),
        .library(name: "TrainSimGraphics", targets: ["TrainSimGraphics"]),
        .library(name: "TrainSimSound", targets: ["TrainSimSound"]),
    ],
    targets: [
        .target(name: "TrainSimCore", dependencies: []),
        .target(name: "TrainSimDrive", dependencies: ["TrainSimCore"]),
        .target(name: "TrainSimLink", dependencies: ["TrainSimCore"]),
        .target(name: "TrainSimScenery", dependencies: ["TrainSimCore"]),
        .target(name: "TrainSimViewModel3D", dependencies: ["TrainSimCore"]),
        .target(name: "TrainSimGraphics", dependencies: ["TrainSimCore", "TrainSimScenery", "TrainSimViewModel3D"],
                exclude: ["Resources/Ofuna.m3pack"], resources: [.process("Resources")]),
        .target(name: "TrainSimSound", dependencies: ["TrainSimCore"]),
        .testTarget(name: "TrainSimCoreTests", dependencies: ["TrainSimCore", "TrainSimDrive", "TrainSimLink", "TrainSimViewModel3D", "TrainSimSound"]),
    ]
)
