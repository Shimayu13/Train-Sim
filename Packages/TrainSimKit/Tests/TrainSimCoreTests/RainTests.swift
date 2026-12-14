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
