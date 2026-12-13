import Foundation

public struct WindowSample: Sendable {
    public let time, meters, lateral, aspect, epoch: Double
    public init(time: Double, meters: Double, lateral: Double, aspect: Double, epoch: Double) {
        self.time = time
        self.meters = meters
        self.lateral = lateral
        self.aspect = aspect
        self.epoch = epoch
    }

    func packet(_ kind: UInt8) -> Data {
        var data = Data([kind])
        for number in [time, meters, lateral, aspect, epoch] {
            withUnsafeBytes(of: number.bitPattern.littleEndian) { data.append(contentsOf: $0) }
        }
        return data
    }

    init?(packet: Data) {
        guard packet.count == 41 else { return nil }
        func field(_ i: Int) -> Double {
            let raw = packet.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: 1+i*8, as: UInt64.self) }
            return Double(bitPattern: UInt64(littleEndian: raw))
        }
        self.init(time:field(0), meters:field(1), lateral:field(2), aspect:field(3), epoch:field(4))
        guard time.isFinite, epoch.isFinite, (0...2000).contains(meters),
              (-2...2).contains(lateral), (0.01...100).contains(aspect) else { return nil }
    }
}

struct WindowBuffer {
    var samples: [WindowSample] = []
    mutating func append(_ sample: WindowSample) {
        if let last = samples.last {
            guard sample.time > last.time else { return }
            if last.epoch != sample.epoch || last.aspect != sample.aspect || last.lateral != sample.lateral {
                samples.removeAll()
            }
        }
        samples.append(sample)
        if samples.count > 12 { samples.removeFirst() }
    }

    func display(at time: Double) -> WindowSample? {
        guard let first = samples.first, let last = samples.last, time-last.time <= 0.1 else { return nil }
        let cursor = time - 2.0/30
        if cursor <= first.time { return first }
        for (a,b) in zip(samples,samples.dropFirst()) where cursor <= b.time {
            let f = (cursor-a.time)/(b.time-a.time)
            return WindowSample(time:cursor, meters:a.meters + f*(b.meters-a.meters),
                                lateral:b.lateral, aspect:b.aspect, epoch:b.epoch)
        }
        return last
    }
}
