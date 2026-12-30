import Foundation

public enum DoorModel: UInt64, CaseIterable, Sendable {
    case e2333000, e2311000, e2351000, e2331000

    // Approximate acoustic parameters.
    fileprivate var tuning: (hz: Float, drive: Float, roll: Float, latch: Float,
                              openEnd: Float, closeEnd: Float, rebound: Float) {
        switch self {
        case .e2333000: (290, 0.0018, 0.058, 75, 1.98, 2.64, 0.135)
        case .e2311000: (166, 0.0031, 0.114, 82, 2.08, 3.00, 0.265)
        case .e2351000: (335, 0.0015, 0.073, 87, 2.54, 2.55, 0.155)
        case .e2331000: (325, 0.002, 0.085, 66, 2.62, 2.94, 0)
        }
    }
}

/// One door cycle at 48 kHz. All state belongs to the render thread.
struct DoorVoice {
    static let sampleCount = 172800
    private var sampleIndex = sampleCount
    private var resonance: Float = 0
    private var velocity: Float = 0
    private var model = DoorModel.e2333000
    private var opening = false
    private var tuning = DoorModel.e2333000.tuning
    private var phase: Float = 0
    private var seed: UInt32 = 431
    private var low: Float = 0
    private var body: Float = 0
    private var rumble: Float = 0

    mutating func start(open: Bool, model: DoorModel = .e2333000) {
        resonance = 0
        velocity = 0
        self.model = model
        opening = open
        tuning = model.tuning
        sampleIndex = 0
        phase = 0
        low = 0
        body = 0
        rumble = 0
    }

    // Three pairs, with the first bell still ringing under the second.
    static func chime(at t: Float) -> Float {
        guard t >= 0 && t < 3 else { return 0 }
        func ping(_ age: Float, _ hz: Float) -> Float {
            guard age > 0 && age < 0.74 else { return 0 }
            let envelope = min(1, age * 75, (0.74 - age) * 10) * exp(-3.8 * age)
            let angle = 2 * Float.pi * hz * age
            return 0.034 * envelope * (sin(angle) + 0.07 * sin(2 * angle))
        }
        let age = t - floor(t)
        return ping(age, 810) + ping(age - 0.25, 610)
    }

    mutating func sample() -> Float {
        guard sampleIndex < Self.sampleCount else { return 0 }
        let t = Float(sampleIndex) / 48000
        sampleIndex += 1
        let end = opening ? tuning.openEnd : tuning.closeEnd
        seed = seed &* 1664525 &+ 1013904223
        let noise = Float(seed >> 8)/8388608 - 1
        low += 0.22 * (noise - low)
        body += 0.048 * (low - body)
        rumble += 0.012 * (body - rumble)

        let mechanical = model == .e2331000
            ? commuterDoor(at: t, end: end)
            : suburbanDoor(at: t, end: end)
        return mechanical + Self.chime(at: t - 0.22)
    }

