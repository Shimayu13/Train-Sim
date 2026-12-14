import AVFoundation
import Testing
@testable import TrainSimSound

@Test @MainActor func rainEngineRendersStereo() throws {
    let audio = try RainAudio.makeEngine()
    let format = try #require(AVAudioFormat(standardFormatWithSampleRate:48000,channels:2))
    try audio.enableManualRenderingMode(.offline,format:format,maximumFrameCount:1024)
    try audio.start()
    defer { audio.stop() }
    let buffer = try #require(AVAudioPCMBuffer(pcmFormat:format,frameCapacity:1024))
    var peak = [Float](repeating:0,count:2)
    for _ in 0..<96 {
        let status = try audio.renderOffline(1024,to:buffer)
        try #require(status == .success)
        let data = try #require(buffer.floatChannelData)
        for c in 0...1 {
            for i in 0..<Int(buffer.frameLength) {
                let x = abs(data[c][i])
                if !x.isFinite { Issue.record("Non-finite rain sample"); return }
                peak[c] = max(peak[c],x)
            }
        }
    }
    for value in peak { #expect(value > 0.01 && value < 1) }
}

@Test func wiperReversalFollowsBlade() {
    // Reuse identical noise at each timestamp to isolate the motor and rubber.
    func sample(_ time:Double) -> Float {
        var channel = RainChannel(seed:41)
        return channel.sample(time:time,rate:48000)
    }
    #expect(abs(sample(0)-sample(1)) < 0.0001)
    #expect(abs(sample(0.25)-sample(2.25)) < 0.0001)
    #expect(abs(sample(0.002)-sample(0.998)) > 0.01)
}

@Test func leadingCarJointEvents() {
    let mix = RunningMix()
    var voice = RunningVoice()
    var peak: Float = 0
    for i in 0...100 {
        mix.set(meters:Double(i)/2,speed:25,step:5,series:0,rain:false)
        let frame = mix.read()
        let increment = voice.block(frame,frames:960)
        for _ in 0..<960 { peak=max(peak,abs(voice.sample(frame,increment:increment))) }
    }
    #expect(voice.events == 8)
    #expect(peak > 0.03 && peak < 1)
    mix.set(meters:0,speed:0,step:0,series:1,rain:true)
    #expect(voice.block(mix.read(),frames:512) == 0)
    #expect(mix.read().rain)
}

@Test func runningMixNearTotsuka() {
    let mix = RunningMix()
    mix.set(meters:5350.125,speed:12.5,step:-7,series:2,rain:true)
    let frame = mix.read()
    #expect(frame.position == 5350.125 && frame.speed == 12.5)
    #expect(frame.step == -7 && frame.series == 2 && frame.rain)
}
