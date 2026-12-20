import Foundation
@main struct Stress {
    static func main() {
        for wet in [false,true] {
            var voice = RunningVoice()
            var l = RainChannel(seed:41), r = RainChannel(seed:107)
            var x = 0.0
            var peak:Float = 0
            for tick in 0..<36000 {
                let cycle = tick%18000
                if cycle == 0 { x = 0 }
                let t = Float(cycle)/60
                let v:Float = min(20,0.6*t,max(0,280-t))
                let effort:Float = t<33 ? 0.6 : t<260 || t>280 ? 0 : -1
                let passing:Float = cycle%3600<300 ? 1 : 0
                let state = RunningFrame(position:x,speed:v,step:effort>0 ? 5 : effort<0 ? -7 : 0,
                    series:0,rain:wet,effort:effort,branch:tick>=18000,enabled:true,passing:SIMD2(passing,0))
                let inc = voice.block(state,frames:800)
                for i in 0..<800 {
                    _ = voice.sample(state,increment:inc)
                    var sample = voice.stereo
                    if wet {
                        let time = Double(tick*800+i)/48000
                        sample.x += l.sample(time:time,rate:48000)
                        sample.y += r.sample(time:time,rate:48000)
                    }
                    precondition(sample.x.isFinite && sample.y.isFinite)
                    peak = max(peak,abs(sample.x),abs(sample.y))
                }
                x += Double(v)/60
            }
            precondition(peak > 0 && peak < 0.98)
            print("600s rain",wet,"peak",peak,"events",voice.events)
        }
    }
}
