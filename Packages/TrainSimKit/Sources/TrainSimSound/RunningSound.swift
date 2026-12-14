import Foundation
import Synchronization

// One coherent host snapshot per render buffer. No UI calls on the audio thread.
final class RunningMix: Sendable {
    private let state = Atomic<UInt64>(0)
    func set(meters:Double,speed:Double,step:Int,series:Int,rain:Bool) {
        let s = UInt64(max(0,min(2000,meters))*1000)
        let v = UInt64(max(0,min(150,speed))*1000)
        let handle = UInt64(max(0,min(13,step+8)))
        let model = UInt64(max(0,min(2,series)))
        state.store(s | (v<<22) | (handle<<40) | (model<<44) | (rain ? 1<<46 : 0),ordering:.relaxed)
    }
    func read() -> RunningFrame {
        let x = state.load(ordering:.relaxed)
        return RunningFrame(position:Double(x & 0x3fffff)/1000, speed:Float((x>>22)&0x3ffff)/1000,
                            step:Int((x>>40)&15)-8, series:Int((x>>44)&3),rain:x>>46 != 0)
    }
}

struct RunningFrame {
    var position:Double
    let speed:Float
    let step,series:Int
    let rain:Bool
}

// Synthetic test voices. The trial rail joints repeat every 25 m.
struct RunningVoice {
    private var phase:Float = 0, carrier:Float = 0, rolling:Float = 0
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
            for offset in [2.4,4.5,15.5,17.6] {
                if floor((before-offset)/25) < floor((cursor-offset)/25) {
                    impact = min(1,frame.speed/12)
                    events += 1
                }
            }
        }
        last = cursor
        speed += (frame.speed-speed)*0.002
        power += (Float(max(frame.step,0))/5-power)*0.001
        brake += (Float(max(-frame.step,0))/8-brake)*0.001
        let moving = min(1,speed*1.5)
        let ratio = frame.series==0 ? Float(8.8) : (frame.series==1 ? 10.2 : 7.9)
        let angular:Float = 2 * .pi / 48000
        phase += angular*(24+speed*ratio)
        carrier += angular*((frame.series==1 ? 780 : 510)+speed*15)
        if phase>2 * .pi { phase-=2 * .pi }
        if carrier>2 * .pi { carrier-=2 * .pi }
        seed = seed &* 1664525 &+ 1013904223
        let noise = Float(seed>>8)/8388608-1
        rolling += (noise-rolling)*0.086
        let tone = sin(phase)+0.34*sin(phase*3)+0.19*sin(carrier+1.8*sin(phase))
        let drive = (power+brake*0.47)*tone*0.044
        let rail = min(1,speed/24)*(rolling*0.23+noise*0.009)
        let friction = brake*(noise*0.017+sin(carrier*2)*0.008)
        impact *= 0.9981
        return moving*(drive+rail+friction+impact*(rolling*0.55+noise*0.092))
    }
}
