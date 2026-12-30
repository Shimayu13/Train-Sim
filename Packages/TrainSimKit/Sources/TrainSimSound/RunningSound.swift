import Foundation
import Synchronization

// One coherent host snapshot per render buffer. No UI calls on the audio thread.
final class RunningMix: Sendable {
    let doorEvent = Atomic<UInt64>(0)
    private let state = Atomic<UInt64>(8 << 41)
    func set(meters:Double,speed:Double,step:Int,series:Int,rain:Bool, effort:Double? = nil, branch:Bool = false, enabled:Bool = true, passing:SIMD2<Float> = .zero, curvature:Float = 0) {
        let s = UInt64(max(0,min(60000,meters))*128)
        let v = UInt64(max(0,min(150,speed)) * 100)
        // 14 bits for cm/s and four for signed curvature in 0.0005/m steps.
        let bend = UInt64(8 + min(7,max(-7,(curvature*2000).rounded())))
        let handle = UInt64(max(0,min(13,step+8)))
        let model = UInt64(max(0,min(2,series)))
        let force = effort ?? (step > 0 ? Double(step)*0.12 : Double(step)*0.15)
        let signed = UInt64(max(0,min(255,(force*96+128).rounded())))
        func level(_ x: Float) -> UInt64 { UInt64((min(1,max(0,x))*7).rounded()) }
        var bits = s | (v<<23) | (handle<<41) | (model<<45)
        bits |= bend<<37
        bits |= (signed<<48) | (level(passing.x)<<56) | (level(passing.y)<<59)
        if rain { bits |= 1<<47 }
        if branch { bits |= 1<<62 }
        if enabled { bits |= 1<<63 }
        state.store(bits,ordering:.relaxed)
    }
    func read() -> RunningFrame {
        let x = state.load(ordering:.relaxed)
        let speed = Float((x>>23)&0x3fff)/100
        return RunningFrame(position:Double(x & 0x7fffff)/128, speed:speed,
                            step:Int((x>>41)&15)-8, series:Int((x>>45)&3),rain:(x>>47)&1 != 0,
                            effort:(Float((x>>48)&255)-128)/96, branch:(x>>62)&1 != 0,
                            enabled:x>>63 != 0, curvature:(Float((x>>37)&15)-8)/2000, passing:SIMD2(Float((x>>56)&7),Float((x>>59)&7))/7)
    }
}

struct RunningFrame {
    var position:Double
    let speed:Float
    let step,series:Int
    let rain:Bool
    var effort:Float = 0
    var branch = false
    var enabled = false
    var curvature:Float = 0
    var passing = SIMD2<Float>.zero
}

