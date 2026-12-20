// Controlled 8 s passes: regular joints, station throat, curve.
import AVFoundation

@main struct RailPreview {
    static func main() throws {
        let folder = CommandLine.arguments[1]
        let format = AVAudioFormat(standardFormatWithSampleRate:48000,channels:2)!
        let buffer = AVAudioPCMBuffer(pcmFormat:format, frameCapacity:800)!
        buffer.frameLength = 800
        for (name,start,v,series) in [("joint",1600.0,22.4,2),("turnout",4830,15,0),("curve",1600,15,0),("pair",1600,22.1,1),("ofuna",4825,18,1)] {
            let file = try AVAudioFile(forWriting:URL(fileURLWithPath:"\(folder)/\(name).wav"),
                settings:[AVFormatIDKey:kAudioFormatLinearPCM,AVSampleRateKey:48000,
                          AVNumberOfChannelsKey:2,AVLinearPCMBitDepthKey:16,AVLinearPCMIsFloatKey:false])
            let mix = RunningMix()
            var voice = RunningVoice()
            var peak:Float = 0
            for tick in 0..<480 {
                let t = Double(tick)/60
                let bend:Float = name == "curve" && (1.5..<6).contains(t) ? 0.003 : 0
                mix.set(meters:start+t*v,speed:v,step:0,series:series,rain:false,branch:series == 1,curvature:bend)
                let frame = mix.read()
                let inc = voice.block(frame,frames:800)
                for i in 0..<800 {
                    _ = voice.sample(frame,increment:inc)
                    for c in 0...1 {
                        let value = voice.stereo[c]
                        precondition(value.isFinite && abs(value)<0.98)
                        peak = max(peak,abs(value))
                        buffer.floatChannelData![c][i] = value * min(1,Float(384000-tick*800-i)/4800)
                    }
                }
                try file.write(from:buffer)
            }
            print(name,peak,voice.events,voice.commuter.frogs)
        }
    }
}
