import Foundation
import TrainSimCore

/// Secondary-source estimates for the selected service, in km/h per second.
/// See docs/physics.md for provenance and remaining approximations.
public enum TrainProfile: String, CaseIterable, Sendable {
    case e233 = "E233系3000番台"
    case e231 = "E231系1000番台"
    case e235 = "E235系1000番台"

    public var startingRate: Double { self == .e235 ? 1.85 : 2.3 }
    public var serviceRate: Double { self == .e235 ? 4.5 : 4.2 }

    func netRate(step: Int, speed: Double) -> Double {
        if step > 0 {
            // Provisional constant-power taper above 14 m/s.
            return startingRate / 3.6 * Double(step) / 5 * min(1, 14 / max(1, speed))
        }
        return serviceRate / 3.6 * Double(step) / 8
    }
}

/// M1 artificial track. SI units; the coefficients are for practice only.
public struct PracticeRun: Sendable {
    public enum Result: Equatable, Sendable {
        case arrived(error: Double)
        case missed
    }

    public static let target = 1000.0
    public static let zone = 25.0
    public static let dt = 1.0 / Double(SimulationClock.ticksPerSecond)
    public private(set) var position = 0.0
    public private(set) var acceleration = 0.0
    public private(set) var speed = 0.0
    public private(set) var tick: UInt64 = 0
    public private(set) var step = 0
    public private(set) var result: Result?
    public private(set) var stoppedTicks = 0
    public private(set) var inputs: [RunSample] = []
    // Illustrative instrument response only. No feedback into longitudinal dynamics.
    public private(set) var cylinderKPa = 0.0
    public private(set) var reservoirKPa = 850.0

    private mutating func updateGauges() {
        let target = Double(max(0, -step)) * 50
        let change = (target - cylinderKPa) * (1 - exp(-Self.dt / 0.45))
        cylinderKPa += change
        reservoirKPa = max(700, min(850, reservoirKPa - max(0, change)*0.09 + 3*Self.dt))
    }

    private var effort = 0.0

    public let profile: TrainProfile

    public init(profile: TrainProfile = .e233) {
        self.profile = profile
    }
    public var remaining: Double { Self.target - position }
    public var notch: RunSample.Notch {
        if step > 0 { return .power(UInt8(step)) }
        if step < 0 { return .brake(UInt8(-step)) }
        return .neutral
    }

    public mutating func select(_ value: Int) {
        guard result == nil else { return }
        let next = min(5, max(-8, value))
        guard next != step else { return }
        step = next
        inputs.append(RunSample(tick: tick, notch: notch, positionMeters: position,
                                speedMetersPerSecond: speed))
    }

    /// Integrate only to the instant of standstill. Never reverse on this route.
    static func integrate(speed: Double, acceleration: Double, duration: Double)
        -> (distance: Double, speed: Double) {
        let time = acceleration < 0 ? min(duration, speed / -acceleration) : duration
        return (time * (speed + 0.5 * acceleration * time), max(0, speed + acceleration * duration))
    }

    static func gravity(gradePermille: Double) -> Double {
        9.80665 * sin(atan(gradePermille / 1000))
    }

    public mutating func advance(gradePermille: Double = 0) {
        guard result == nil else { return }
        updateGauges()
        // Published rates describe net changes on level track. Do not subtract
        // running resistance twice. Neutral still coasts against resistance.
        let resistance = 0.014 + 0.00017 * speed * speed
        let demand = profile.netRate(step: step, speed: speed)
        let targetEffort = step > 0 ? demand + resistance
            : step < 0 ? min(0, demand + resistance) : 0
        // Hold an already stationary train without waiting for the brake ramp.
        if speed == 0 && step < 0 { effort = targetEffort }
        if step < 0 && effort > 0 { effort = 0 }
        effort += (targetEffort - effort) * (1 - exp(-Self.dt / 0.32))
        let motion = Self.integrate(speed: speed,
            acceleration: effort - resistance - Self.gravity(gradePermille: gradePermille),
            duration: Self.dt)
        position += motion.distance
        acceleration = (motion.speed - speed) / Self.dt
        speed = motion.speed
        tick += 1
        if remaining < -Self.zone {
            result = .missed
        } else if abs(remaining) <= Self.zone && speed < 0.1 / 3.6 {
            stoppedTicks += 1
            if stoppedTicks >= 120 { result = .arrived(error: -remaining) }
        } else {
            stoppedTicks = 0
        }
    }
}

/// Elapsed time is accumulated, never rounded to one tick per frame.
public struct FrameClock {
    private var fractionalTicks = 0.0
    public init() {}
    public mutating func consume(seconds: Double) -> Int? {
        guard seconds.isFinite, seconds >= 0 else { return nil }
        fractionalTicks += seconds * Double(SimulationClock.ticksPerSecond)
        guard fractionalTicks < 5 else {
            fractionalTicks = 0
            return nil
        }
        let count = Int(fractionalTicks)
        fractionalTicks -= Double(count)
        return count
    }
}
