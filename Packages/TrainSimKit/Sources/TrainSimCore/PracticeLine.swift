import Foundation

public enum PracticeLine: Sendable, CaseIterable, Hashable {
    case tokaido, yokosuka
    // Practice goals only, not operational timetables or infrastructure limits.
    public var goalSeconds: Int { self == .tokaido ? 270 : 300 }
    public var practiceLimitKPH: Int { self == .tokaido ? 110 : 100 }
    public var name: String { self == .tokaido ? "東海道線上り" : "横須賀線上り" }
}

/// One metre samples starting 50 m behind the departure mark.
public struct BranchPath: Sendable {
    public let stop: Double
    public let points, profiles: [SIMD4<Float>]

    public init(data: Data) throws {
        let bad = CocoaError(.fileReadCorruptFile)
        guard data.count >= 16, data.prefix(4) == Data("YU01".utf8) else { throw bad }
        let count = data.withUnsafeBytes { Int($0.loadUnaligned(fromByteOffset:4,as:UInt32.self)) }
        stop = data.withUnsafeBytes { $0.loadUnaligned(fromByteOffset:8,as:Double.self) }
        guard (5300...5400).contains(stop), Double(count)>stop+150,
              data.count == 16+32*count else { throw bad }
        var p = [SIMD4<Float>](), h = [SIMD4<Float>]()
        try data.withUnsafeBytes { bytes in
            for i in 0..<count {
                let a = bytes.loadUnaligned(fromByteOffset:16+32*i,as:SIMD4<Float>.self)
                let b = bytes.loadUnaligned(fromByteOffset:32+32*i,as:SIMD4<Float>.self)
                guard a.x.isFinite, a.y.isFinite, abs(a.z*a.z+a.w*a.w-1)<0.001,
                      b.x.isFinite, abs(b.y)<0.06, abs(b.z)<0.1, abs(b.w)<0.05 else { throw bad }
                p.append(a)
                h.append(b)
            }
        }
        points = p
        profiles = h
    }
}
