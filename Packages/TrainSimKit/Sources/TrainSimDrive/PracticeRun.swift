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

    public var motorKW: Int { self == .e231 ? 95 : 140 }
    public var mainCars: Int { self == .e235 ? 11 : 10 }

    // Specific installed output is a proxy, not a measured tractive effort curve.
    func powerPerCar(_ cars: Int) -> Double {
        let motors = (self == .e231 ? 4 : 6)
        let count = cars == 15 ? motors + 2 : cars == 15 - mainCars ? 2 : motors
        return Double(count * 4 * motorKW) / Double(max(1, cars))
    }

    func netRate(step: Int, speed: Double, cars: Int? = nil) -> Double {
        if step > 0 {
            let output = powerPerCar(cars ?? mainCars)
            let knee = 13 * sqrt(output / 152)
            return startingRate / 3.6 * Double(step) / 5 * min(1, knee / max(1, speed))
        }
        return serviceRate / 3.6 * Double(step) / 8
    }
}

/// SI units. Route resistance coefficients are provisional.
public struct PracticeRun: Sendable {
    public enum Result: Equatable, Sendable {
        case arrived(error: Double)
        case missed
    }

    public static let target = 5350.0
    public static let zone = 25.0
    // Model distances. Reserve 0.5 m at each end including the end railing.
    public static func formationLength(profile: TrainProfile, cars: Int) -> Double {
        if profile == .e235 { return Double(cars)*20 }
        return Double(cars)*20 + (cars == 15 ? 1.128 : cars == 10 ? 1 : 0)
    }

    public func arrivalRange(cars: Int) -> ClosedRange<Double> {
        let length = Self.formationLength(profile: profile, cars: cars)
        let early = min(Self.zone, max(0, 302.5 - length))
        return -8.5...early  // remaining metres, positive before the marker
    }

    public static let dt = 1.0 / Double(SimulationClock.ticksPerSecond)
    public private(set) var position = 0.0
    public private(set) var acceleration = 0.0
    public private(set) var speed = 0.0
    public private(set) var tick: UInt64 = 0
    public private(set) var step = 0
    public private(set) var result: Result?
    public private(set) var stoppedTicks = 0
    private static let confirmationTicks = 2 * SimulationClock.ticksPerSecond
    private var departureCandidate: UInt64?
    public private(set) var departureTick: UInt64?
    public private(set) var departureConfirmed = false
    /// Credit the start of the first stationary tick, only after a confirmed stop.
    public var arrivalTick: UInt64? {
        guard case .arrived = result else { return nil }
        return tick - UInt64(Self.confirmationTicks)
    }
    public var arrivalDelta: Double? {
        arrivalTick.map { SimulationClock.seconds(at:$0) - Double(line.goalSeconds) }
    }
    public private(set) var inputs: [RunSample] = []
    // Illustrative instrument response only. No feedback into longitudinal dynamics.
    public private(set) var cylinderKPa = 0.0
    public private(set) var reservoirKPa = 850.0

    private mutating func updateGauges(cars: Int) {
        // Approximate blended braking. Air takes over at walking speed.
        let blend = min(1, max(0, (speed * 3.6 - 5) / 15))
        let electric = min(0.75, profile.powerPerCar(cars) / 400) * blend
        let target = Double(max(0, -effectiveStep)) * 50 * (1 - electric)
        let change = (target - cylinderKPa) * (1 - exp(-Self.dt / 0.45))
        cylinderKPa += change
        reservoirKPa = max(700, min(850, reservoirKPa - max(0, change)*0.09 + 3*Self.dt))
    }

    public private(set) var effort = 0.0

    public let profile: TrainProfile

    public let line: PracticeLine
    public let stop: Double
    public var specialActive = false
    public private(set) var protection: BlockProtection
    public var effectiveStep: Int { protection.braking ? -8 : step }

