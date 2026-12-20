// Compile with RunningSound.swift. Identical speed and load inputs for A/B comparison.
import AVFoundation

@main struct AudioDemo {
    static func main() throws {
        let format = AVAudioFormat(standardFormatWithSampleRate:48000,channels:2)!
        for (series,name) in ["E233","E235","E231","Bridge"].enumerated() {
            let url = URL(fileURLWithPath:"Local/M44/"+name+".wav")
            let file = try AVAudioFile(forWriting:url,settings:[
                AVFormatIDKey:kAudioFormatLinearPCM,AVSampleRateKey:48000,
                AVNumberOfChannelsKey:2,AVLinearPCMBitDepthKey:16,
                AVLinearPCMIsFloatKey:false,AVLinearPCMIsBigEndianKey:false])
            let buffer = AVAudioPCMBuffer(pcmFormat:format,frameCapacity:800)!
            buffer.frameLength = 800
            var voice = RunningVoice()
            let bridge = series == 3
            var x = bridge ? 4930.0 : 0.0
            var peak:Float = 0
            let duration = bridge ? 15 : 27
            for tick in 0..<(duration*60) {
                let t = Float(tick)/60
                let speed:Float = bridge ? 21 : min(9,0.6*t,max(0,26-t))
                let handle = bridge ? 0 : t<15 ? 5 : t<17 || t>=26 ? 0 : -7
                let passing:Float = bridge ? min(1,max(0,2-abs(t-3))) : 0
                let frame = RunningFrame(position:x,speed:speed,step:handle,series:series%3,
                    rain:false,effort:handle>0 ? 0.6 : handle<0 ? -1 : 0,
                    enabled:true,passing:SIMD2(0,passing))
                let inc = voice.block(frame,frames:800)
                for i in 0..<800 {
                    _ = voice.sample(frame,increment:inc)
                    let fade = min(1,Float(duration*48000-tick*800-i)/8000)
                    for c in 0...1 {
                        let sample = voice.stereo[c]*fade
                        precondition(sample.isFinite && abs(sample)<1)
                        peak = max(peak,abs(sample))
                        buffer.floatChannelData![c][i] = sample
                    }
                }
                try file.write(from:buffer)
                x += Double(speed)/60
            }
            print(name,peak)
        }
    }
}