    private mutating func suburbanDoor(at t: Float, end: Float) -> Float {
        let dt = t - end
        let older = model == .e2311000
        let coast: Float = opening ? 0.08 : (older ? 0.52 : 0.21)
        let travel = max(0, min(1, (t - 0.12) * 4, (-dt - coast) * 2.6))
        let speed = travel * (0.96 + 0.04 * sin(8*t) + 0.17 * rumble)
        phase += (2 * Float.pi / 48000) * tuning.hz * speed * (opening ? 1 : 0.88)

        // The rollers excite the panel even when the motor is barely audible.
        let rate = (2 * Float.pi / 48000) * (tuning.latch + (older ? 14 : 73) * speed)
        velocity += rate * (body - resonance - (older ? 0.23 : 0.42) * velocity)
        resonance += rate * velocity
        let rollers = resonance + 0.28 * body + 0.022 * low
        let ripple = 1 + (older ? 0.30 : 0.12) * sin(phase / 8)
        let drive = tuning.drive * sin(phase) + tuning.roll * rollers * ripple

        // The short metal contact dies away before the lower panel vibration.
        func impact(_ age: Float, _ metal: Float) -> Float {
            guard age > 0 && age < 0.40 else { return 0 }
            let angle = 2 * Float.pi * tuning.latch * age
            let panel = 0.029 * sin(angle) + 0.018 * sin(1.91 * angle)
            let thump = (panel + 0.38 * rumble + 0.14 * resonance) * exp(-12 * age)
            let edge = (0.11 * low + 0.29 * body + 0.018 * sin(4.61 * angle))
            let strike = metal * edge * exp(-34 * age)
            return min(1, age * 320, (0.40 - age) * 18) * (thump + strike)
        }
        let release = (opening ? 0.68 : 0.26) * impact(t - 0.11, 0.8)
        let slide = travel * drive + release
        if opening {
            return slide + 0.34 * impact(t - 0.25, 0.68) + 0.23 * impact(t - 1.12, 0.6)
                + 0.87 * impact(dt, 0.82) + 0.26 * impact(dt - tuning.rebound, 0.5)
        }

        let seal = max(0, min(1, (dt + (older ? 0.24 : 0.13)) * 12, -dt * 23))
        let friction = seal * (0.053 * body + 0.012 * low)
        let second = dt - tuning.rebound
        switch model {
        case .e2333000:
            let catchSound = 0.41 * impact(dt + 0.14, 1.42) + 0.25 * impact(dt + 0.064, 1)
            return slide + friction + catchSound + impact(dt, 1.04) + 0.19 * impact(second, 0.4)
        case .e2311000:
            let rattle = 0.36 * impact(t - 1.58, 0.76) + 0.47 * impact(t - 1.76, 0.65)
            let stop = 0.64 * impact(dt, 0.68) + impact(second, 0.84)
            return slide + rattle + friction + stop * max(0, min(1, (0.58 - dt) * 15))
        case .e2351000:
            let age = dt - 0.86
            let lock = max(0, min(1, age * 98, (0.105 - age) * 13)) * (0.064 * body + 0.022 * low)
            return slide + 0.48 * friction + impact(dt, 0.8) + 0.59 * impact(second, 0.22) + lock
        case .e2331000:
            return slide
        }
    }

    // E233-1405 and -1476: rolling contact eases off before a single heavy closure.
    private mutating func commuterDoor(at t: Float, end: Float) -> Float {
        let travel = max(0, min(1, (t - 0.18) * 4, (end - 0.19 - t) * 2))
        let speed = travel * (0.94 + 0.06 * sin(7*t) + 0.25 * rumble)
        phase += (2 * Float.pi / 48000) * tuning.hz * speed
        // A broad, speed-dependent panel resonance excited by the rollers.
        let rate = (2 * Float.pi / 48000) * (105 + 95 * speed)
        velocity += rate * (body - resonance - 0.38 * velocity)
        resonance += rate * velocity
        let rollers = (0.39 * body + 0.82 * resonance + 0.018 * low) * (1 + 0.19 * sin(phase / 9))
        let slide = travel * (tuning.drive * sin(phase) + tuning.roll * rollers)
        func knock(_ dt: Float) -> Float {
            guard dt > 0 && dt < 0.42 else { return 0 }
            let a = 2 * Float.pi * tuning.latch * dt
            let panel = 0.039 * sin(a) + 0.021 * sin(2.1 * a) + 0.014 * sin(3.04 * a)
            let thud = (panel + 0.47 * rumble + 0.12 * resonance) * exp(-11 * dt)
            let contact = (0.27 * body + 0.064 * low) * exp(-24 * dt)
            return min(1, dt * 140, (0.42 - dt) * 15) * (thud + contact)
        }
        let release = (opening ? 0.34 : 0.18) * knock(t - 0.12)
        let check = 0.24 * knock(t - end + 0.46)
        let dt = t - end
        let seal = max(0, min(1, (dt + 0.14) * 10, -dt * 15))
        let scrape = seal * (0.17 * body + 0.043 * low)
        let stop = knock(dt) + 0.32 * knock(dt - 0.034)
        let catchSound = opening ? 0.22 * knock(dt + 0.115) + 0.13 * knock(dt - 0.31) : 0
        return slide + release + check + (opening ? catchSound : scrape) + stop
    }
}