// Procedural cab audio. The trial rail joints repeat every 25 m.
struct RunningVoice {
    private var rumble: Float = 0, wheelBand: Float = 0, airBand: Float = 0
    private(set) var commuter = CommuterAudio()
    private var cabinNoise: Float = 0
    private static let axleOffsets = [2.4, 4.5, 15.5, 17.6]
    private var speed:Float = 0, power:Float = 0, brake:Float = 0
    private var fan:Float = 0, bridge:Float = 0, roof:Float = 0
    private var resonance:Float = 0, hiss:Float = 0, gain:Float = 0
    private var previousStep = 0
    private var passing = PassingVoice()
    private var reflection = [Float](repeating:0,count:1536)
    private var head = 0
    private(set) var stereo = SIMD2<Float>.zero
    private var seed:UInt32 = 8097
    private var last:Double?
    private var cursor:Double = 0
    private(set) var events = 0
    mutating func block(_ frame:RunningFrame, frames:Int) -> Double {
        if frame.enabled && previousStep < 0 && frame.step > previousStep {
            hiss = min(1,Float(frame.step-previousStep)/5)
        }
        previousStep = frame.step
        let delta = frame.position-cursor
        if delta < -0.000001 || delta > 2 || commuter.series != frame.series || commuter.branch != frame.branch {
            last = nil
            commuter = CommuterAudio(series:frame.series,branch:frame.branch)
            hiss = 0
            passing = PassingVoice()
            roof = 0
            bridge = 0
            resonance = 0
            speed = frame.speed
            power = 0
            brake = 0
            gain = 0
            cursor = frame.position
        }
        return max(0,frame.position-cursor)/Double(max(1,frames))
    }
    mutating func sample(_ frame:RunningFrame, increment:Double) -> Float {
        // Four axles of the leading car. Interpolate host steps in sample time.
        let before = last ?? cursor
        cursor += increment
        if increment>0 {
            for offset in Self.axleOffsets {
                let a = before-offset, b = cursor-offset
                if (frame.branch && a < 264.56 && b >= 264.56) ||
                    (!frame.branch && ((a < 132 && b >= 132) || (a < 5008 && b >= 5008))) ||
                    (a < (frame.branch ? 4859.37 : 4860) && b >= (frame.branch ? 4859.37 : 4860)) ||
                    (a < (frame.branch ? 4879.36 : 4880) && b >= (frame.branch ? 4879.36 : 4880)) {
                    commuter.strike(at:b,strength:min(1,frame.speed/10),rear:offset>10,frog:true,speed:frame.speed)
                }
                if floor((before-offset)/25) < floor((cursor-offset)/25) {
                    let strength: Float = offset < 10 ? 1 : 0.54
                    commuter.strike(at:cursor-offset, strength:strength * min(1, frame.speed / 12),
                                    rear:offset>10, frog:false)
                    events += 1
                }
            }
        }
        last = cursor
        speed += (frame.speed-speed)*0.002
        let launch:Float = frame.series == 1 ? 1.85 : 2.3
        let service:Float = frame.series == 1 ? 4.5 : 4.2
        power += (min(1,max(0,frame.effort)*3.6/launch)-power)*0.001
        brake += (min(1,max(0,-frame.effort)*3.6/service)-brake)*0.001
        let moving = min(1, speed / 1.4)
        let motion = min(1, speed / 28)
        let angular: Float = 2 * .pi / 48000
        seed = seed &* 1664525 &+ 1013904223
        let noise = Float(seed >> 8) / 8388608 - 1
        // Muffle continuous exterior noise behind the cab glazing. Keep impact
        // transients and tonal components on their own signal paths.
        cabinNoise += (noise - cabinNoise) * 0.145
        rumble += (cabinNoise - rumble) * 0.013
        wheelBand += (cabinNoise - wheelBand) * (0.062 + 0.20 * motion)
        airBand += (cabinNoise - airBand) * 0.43

        // Wheel/rail contact and vibration dominate during coasting.
        let wheel = motion * (rumble * 0.52 + (wheelBand - rumble) * 0.13)
        let airflow = motion * motion * (airBand - wheelBand) * 0.035

        let traction = commuter.drive(speed:speed, power:power, brake:brake, noise:wheelBand-rumble)
        // Broadband rubbing increases toward a stop and fades at standstill.
        let braking = brake * (1 - 0.62 * motion) * (airBand - rumble) * 0.045
        let joint = commuter.joints(noise:noise)
        // The Kashio bridge follows each axle. The Yokosuka viaduct is separate.
        let center:Double = frame.branch ? 5061 : 5064
        var deck:Float = 0
        for offset in Self.axleOffsets where abs(cursor-offset-center)<24 { deck += 0.25 }
        if frame.branch && cursor > 1410 && cursor < 2480 { deck = 0.55 }
        bridge += (deck-bridge)*0.0004
        let platform:Float = cursor < (frame.branch ? 80 : 27) || (5047...5359).contains(cursor) ? 1 : 0
        roof += (platform-roof)*0.00025
        resonance += (rumble-resonance)*0.004
        let flange = commuter.curve(speed:speed, curvature:frame.curvature, noise:airBand-wheelBand,position:cursor)
        let rail = moving*(wheel + joint + flange.x + motion*bridge*(rumble-resonance)*0.89)
        let echo = reflection[head]
        reflection[head] = rail + echo*roof*0.22
        head = (head+1)%reflection.count
        fan += angular * (frame.series == 1 ? 97 : frame.series == 2 ? 73 : 85)
        if fan >= 2 * .pi { fan -= 2 * .pi }
        let idle = 0.002*sin(fan) + 0.008*wheelBand + roof*0.019*rumble
        hiss *= 0.99985
        let air = hiss*(airBand-rumble)*0.08
        let common = rail + roof*echo*0.31 + moving*(airflow+traction+braking) + idle + air
        let pass = passing.sample(frame.passing)
        let spread = (airBand-wheelBand)*0.011*motion + moving*flange.y
        gain += ((frame.enabled ? 1 : 0)-gain)*0.002
        stereo = (SIMD2(common+spread,common-spread) + pass)*gain
        return common*gain
    }
}

