import Foundation
import TrainSimCore

/// Secondary-source estimates for the selected service, in km/h per second.
/// See docs/physics.md for provenance and remaining approximations.
public enum TrainProfile: String, CaseIterable, Sendable {
    case e2331000 = "E233系1000番台"
    public static let suburban: [Self] = [.e233,.e231,.e235]
    case e233 = "E233系3000番台"
    case e231 = "E231系1000番台"
    case e235 = "E235系1000番台"

    public var startingRate: Double { self == .e235 ? 1.85 : self == .e2331000 ? 2.5 : 2.3 }
    public var serviceRate: Double { self == .e235 ? 4.5 : self == .e2331000 ? 5.0 : 4.2 }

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
        if profile == .e235 || profile == .e2331000 { return Double(cars)*20 }
        return Double(cars)*20 + (cars == 15 ? 1.128 : cars == 10 ? 1 : 0)
    }

    public func arrivalRange(cars: Int) -> ClosedRange<Double> {
        if line == .keihin { return -6...6 } // 200 m train, short commuter platforms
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
    // Dwell is simulation time, so pauses and display frame rate cannot close doors.
    private var dwellTicks = 0
    public var doorsOpen: Bool {
        if case .arrived = result { return true }
        return dwellTicks > 0
    }
    public var doorSeconds: Int {
        (dwellTicks + SimulationClock.ticksPerSecond - 1) / SimulationClock.ticksPerSecond
    }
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
        arrivalTick.map { SimulationClock.seconds(at:$0) - Double(goalSeconds) }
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
    public enum Journey: String, CaseIterable, Sendable {
        case keihinTokyo = "横浜 → 東京（各駅停車）"
        case joYokohama = "横浜 → 東京"
        case joShinKawasaki = "新川崎 → 東京"
        case joKosugi = "武蔵小杉 → 東京"
        case joNishiOi = "西大井 → 東京"
        case joShinagawa = "品川 → 東京（地下）"
        case joShimbashi = "新橋 → 東京"
        case joThrough = "大船 → 東京（横須賀線）"
        public var viaKosugi: Bool {
            switch self {
            case .joThrough, .joYokohama, .joShinKawasaki, .joKosugi, .joNishiOi, .joShinagawa, .joShimbashi: true
            default: false
            }
        }
        case local = "大船 → 戸塚"
        case kawasaki = "横浜 → 川崎"
        case toKawasaki = "大船 → 川崎"
        case shinagawa = "川崎 → 品川"
        case toShinagawa = "大船 → 品川"
        case tokyo = "品川 → 東京"
        case toTokyo = "大船 → 東京"
        public var includesTokyo: Bool { self == .tokyo || self == .toTokyo }
        public var includesShinagawa: Bool { self == .shinagawa || self == .toShinagawa || includesTokyo }
        public var includesKawasaki: Bool { self == .kawasaki || self == .toKawasaki || includesShinagawa }
        case through = "大船 → 横浜"
        case north = "戸塚 → 横浜"
        case east = "東戸塚 → 横浜"
        case hodogaya = "保土ケ谷 → 横浜"
    }
    public let journey: Journey
    private let itinerary: [(name: String, metre: Double, time: Int)]
    private var leg = 1
    public var origin: Double { itinerary[0].metre }
    public var previousStop: Double { itinerary[leg-1].metre }
    public var stop: Double { itinerary[leg].metre }
    public var destination: String { itinerary[leg].name }
    public var departure: String { itinerary[leg-1].name }
    public var goalSeconds: Int { itinerary.last!.time - itinerary[0].time }
    public var scheduledSeconds: Int { itinerary[leg].time - itinerary[0].time }
    // JK+ metre samples from the track 4 join, measured on the actual running line.
    public static let keihinStops: [(name: String, metre: Double, time: Int)] = [
        ("横浜",17394,0),("東神奈川",19042,150),("新子安",21259,330),
        ("鶴見",24557,570),("川崎",27787,810),("蒲田",31724,1080),
        ("大森",34849,1320),("大井町",36888,1500),("品川",39370,1680),
        ("高輪ゲートウェイ",40190,1800),("田町",41559,1950),("浜松町",43010,2100),
        ("新橋",44262,2250),("有楽町",45330,2400),("東京",46145,2550)
    ]
    public var platformLeft: Bool {
        if line == .keihin { return destination == "品川" }
        if line == .yokosuka { return destination == "西大井" }
        return ["戸塚","横浜","品川"].contains(destination)
    }
    public let restartedStop: Double

    public var specialActive = false
    public private(set) var protection: BlockProtection
    public var effectiveStep: Int { doorsOpen ? min(-1, step) : protection.braking ? min(step, line == .keihin ? -protection.atc.notch : -8) : step }

    public init(profile: TrainProfile = .e233, line: PracticeLine = .tokaido, stop: Double = PracticeRun.target, following: Bool = false, stationHold: Bool = false, journey: Journey = .local) {
        let journey: Journey = line == .keihin ? .keihinTokyo : journey == .keihinTokyo ? .local : line == .tokaido && journey.viaKosugi ? .toTokyo : line == .yokosuka && journey.includesKawasaki ? .through : journey
        self.journey = journey
        restartedStop = stop
        var stops: [(String,Double,Int)] = [("大船",0,0),("戸塚",stop,line.goalSeconds)]
        if journey != .local {
            if line == .yokosuka {
                stops += [("東戸塚",9600,480),("保土ケ谷",14671,735),("横浜",17598,930)]
            } else { stops.append(("横浜",17392,870)) }
        }
        if journey.includesKawasaki { stops.append(("川崎",27794,1350)) }
        if journey.includesShinagawa { stops.append(("品川",39438,1890)) }
        if journey.includesTokyo { stops += [("新橋",44283,2190),("東京",46145,2370)] }
        if journey.viaKosugi {
            stops += [("新川崎",29740,1470),("武蔵小杉",32395,1650),("西大井",38846,1980),
                      ("品川",42474,2220),("新橋",47211,2520),("東京",49133,2700)]
        }
        if line == .keihin { stops = Self.keihinStops }
        let skip = switch journey {
        case .keihinTokyo: 0
        case .local, .through, .toKawasaki, .toShinagawa, .toTokyo: 0
        case .joThrough: 0
        case .joYokohama: 4
        case .joShinKawasaki: 5
        case .joKosugi: 6
        case .joNishiOi: 7
        case .joShinagawa: 8
        case .joShimbashi: 9
        case .tokyo: 4
        case .shinagawa: 3
        case .kawasaki: 2
        case .north: 1
        case .east: line == .yokosuka ? 2 : 1
        case .hodogaya: line == .yokosuka ? 3 : 1
        }
        itinerary = Array(stops.dropFirst(skip))
        position = stops[skip].1
        protection = BlockProtection(line: line, stop: stop, following: following, stationHold: stationHold,
                                     extended: skip > 0, origin: position, kawasaki: journey.includesKawasaki)
        self.line = line
        self.profile = line == .keihin ? .e2331000 : profile == .e2331000 ? .e233 : profile
    }
    public var remaining: Double { stop - position }
    public var notch: RunSample.Notch {
        if step > 0 { return .power(UInt8(step)) }
        if step < 0 { return .brake(UInt8(-step)) }
        return .neutral
    }

    public var canResetATS: Bool {
        speed == 0 && step == -8 && protection.requiresReset && protection.aspect != .stop && protection.pattern > 0
    }

    @discardableResult public mutating func resetATS() -> Bool {
        canResetATS && protection.resetBrake()
    }

    public mutating func select(_ value: Int) {
        guard result == nil else { return }
        let next = min(doorsOpen ? 0 : 5, max(-8, value))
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
            if let profile, profile != .e235, profile != .e2331000, cars == 10 || cars == 15 {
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
        let load = Self.routeLoad(route, front: position, cars: line == .keihin ? 10 : cars, profile: profile)
        advance(gradePermille: load.grade, curveResistance: load.curve, cars: cars)
    }

    public mutating func advance(gradePermille: Double = 0, curveResistance: Double = 0, cars requestedCars: Int? = nil) {
        let cars = line == .keihin ? 10 : requestedCars ?? profile.mainCars
        guard result == nil else { return }
        if dwellTicks > 0 {
            tick += 1
            updateGauges(cars: cars)
            dwellTicks -= 1
            if dwellTicks == 0 {
                if line != .keihin && ((journey.viaKosugi && ["横浜","西大井"].contains(destination)) ||
                    ["戸塚","川崎","品川"].contains(destination)) {
                    protection = BlockProtection(line: line, stop: restartedStop, following: false,
                        stationHold: false, extended: true, origin: position, kawasaki: journey.includesKawasaki)
                }
                leg += 1
                if line == .keihin {
                    protection.atc.station += 1
                    protection.update(front: position, length: 200, seconds: SimulationClock.seconds(at: tick),
                                      kmh: 0, specialActive: specialActive)
                }
                stoppedTicks = 0
            }
            return
        }
        let step = effectiveStep
        updateGauges(cars: cars)
        // Published rates describe net changes on level track. Do not subtract
        // running resistance twice. Neutral still coasts against resistance.
        let resistance = 0.014 + 0.00017 * speed * speed
        let demand = profile.netRate(step: step, speed: speed, cars: cars)
        // Regulate net acceleration. Cutting the resistance compensation as well
        // previously established an equilibrium several km/h below the limit.
        let ceiling = Double(protection.limit) / 3.6
        let targetEffort = step > 0 ? demand + resistance
            : step < 0 ? min(0, demand + resistance) : 0
        // Hold an already stationary train without waiting for the brake ramp.
        if speed == 0 && step < 0 { effort = targetEffort }
        if step < 0 && effort > 0 { effort = 0 }
        effort += (targetEffort - effort) * (1 - exp(-Self.dt / 0.32))
        let load = resistance + curveResistance + Self.gravity(gradePermille: gradePermille)
        if step > 0 {
            // Limit positive power only. Gravity can still cause an overspeed.
            let allowance = max(0, ceiling - speed) / Self.dt
            effort = min(effort, max(0, load + allowance))
        }
        let motion = Self.integrate(speed: speed,
            acceleration: effort - load,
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
            if position >= origin + 0.5 {
                departureTick = departureCandidate
                departureConfirmed = true
            }
        }
        let range = arrivalRange(cars: cars)
        if remaining < range.lowerBound {
            result = .missed
        } else if range.contains(remaining) && speed == 0 {
            stoppedTicks += 1
            if stoppedTicks >= Self.confirmationTicks {
                effort = 0
                acceleration = 0
                if step > 0 { select(0) }
                if leg+1 == itinerary.count {
                    result = .arrived(error: -remaining)
                } else {
                    dwellTicks = 15 * SimulationClock.ticksPerSecond
                }
            }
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
