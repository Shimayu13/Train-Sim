// Run from the project root after swift test. Use the same 60 Hz host snapshots as the Mac.
import TrainSimDrive
import AVFoundation

@main struct E231Demo {
    static func main() throws {
        let pack = try Data(contentsOf:URL(fileURLWithPath:"Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/Ofuna.m3pack"))
        let profiles = pack.withUnsafeBytes { bytes in
            let n = Int(bytes.loadUnaligned(fromByteOffset:4,as:UInt32.self))
            return (0..<n).map { bytes.loadUnaligned(fromByteOffset:16+(n+$0)*16,as:SIMD4<Float>.self) }
        }
        let format = AVAudioFormat(standardFormatWithSampleRate:48000,channels:2)!
        let buffer = AVAudioPCMBuffer(pcmFormat:format,frameCapacity:800)!
        buffer.frameLength = 800
        let file = try AVAudioFile(forWriting:URL(fileURLWithPath:"Local/E231Audio/Ofuna.wav"),
            settings:[AVFormatIDKey:kAudioFormatLinearPCM,AVSampleRateKey:48000,
                      AVNumberOfChannelsKey:2,AVLinearPCMBitDepthKey:16,
                      AVLinearPCMIsFloatKey:false,AVLinearPCMIsBigEndianKey:false])
        let mix = RunningMix()
        var run = PracticeRun(profile:.e231)
        var voice = RunningVoice()
        var peak:Float = 0
        run.select(5)
        for tick in 0..<(60*80) {
            if tick == 40*60 { run.select(0) }
            if tick == 49*60 { run.select(-6) }
            if tick == 78*60 { run.select(0) }
            run.advance(route:profiles,cars:10)
            let k = profiles[Int(run.position+46.55)].w
            mix.set(meters:run.position,speed:run.speed,step:run.step,series:2,rain:false,effort:run.effort,curvature:k)
            let frame = mix.read()
            let inc = voice.block(frame,frames:800)
            for i in 0..<800 {
                _ = voice.sample(frame,increment:inc)
                for c in 0...1 {
                    let value = voice.stereo[c]
                    precondition(value.isFinite && abs(value)<0.98)
                    peak = max(peak,abs(value))
                    buffer.floatChannelData![c][i] = value*min(1,Float(80*48000-tick*800-i)/8000)
                }
            }
            try file.write(from:buffer)
            if tick%300 == 0 { print(tick/60,Int(run.position),Int(run.speed*3.6),k) }
        }
        print("Peak",peak,"axles",voice.events,"frogs",voice.commuter.frogs)
    }
}