// Separate stereo excitation avoids amplifying the driver's own wheel noise.
private struct PassingVoice {
    private var level = SIMD2<Float>.zero, body = SIMD2<Float>.zero
    private var sub = SIMD2<Float>.zero
    private var cabin = SIMD2<Float>.zero, shell = SIMD2<Float>.zero, low = SIMD2<Float>.zero
    private var mid = SIMD2<Float>.zero, high = SIMD2<Float>.zero
    private var seed:UInt32 = 123457

    private mutating func noise() -> Float {
        seed = seed &* 1664525 &+ 1013904223
        return Float(seed >> 8)/8388608-1
    }

    mutating func sample(_ target:SIMD2<Float>) -> SIMD2<Float> {
        guard target != .zero || level != .zero else { return .zero }
        // About 23 ms for bogie passages, 110 ms for the broader pressure swell.
        level += (target-level)*0.0009
        body += (level-body)*0.00019
        if target == .zero && max(body.x,body.y) < 0.00001 {
            self = PassingVoice()
            return .zero
        }
        let source = SIMD2(noise(),noise())
        high += (source-high)*0.19
        mid += (high-mid)*0.060
        shell += (mid-shell)*0.026
        cabin += (shell-cabin)*0.018
        low += (cabin-low)*0.015
        let pressure = (cabin-low)*(body*2.7 + (level-body)*1.5)
        let close = level*level*level
        let rolling = ((mid-shell)*0.48 + (high-mid)*0.15)*close
            + (shell-cabin)*0.45*close
        let strong = ((level - SIMD2(repeating:0.72))*3.6).clamped(lowerBound:.zero,upperBound:SIMD2(repeating:1))
        let mix = pressure + rolling + strong*level*((mid-shell)*0.28 + (high-mid)*0.065)
        sub += (mix-sub)*0.009
        let direct = mix - sub
        return direct + SIMD2(direct.y,direct.x)*0.37
    }
}

// E231, E233-3000 and E235-1000 cab perspective, 48 kHz. Modal frequencies and transitions are estimates.
struct CommuterAudio {
    private struct Mode {
        var x:Float = 0, y:Float = 0
        let c:Float, s:Float
        init(_ hz:Float, _ decay:Float) {
            let angle = 2 * Float.pi * hz / 48000
            let damping = exp(-1/(48000*decay))
            c = cos(angle)*damping
            s = sin(angle)*damping
        }
        mutating func ring() -> Float {
            let v = x*c-y*s
            y = x*s+y*c
            x = v
            return y
        }
    }
    let series:Int
    var yokosukaStock:Bool { series == 1 }
    private var body: Mode, rail: Mode, steel: Mode
    private var floorMode:Mode, crossing:Mode
    private var contact:Float = 0, rebound:Float = 0
    private var reboundSamples = 0
    let branch:Bool
    private var stationRail = Mode(660,0.021), stationSteel = Mode(1560,0.013)
    private var burst:Float = 0, scrapeBand:Float = 0
    init(series:Int = 0,branch:Bool = false) {
        self.branch = branch
        self.series = series
        body = series == 2 ? Mode(71,0.063) : series == 1 ? Mode(82,0.047) : Mode(76,0.054)
        floorMode = Mode(series == 1 ? 130 : 108,0.044)
        crossing = Mode(series == 1 ? 470 : 505,0.026)
        rail = Mode(series == 1 ? 390 : 190,0.032)
        steel = series == 2 ? Mode(1260,0.014) : series == 1 ? Mode(1280,0.011) : Mode(1250,0.013)
    }
    private var attack:Float = 0
    private var carrier:Float = 0, fundamental:Float = 0, gear:Float = 0
    private var squeal:Float = 0, wander:Float = 0, bend:Float = 0
    private(set) var frogs = 0