    public init(profile: TrainProfile = .e233, line: PracticeLine = .tokaido, stop: Double = PracticeRun.target, following: Bool = false, stationHold: Bool = false) {
        protection = BlockProtection(line: line, stop: stop, following: following, stationHold: stationHold)
        self.line = line
        self.stop = stop
        self.profile = profile
    }
    public var remaining: Double { stop - position }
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

    /// M3A4 fields are height, grade ratio, bank and signed curvature (1/m).
    /// Equal car weights. The extension behind the first sample is straight and level.
    static func routeLoad(_ samples: [SIMD4<Float>], front: Double, cars: Int, profile: TrainProfile? = nil)
        -> (grade: Double, curve: Double) {
        guard cars > 0, samples.count > 1 else { return (0,0) }
        var grade = 0.0, curvature = 0.0
        for car in 0..<cars {
            // Car 1 is at the Ofuna end. Match the centres in m3_stock.
            var distance = (Double(car) + 0.5)*20
            if let profile, profile != .e235, cars == 10 || cars == 15 {
                let number = cars - car
                if number <= 5 {
                    distance += number < 4 ? 1 : number == 4 ? 0.75 : 0.25
                }
                if number <= 10 && cars == 15 { distance += 0.128 }
            }
            let t = front + 50 - distance
            guard t >= 0, t < Double(samples.count-1) else { continue }
            let i = Int(t)
            let v = samples[i] + (samples[i+1]-samples[i])*Float(t-Double(i))
            grade += Double(v.y)
            curvature += abs(Double(v.w))
        }
        return (1000*grade/Double(cars), 9.80665*0.6*curvature/Double(cars))
    }

    public mutating func advance(route: [SIMD4<Float>], cars: Int) {
        let load = Self.routeLoad(route, front: position, cars: cars, profile: profile)
        advance(gradePermille: load.grade, curveResistance: load.curve, cars: cars)
    }

    public mutating func advance(gradePermille: Double = 0, curveResistance: Double = 0, cars requestedCars: Int? = nil) {
        let cars = requestedCars ?? profile.mainCars
        guard result == nil else { return }
        let step = effectiveStep
        updateGauges(cars: cars)
        // Published rates describe net changes on level track. Do not subtract
        // running resistance twice. Neutral still coasts against resistance.
        let resistance = 0.014 + 0.00017 * speed * speed
        let demand = profile.netRate(step: step, speed: speed, cars: cars)
        // Fade traction near the vehicle limit. No forced braking on descents.
        let cutback = min(1, max(0, (120 - speed * 3.6) / 5))
        let targetEffort = step > 0 ? (demand + resistance) * cutback
            : step < 0 ? min(0, demand + resistance) : 0
        // Hold an already stationary train without waiting for the brake ramp.
        if speed == 0 && step < 0 { effort = targetEffort }
        if step < 0 && effort > 0 { effort = 0 }
        effort += (targetEffort - effort) * (1 - exp(-Self.dt / 0.32))
        let motion = Self.integrate(speed: speed,
            acceleration: effort - resistance - curveResistance - Self.gravity(gradePermille: gradePermille),
            duration: Self.dt)
        position += motion.distance
        acceleration = (motion.speed - speed) / Self.dt
        speed = motion.speed
        tick += 1
        protection.update(front: position, length: Self.formationLength(profile: profile, cars: cars),
                          seconds: SimulationClock.seconds(at: tick), kmh: speed*3.6, specialActive: specialActive)
        if !departureConfirmed {
            if speed < 0.1 / 3.6 { departureCandidate = nil }
            else if departureCandidate == nil { departureCandidate = tick }
            if position >= 0.5 {
                departureTick = departureCandidate
                departureConfirmed = true
            }
        }
        let range = arrivalRange(cars: cars)
        if remaining < range.lowerBound {
            result = .missed
        } else if range.contains(remaining) && speed < 0.1 / 3.6 {
            stoppedTicks += 1
            if stoppedTicks >= Self.confirmationTicks { result = .arrived(error: -remaining) }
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
