// Controlled stereo passes, the cab coasts at 24 m/s in all cases.
import AVFoundation
@main struct PassingPreview {
    static func main() throws {
        let folder = CommandLine.arguments[1]
        let format = AVAudioFormat(standardFormatWithSampleRate:48000,channels:2)!
        let buffer = AVAudioPCMBuffer(pcmFormat:format,frameCapacity:800)!
        buffer.frameLength = 800
        for (name,cars,speed,gap,side) in [("east",10,Float(40),Float(4.5),1),("near",15,60,4,0),("far",15,38,8,1),("solo",0,40,4,0)] {
            let file = try AVAudioFile(forWriting:URL(fileURLWithPath:"\(folder)/\(name).wav"),
                settings:[AVFormatIDKey:kAudioFormatLinearPCM,AVSampleRateKey:48000,
                          AVNumberOfChannelsKey:2,AVLinearPCMBitDepthKey:16,AVLinearPCMIsFloatKey:false])
            let mix = RunningMix()
            var voice = RunningVoice()
            var peak:Float = 0
            for tick in 0..<960 {
                let t = Float(tick)/60
                var power:Float = 0
                for i in 0..<cars {
                    let z = 10 + Float(i)*20 - (t-4)*speed
                    if folder == "old" {
                        let d = hypot(z,gap)
                        let amp = max(0,1-d/60)*min(1,9/d)
                        power += amp*amp
                    } else {
                        power += PassingField.power(along:z,lateral:gap,height:0,relativeSpeed:speed)
                    }
                }
                var passing = SIMD2<Float>.zero
                passing[side] = min(1,sqrt(power))
                mix.set(meters:2400+Double(tick)*0.4,speed:24,step:0,series:0,rain:false,passing:passing)
                let frame = mix.read()
                let inc = voice.block(frame,frames:800)
                for i in 0..<800 {
                    _ = voice.sample(frame,increment:inc)
                    for c in 0...1 {
                        let value = voice.stereo[c]
                        precondition(value.isFinite && abs(value)<0.98)
                        peak = max(peak,abs(value))
                        buffer.floatChannelData![c][i] = value*min(1,Float(768000-tick*800-i)/4800)
                    }
                }
                try file.write(from:buffer)
            }
            print(name,peak)
        }
    }
}