    mutating func strike(at location:Double,strength:Float,rear:Bool,frog:Bool,speed:Float = 15) {
        // Deterministic joint severity. Keep tails from the preceding axle.
        let n = Int((location/25).rounded())
        let weight:Float = frog ? 1.25 : (n%4 == 0 ? 0.86 : 0.36 + Float((n*13)%7)*0.047)
        let hit = strength * weight * (frog && rear ? 0.54 : 1)
        let near = hit * (rear ? 0.68 : 1)
        body.x += hit * 0.041
        floorMode.x += hit * (frog ? 0.066 : 0.058)
        rail.x += near * 0.048
        crossing.x += near * (frog ? 0.047 : 0.016)
        steel.x += near * (frog ? 0.043 : 0.021)
        attack += near * (frog ? 0.125 : 0.090)
        // Tokaido upper line. Approximate station influence by axle position.
        // Keep the quiet middle section and Yokosuka line on the original mix.
        if !branch {
            let departure = min(1,max(0,Float(580-location)/220))
            let approach = min(1,max(0,Float(location-4590)/190))
                * min(1,max(0,Float(5240-location)/200))
            let local = near * (rear ? 1.45 : 1) * (departure*0.65 + approach)
            stationRail.x += local * 0.033
            stationSteel.x += local * 0.032
            burst += local * (frog ? 0.15 : 0.16)
        }
        if frog {
            frogs += 1
            // Short secondary contact, not another axle event. Estimated path in metres.
            reboundSamples = Int(48000 * 0.24 / max(4,speed))
            rebound = near
        }
    }

    mutating func joints(noise:Float) -> Float {
        if reboundSamples > 0 {
            reboundSamples -= 1
            if reboundSamples == 0 {
                steel.x += rebound*0.021
                crossing.x += rebound*0.027
                attack += rebound*0.032
            }
        }
        attack *= 0.9991
        contact += (noise-contact)*0.27
        let low = body.ring()+floorMode.ring()+rail.ring()
        let ordinary = low + crossing.ring()+steel.ring()+attack*contact
        guard !branch else { return ordinary }
        // Band-limit the short attack independently of continuous running noise.
        scrapeBand += (contact-scrapeBand)*0.12
        burst *= 0.9996
        return ordinary + stationRail.ring()+stationSteel.ring()+burst*(contact-scrapeBand)
    }

    private static func phase(_ value:inout Float, _ hz:Float) {
        value += (2 * Float.pi / 48000)*hz
        if value >= 2 * .pi { value -= 2 * .pi }
    }

    private static func fade(_ hz:Float, _ start:Float, _ width:Float) -> Float {
        let t = min(1,max(0,(hz-start)/width))
        return t*t*(3-2*t)
    }

    // Electrical Hz. Approximate contours, especially the SC59A dip and recovery.
    static func carrierHz(series:Int, hz:Float) -> Float {
        switch series {
        case 2: return 1050 - 240*min(1,max(0,(hz-29)/21))
        case 1: return 1200
        default: return 1000 + 760*min(1,max(0,(hz-19)/22))
        }
    }

    // Arrival spectra, fitted in speed space. Acoustic centres, not controller setpoints.
    static func brakingCarrier(series:Int, kmh:Float) -> Float {
        switch series {
        case 2: return 1050 - 350*min(1,max(0,(kmh-14)/20))
        case 1: return 1200
        default: return 360 + 640*min(1,kmh/14) + 740*min(1,max(0,(kmh-14)/23))
        }
    }

