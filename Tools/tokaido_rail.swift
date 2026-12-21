// Matched-duration approximation using the actual Tokaido track curvature.
import AVFoundation

@main struct TokaidoPreview {
    static func main() throws {
        let folder = CommandLine.arguments[1]
        let format = AVAudioFormat(standardFormatWithSampleRate:48000,channels:2)!
        let buffer = AVAudioPCMBuffer(pcmFormat:format, frameCapacity:800)!
        buffer.frameLength = 800
        let pack = try Data(contentsOf:URL(fileURLWithPath:"../../Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/Ofuna.m3pack"))
        let profiles = pack.withUnsafeBytes { bytes in
            let n = Int(bytes.loadUnaligned(fromByteOffset:4,as:UInt32.self))
            return (0..<n).map { bytes.loadUnaligned(fromByteOffset:16+(n+$0)*16,as:SIMD4<Float>.self) }
        }
        let cruise = 5350.0 / (290-25-18)
        for (name,start) in [("departure",20),("middle",140),("approach",248)] {
            let file = try AVAudioFile(forWriting:URL(fileURLWithPath:"\(folder)/\(name).wav"),
                settings:[AVFormatIDKey:kAudioFormatLinearPCM,AVSampleRateKey:48000,
                          AVNumberOfChannelsKey:2,AVLinearPCMBitDepthKey:16,AVLinearPCMIsFloatKey:false])
            let mix = RunningMix()
            var voice = RunningVoice()
            var peak:Float = 0
            for tick in 0..<1200 {
                let t = Double(start)+Double(tick)/60
                let v = cruise * min(1,t/50,(290-t)/36)
                let position = t < 50 ? t*v/2 : t < 254 ? cruise*(t-25) : 5350-(290-t)*v/2
                let bend = profiles[Int(position+46.55)].w
                let step = t < 50 ? 4 : t < 254 ? 0 : -4
                let force = step > 0 ? cruise/50 : step < 0 ? -cruise/36 : 0
                mix.set(meters:position,speed:v,step:step,series:0,rain:false,effort:force,branch:false,curvature:bend)
                let frame = mix.read()
                let inc = voice.block(frame,frames:800)
                for i in 0..<800 {
                    _ = voice.sample(frame,increment:inc)
                    for c in 0...1 {
                        let value = voice.stereo[c]
                        precondition(value.isFinite && abs(value)<0.98)
                        peak = max(peak,abs(value))
                        buffer.floatChannelData![c][i] = value * min(1,Float(960000-tick*800-i)/4800)
                    }
                }
                try file.write(from:buffer)
            }
            print(name,peak,voice.events,voice.commuter.frogs)
        }
    }
}
