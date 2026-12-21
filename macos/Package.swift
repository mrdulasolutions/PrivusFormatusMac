// swift-tools-version: 6.0
import PackageDescription

let package = Package(name: "Formatus", platforms: [.macOS("27.0")],
    targets: [.executableTarget(name:"Formatus"), .testTarget(name:"FormatusTests", dependencies:["Formatus"])])
