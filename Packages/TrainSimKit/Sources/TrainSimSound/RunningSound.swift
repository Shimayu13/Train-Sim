import Foundation
import Synchronization

// One coherent host snapshot per render buffer. No UI calls on the audio thread.
final class RunningMix: Sendable {
    private let state = Atomic<UInt64>(8 << 41)
    func set(meters:Double,speed:Double,step:Int,series:Int,rain:Bool) {
        let s = UInt64(max(0,min(6000,meters))*1000)
        let v = UInt64(max(0,min(150,speed))*1000)
        let handle = UInt64(max(0,min(13,step+8)))
        let model = UInt64(max(0,min(2,series)))
        state.store(s | (v<<23) | (handle<<41) | (model<<45) | (rain ? 1<<47 : 0),ordering:.relaxed)
    }
    func read() -> RunningFrame {
        let x = state.load(ordering:.relaxed)
        return RunningFrame(position:Double(x & 0x7fffff)/1000, speed:Float((x>>23)&0x3ffff)/1000,
                            step:Int((x>>41)&15)-8, series:Int((x>>45)&3),rain:x>>47 != 0)
    }
}

struct RunningFrame {
    var position:Double
    let speed:Float
    let step,series:Int
    let rain:Bool
}

// Procedural cab audio. The trial rail joints repeat every 25 m.
struct RunningVoice {
    private var motorPhase: Float = 0, overtonePhase: Float = 0
    private var rumble: Float = 0, wheelBand: Float = 0, airBand: Float = 0
    private var jointPhase: Float = 0
    private static let axleOffsets = [2.4, 4.5, 15.5, 17.6]
    private var speed:Float = 0, power:Float = 0, brake:Float = 0, impact:Float = 0
    private var seed:UInt32 = 8097
    private var last:Double?
    private var cursor:Double = 0
    private(set) var events = 0
    mutating func block(_ frame:RunningFrame, frames:Int) -> Double {
        let delta = frame.position-cursor
        if delta < 0 || delta > 2 {
            last = nil
            impact = 0
            cursor = frame.position
        }
        return (frame.position-cursor)/Double(max(1,frames))
    }
    mutating func sample(_ frame:RunningFrame, increment:Double) -> Float {
        // Four axles of the leading car. Interpolate host steps in sample time.
        let before = last ?? cursor
        cursor += increment
        if increment>0 {
            for offset in Self.axleOffsets {
                if floor((before-offset)/25) < floor((cursor-offset)/25) {
                    impact = min(1, frame.speed / 12)
                    jointPhase = 0
                    events += 1
                }
            }
        }
        last = cursor
        speed += (frame.speed-speed)*0.002
        power += (Float(max(frame.step,0))/5-power)*0.001
        brake += (Float(max(-frame.step,0))/8-brake)*0.001
        let moving = min(1, speed / 1.4)
        let motion = min(1, speed / 28)
        let angular: Float = 2 * .pi / 48000
        seed = seed &* 1664525 &+ 1013904223
        let noise = Float(seed >> 8) / 8388608 - 1
        rumble += (noise - rumble) * 0.013
        wheelBand += (noise - wheelBand) * (0.062 + 0.20 * motion)
        airBand += (noise - airBand) * 0.43

        // Wheel/rail contact and vibration dominate during coasting.
        let wheel = motion * (rumble * 0.66 + (wheelBand - rumble) * 0.30)
        let airflow = motion * motion * (airBand - wheelBand) * 0.068

        // A quiet inverter/gear layer follows speed and handle load.
        let ratio: Float = frame.series == 0 ? 8.8 : (frame.series == 1 ? 10.2 : 7.9)
        let frequency = 18 + speed * ratio
        motorPhase += angular * frequency
        overtonePhase += angular * (frequency * 2.013 + 8)
        if motorPhase >= 2 * .pi { motorPhase -= 2 * .pi }
        if overtonePhase >= 2 * .pi { overtonePhase -= 2 * .pi }
        let load = min(1, power + brake * 0.42)
        let traction = load * (sin(motorPhase) * 0.011 + sin(overtonePhase) * 0.004
                               + (wheelBand - rumble) * 0.036)

        // Broadband rubbing increases toward a stop and fades at standstill.
        let braking = brake * (1 - 0.62 * motion) * (airBand - rumble) * 0.093
        impact *= 0.9992
        jointPhase += angular * 83
        if jointPhase >= 2 * .pi { jointPhase -= 2 * .pi }
        let joint = impact * (0.063 * sin(jointPhase) + wheelBand * 0.13 + noise * 0.024)
        return moving * (wheel + airflow + traction + braking + joint)
    }
}
