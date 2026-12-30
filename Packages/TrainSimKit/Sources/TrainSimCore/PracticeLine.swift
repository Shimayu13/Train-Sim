import Foundation

public enum PracticeLine: Sendable, CaseIterable, Hashable {
    case tokaido, yokosuka, keihin
    public static let ofunaLines: [Self] = [.tokaido, .yokosuka]
    // Practice goals only, not operational timetables or infrastructure limits.
    public var goalSeconds: Int { self == .keihin ? 2550 : self == .tokaido ? 270 : 300 }
    public var practiceLimitKPH: Int { self == .keihin ? 90 : 120 }
    public var name: String { self == .keihin ? "京浜東北線北行" : self == .tokaido ? "東海道線上り" : "横須賀線上り" }
}

/// One metre samples starting 50 m behind the departure mark.
public struct BranchPath: Sendable {
    public let stop: Double
    public let points, profiles: [SIMD4<Float>]

    public init(keihin data: Data) throws {
        let bad = CocoaError(.fileReadCorruptFile)
        guard data.count >= 16, data.prefix(4) == Data("JK01".utf8) else { throw bad }
        let n = data.withUnsafeBytes { Int($0.loadUnaligned(fromByteOffset:4,as:UInt32.self)) }
        let first = data.withUnsafeBytes { Int($0.loadUnaligned(fromByteOffset:8,as:UInt32.self)) }
        guard first == 17111, n > 46160-first, data.count == 16+32*n else { throw bad }
        var p = [SIMD4<Float>](), h = [SIMD4<Float>]()
        try data.withUnsafeBytes { bytes in
            for i in 0..<n {
                let a = bytes.loadUnaligned(fromByteOffset:16+32*i,as:SIMD4<Float>.self)
                let b = bytes.loadUnaligned(fromByteOffset:32+32*i,as:SIMD4<Float>.self)
                guard a.x.isFinite, a.y.isFinite, abs(a.z*a.z+a.w*a.w-1)<0.001,
                      b.x.isFinite, abs(b.y)<0.06, b.z == 0, abs(b.w)<0.1 else { throw bad }
                if i == 0 {
                    p = Array(repeating:a,count:first+50)
                    h = Array(repeating:b,count:first+50)
                }
                p.append(a)
                h.append(b)
            }
        }
        points = p
        profiles = h
        stop = 46145
    }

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
