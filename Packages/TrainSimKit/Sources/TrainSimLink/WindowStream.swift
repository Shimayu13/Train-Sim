import Foundation
import TrainSimCore

public enum CabStyle: UInt8, Sendable { case e231, e233, e235 }

public struct WindowSample: Sendable {
    public let time, meters, lateral, aspect, epoch: Double
    public let speed: Double
    public let lighting: UInt8
    public let line: PracticeLine
    public let occupied: UInt32
    public let style: CabStyle
    public init(time: Double, meters: Double, lateral: Double, aspect: Double, epoch: Double, speed: Double = 0, style: CabStyle = .e233, lighting: UInt8 = 0, line: PracticeLine = .tokaido, occupied: UInt32 = 0) {
        self.occupied = occupied
        self.line = line
        self.lighting = lighting & 63
        self.style = style
        self.speed = speed
        self.time = time
        self.meters = meters
        self.lateral = lateral
        self.aspect = aspect
        self.epoch = epoch
    }

    static let packetSize = 54
    func packet(_ kind: UInt8) -> Data {
        var data = Data([kind])
        for number in [time, meters, lateral, aspect, epoch, speed] {
            withUnsafeBytes(of: number.bitPattern.littleEndian) { data.append(contentsOf: $0) }
        }
        // Fourth style code is reserved for the Yokosuka E235 scenario.
        data.append((line == .yokosuka ? 3 : style.rawValue) | (lighting << 2))
        // Phase 7 is unused (the special indicator cycles through 1...5).
        // JK uses cab supervision and has no wayside occupancy word.
        let wireState: UInt32 = line == .keihin ? 0x70000000 : occupied
        withUnsafeBytes(of: wireState.littleEndian) { data.append(contentsOf: $0) }
        return data
    }

    init?(packet: Data) {
        guard packet.count == Self.packetSize else { return nil }
        let code = packet[49] & 3
        let style = CabStyle(rawValue:code) ?? .e235
        func field(_ i: Int) -> Double {
            let raw = packet.withUnsafeBytes { $0.loadUnaligned(fromByteOffset: 1+i*8, as: UInt64.self) }
            return Double(bitPattern: UInt64(littleEndian: raw))
        }
        let state = packet.withUnsafeBytes { UInt32(littleEndian: $0.loadUnaligned(fromByteOffset: 50, as: UInt32.self)) }
        let jk = state == 0x70000000
        self.init(time:field(0), meters:field(1), lateral:field(2), aspect:field(3), epoch:field(4), speed:field(5), style:style, lighting:packet[49] >> 2, line:jk ? .keihin : code == 3 ? .yokosuka : .tokaido, occupied: jk ? 0 : state)
        guard (0...150).contains(speed), time.isFinite, epoch.isFinite, (0...(line == .tokaido ? 46200.0 : 51000.0)).contains(meters),
              (-2...2).contains(lateral), (0.01...100).contains(aspect) else { return nil }
    }
}

struct WindowBuffer {
    var samples: [WindowSample] = []
    mutating func append(_ sample: WindowSample) {
        if let last = samples.last {
            guard sample.time > last.time else { return }
            if last.line != sample.line || last.epoch != sample.epoch || last.aspect != sample.aspect || last.lateral != sample.lateral {
                samples.removeAll()
            }
        }
        samples.append(sample)
        if samples.count > 12 { samples.removeFirst() }
    }

    func display(at time: Double) -> WindowSample? {
        guard let first = samples.first, let last = samples.last, time-last.time <= 0.24 else { return nil }
        let cursor = time - 2.0/30
        if cursor <= first.time { return first }
        for (a,b) in zip(samples,samples.dropFirst()) where cursor <= b.time {
            let f = (cursor-a.time)/(b.time-a.time)
            return WindowSample(time:cursor, meters:a.meters + f*(b.meters-a.meters),
                                lateral:b.lateral, aspect:b.aspect, epoch:b.epoch,
                                speed:a.speed + f*(b.speed-a.speed), style:b.style, lighting:b.lighting, line:b.line, occupied:b.occupied)
        }
        // Bound prediction to the display clock, never the physics clock.
        return WindowSample(time:cursor, meters:last.meters + last.speed * (cursor-last.time),
                            lateral:last.lateral, aspect:last.aspect, epoch:last.epoch,
                            speed:last.speed, style:last.style, lighting:last.lighting, line:last.line, occupied:last.occupied)
    }
}

/// Advance by elapsed render time, blending out minor timing errors on receipt.
struct ViewMotion {
    private var previous: WindowSample?
    private var drawnAt = 0.0

    mutating func follow(_ frame: WindowSample, now: Double) -> Double {
        let dt = now - drawnAt
        drawnAt = now
        var position = frame.meters
        if let prior = previous, prior.line == frame.line, prior.epoch == frame.epoch, dt > 0, dt < 0.25,
           frame.speed > 0, prior.speed > 0 {
            let predicted = prior.meters + dt * (prior.speed + frame.speed) / 2
            let error = frame.meters - predicted
            position = max(prior.meters, predicted + error * (1 - exp(-dt / 0.085)))
        }
        previous = WindowSample(time:frame.time, meters:position, lateral:frame.lateral,
                                aspect:frame.aspect, epoch:frame.epoch, speed:frame.speed, style:frame.style, lighting:frame.lighting, line:frame.line, occupied:frame.occupied)
        return position
    }
}
