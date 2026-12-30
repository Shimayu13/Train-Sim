// Compile together with TrainSimGraphics/RoutePack.swift on macOS.
import Foundation
import Metal

@main enum CheckRoutePack {
    static func main() throws {
        guard let gpu = MTLCreateSystemDefaultDevice(), CommandLine.arguments.count == 3 else {
            fatalError("Pass raw and packaged resource directories on a Metal Mac")
        }
        let root = URL(fileURLWithPath: CommandLine.arguments[1])
        let app = URL(fileURLWithPath: CommandLine.arguments[2])
        for (name, magic) in [("Yokohama","M3A4"),("Kawasaki","KW01"),("YokosukaTokyo","JO01")] {
            try autoreleasepool {
                let url = app.appendingPathComponent(name + ".m3pack")
                let raw = try Data(contentsOf: root.appendingPathComponent(name + ".m3pack"), options: .alwaysMapped)
                let packed = try Data(contentsOf: url, options: .alwaysMapped)
                precondition(packed.starts(with: "M3Z1".utf8))
                let result = try RoutePack(url, gpu: gpu, magic: magic)
                let header = result.metadata.count - (magic == "M3A4" ? 362*4 : 0)
                let end = header + result.mesh.length
                precondition(result.metadata == raw.prefix(header) + raw.suffix(from:end))
                raw.withUnsafeBytes { bytes in
                    precondition(memcmp(bytes.baseAddress! + header, result.mesh.contents(), result.mesh.length) == 0)
                }
                print(name, raw.count, packed.count, "all bytes match")
            }
        }
    }
}
