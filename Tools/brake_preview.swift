// Controlled bench sweep, independent of route and service speed limits.
import AVFoundation

@main struct BrakePreview {
    static func main() throws {
        let folder = CommandLine.arguments[1]
        let format = AVAudioFormat(standardFormatWithSampleRate:48000,channels:2)!
        let buffer = AVAudioPCMBuffer(pcmFormat:format, frameCapacity:800)!
        buffer.frameLength = 800
        for (series,name) in ["233","235","231"].enumerated() {
            let file = try AVAudioFile(forWriting:URL(fileURLWithPath:"\(folder)/\(name).wav"),
                settings:[AVFormatIDKey:kAudioFormatLinearPCM,AVSampleRateKey:48000,
                          AVNumberOfChannelsKey:2,AVLinearPCMBitDepthKey:16,AVLinearPCMIsFloatKey:false])
            let mix = RunningMix()
            var voice = RunningVoice()
            var position = 1600.0
            var peak:Float = 0
            for tick in 0..<(60*82) {
                let t = Double(tick)/60
                let kmh = max(0,min(120,108+t,2*(78-t)))
                let step = t < 15 ? 5 : t < 18 ? 0 : -4
                let force = step > 0 ? 0.28 : step == 0 ? 0.0 : -2/3.6
                position += kmh/216
                mix.set(meters:position,speed:kmh/3.6,step:step,series:series,rain:false,effort:force)
                let frame = mix.read()
                let inc = voice.block(frame,frames:800)
                for i in 0..<800 {
                    _ = voice.sample(frame,increment:inc)
                    for c in 0...1 {
                        let value = voice.stereo[c]
                        precondition(value.isFinite && abs(value)<0.98)
                        peak = max(peak,abs(value))
                        buffer.floatChannelData![c][i] = value * min(1,Float(82*48000-tick*800-i)/8000)
                    }
                }
                try file.write(from:buffer)
                if tick%60 == 0 { print(name,t,kmh,step,force) }
            }
            print(name,"peak",peak)
        }
    }
}