    private var flutter:Float = 0
    mutating func drive(speed:Float,power:Float,brake:Float,noise:Float) -> Float {
        let kmh = speed*3.6
        let release:Float = series == 0 ? Self.fade(kmh,0,3) :
            series == 2 ? Self.fade(kmh,2,6) : Self.fade(kmh,1,7)
        let regen = brake * release
        let braking = Self.fade(brake,0,0.08)
        let load = min(1,power + (series == 2 ? 0.76 : 0.70)*regen)
        let wheel = speed / (0.86 * Float.pi)
        let teeth:Float = series == 0 ? 97 : 99
        let shaft = wheel * teeth / (series == 0 ? 16 : 14)
        let slip:Float = series == 2 ? 2.6 : yokosukaStock ? 1.7 : 2.1
        let hz = max(0,2*shaft + slip*(power-0.8*regen))
        Self.phase(&fundamental,hz)
        Self.phase(&gear,wheel*teeth)
        flutter += 0.024*(noise-flutter)
        let fc = Self.carrierHz(series:series,hz:hz)*(1-braking)
            + Self.brakingCarrier(series:series,kmh:kmh)*braking
        // Broaden switching clusters without raising the broadband noise floor.
        let spread:Float = yokosukaStock ? 115 + 510*Self.fade(hz,25,28) : series == 2 ? 220 : 520
        let width:Float = yokosukaStock ? 850 + 1400*Self.fade(kmh,8,28) : series == 2 ? 290 : 610
        Self.phase(&carrier,fc + flutter*(spread + braking*(width-spread)))

        // Truncated PWM spectrum. Maintain phase across changes of switching mode.
        let f = fundamental, c = carrier
        let depth = min(1,hz/55)
        let split = 0.58*sin(c-2*f) + 0.43*sin(c+2*f)
        let upper = sin(2*c-f) - sin(2*c+f)
        let pwm = (0.55-0.32*depth)*sin(c) + (0.48+0.42*depth)*split + 0.045*upper
        // SC59A departure recordings show a strong second carrier cluster.
        // Sum the two sidebands without cancelling them at standstill.
        let cluster = 0.46*sin(2*c-f) + 0.35*sin(2*c+f)
        let asyncTone:Float
        switch series {
        case 2: asyncTone = cluster + 0.28*split + 0.12*sin(c)
        case 1: asyncTone = 0.32*cluster + 0.22*pwm + 0.38*sin(2*c) + 0.10*sin(2*c-3*f)
        default: asyncTone = 0.67*pwm + 0.26*sin(c)
        }
        let syncStart:Float = yokosukaStock ? 67 : series == 2 ? 46 : 40
        let sync = Self.fade(hz,syncStart + braking*(series == 0 ? 4 : 0),5)
        let wide = Self.fade(hz, yokosukaStock ? 85 : 68, 6)
        let single = Self.fade(hz, yokosukaStock ? 113 : 94, 8)
        let nine = 0.48*sin(9*f) + 0.22*sin(18*f)
        let pulse = nine*(1-wide) + 0.46*sin(3*f)*wide*(1-single)
        let inverter = asyncTone*(1-sync) + pulse*sync
        // Radial force harmonics and gear mesh with shaft-order amplitude modulation.
        let fast = Self.fade(kmh,48,47)
        let orders = sin(4*shaftPhase) + (series == 0 ? 0.28 : 0.52)*sin(8*shaftPhase)
        let harmonics = (0.006 + 0.004*wide)*sin(6*f) + (0.002+0.002*sync)*sin(12*f)
        let motor = harmonics*(1-0.57*fast) + orders*fast*(series == 0 ? 0.011 : 0.014)
        let mesh = sin(gear)*(0.0015 + 0.004*load)*(1+0.14*sin(shaftPhase))
        Self.phase(&shaftPhase,shaft)
        let level:Float = series == 2 ? 0.016 : yokosukaStock ? 0.010 : 0.013
        let stopTone = (1-sync)*braking*(1-Self.fade(kmh,12,24))
        let electric = inverter + stopTone*(series == 0 ? 0.45*sin(c) : 0.24*sin(2*c))
        return mesh + load*(level*electric + motor + noise*0.014)
    }
    private var shaftPhase:Float = 0

    private var slipPhase:Float = 0, highRing:Float = 0, pressure:Float = 0
    // Mid and side. Irregular wheel contact, with friction chatter on tight bends.
    mutating func curve(speed:Float,curvature:Float,noise:Float,position:Double = 0) -> SIMD2<Float> {
        bend += (curvature-bend)*0.00022
        let tight = min(1,max(0,(abs(bend)-0.00065)*420))
        guard tight > 0, speed > 0.3 else { return .zero }
        // Slowly changing creepage plus a narrower wheel resonance on tight bends.
        Self.phase(&wander,0.12+speed*0.008)
        Self.phase(&slipPhase,0.73+speed*0.019)
        pressure += (noise-pressure)*0.018
        let contact = 0.52 + 0.42*sin(wander) + 0.13*sin(slipPhase) + pressure
        let gate = Self.fade(contact,0.24,0.68)
        let drift = 4*sin(wander) + 2*sin(slipPhase) + 65*pressure
        Self.phase(&squeal,(series == 2 ? 1160 : yokosukaStock ? 1320 : 1240) + drift)
        Self.phase(&highRing,2952 + drift + 12*noise)
        let scrape = 0.012*noise + 0.006*gate*sin(squeal)
        let exitGain:Float = branch ? 1 : 0.10 + 0.90*Self.fade(Float(position),580,240)
        let ring = (0.016*exitGain)*gate*gate*sin(highRing)
        let level = tight * min(1,speed/9)
        let sound = level*(scrape + tight*ring)
        return SIMD2(sound,sound*(bend > 0 ? 0.46 : -0.46))
    }
}
