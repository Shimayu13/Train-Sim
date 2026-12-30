import AVFoundation

// One generator per output channel. All mutable DSP state belongs to the
// source node's serial render callback, with no file I/O or locks.
struct RainChannel {
    var seed: UInt32
    private var low: Float = 0
    private var mid: Float = 0
    private var hiss: Float = 0
    private var hit: Float = 0
    private var ring: Float = 0
    private var frequency: Float = 0
    init(seed: UInt32) { self.seed = seed }

    mutating func sample(time: Double, rate: Float) -> Float {
        seed = seed &* 1664525 &+ 1013904223
        let noise = Float(seed >> 8) / 8388608 - 1
        low += 0.024 * (noise-low)
        mid += 0.19 * (noise-mid)
        hiss += 0.57 * (noise-hiss)
        // Short resonances from individual impacts on the roof and glass.
        if noise > 1-260/rate {
            hit = 0.022 + 0.062*abs(mid)
            frequency = 2 * .pi * (760 + Float(seed & 2047)) / rate
            ring = 0
        }
        hit *= 0.993
        ring += frequency
        let rain = 0.101*(mid-low) + 0.034*(hiss-mid) + hit*sin(ring)
        // Same two-second sweep as glassFragment; one reversal each second.
        let t = Float(time.truncatingRemainder(dividingBy:2))
        let speed = abs(sin(.pi*t))
        let reversal = max(0,1-(t-floor(t))*19)
        let rubber = speed*(0.195*low + 0.045*mid)
        let motor = 0.012*speed*sin(2 * .pi * 79*t - 6*sin(2 * .pi*t))
        let click = reversal*reversal*(0.052*sin(2 * .pi * 125*t) + 0.14*mid)
        return max(-0.8,min(0.8,rain+rubber+motor+click))
    }
}

private final class RainRender: @unchecked Sendable {
    private var left = RainChannel(seed:41)
    private var right = RainChannel(seed:107)
    private var gain: Float = 0
    private var door = DoorVoice()
    private var previousEvent: UInt64 = 0
    private var voice = RunningVoice()
    let mix: RunningMix?
    init(_ mix: RunningMix?) { self.mix = mix }
    func render(_ stamp: AudioTimeStamp, _ frames: UInt32, _ data: UnsafeMutablePointer<AudioBufferList>) -> OSStatus {
        let buffers = UnsafeMutableAudioBufferListPointer(data)
        guard buffers.count == 2, let l = buffers[0].mData?.assumingMemoryBound(to:Float.self),
              let r = buffers[1].mData?.assumingMemoryBound(to:Float.self) else { return -50 }
        let start = stamp.mFlags.contains(.hostTimeValid)
            ? AVAudioTime.seconds(forHostTime:stamp.mHostTime)
            : stamp.mSampleTime/48000
        let frame = mix?.read() ?? RunningFrame(position:0,speed:0,step:0,series:0,rain:true)
        let event = mix?.doorEvent.load(ordering:.relaxed) ?? 0
        if event != previousEvent {
            previousEvent = event
            door.start(open: event & 1 != 0, model: DoorModel(rawValue: (event >> 2) & 3) ?? .e2333000)
        }
        let increment = voice.block(frame,frames:Int(frames))
        for i in 0..<Int(frames) {
            let time = start + Double(i)/48000
            gain = frame.rain ? min(1,gain+0.0005) : max(0,gain-0.0005)
            _ = voice.sample(frame,increment:increment)
            var pair = voice.stereo
            let sliding = door.sample()
            pair += event & 2 != 0 ? SIMD2(sliding,0.48*sliding) : SIMD2(0.48*sliding,sliding)
            if gain > 0 {
                pair.x += gain*left.sample(time:time,rate:48000)
                pair.y += gain*right.sample(time:time,rate:48000)
            }
            l[i] = max(-0.98,min(0.98,pair.x))
            r[i] = max(-0.98,min(0.98,pair.y))
        }
        return noErr
    }
}

@MainActor public final class RainAudio {
    private let mix = RunningMix()
    private var sequence: UInt64 = 0
    public func playDoor(open: Bool, left: Bool, model: DoorModel = .e2333000) {
        sequence &+= 16
        mix.doorEvent.store(sequence | (model.rawValue << 2) | (left ? 2 : 0) | (open ? 1 : 0), ordering:.relaxed)
    }
    public func update(meters:Double,speed:Double,step:Int,series:Int,rain:Bool, effort:Double? = nil, branch:Bool = false, enabled:Bool = true, passing:SIMD2<Float> = .zero, curvature:Float = 0) {
        mix.set(meters:meters,speed:speed,step:step,series:series,rain:rain,effort:effort,branch:branch,enabled:enabled,passing:passing,curvature:curvature)
    }
    private var engine: AVAudioEngine?
    public init() {}
    public func stop() {
        engine?.stop()
        engine = nil
    }
    public func start() throws {
        guard engine == nil else { return }
        let audio = try Self.makeEngine(mix)
        try audio.start()
        engine = audio
    }

    nonisolated static func makeEngine(_ mix: RunningMix? = nil) throws -> AVAudioEngine {
        let audio = AVAudioEngine()
        let format = AVAudioFormat(standardFormatWithSampleRate:48000,channels:2)!
        let render = RainRender(mix)
        let node = AVAudioSourceNode(format:format) { _, stamp, frames, buffers in
            render.render(stamp.pointee,frames,buffers)
        }
        audio.attach(node)
        #if compiler(>=6.4)
        if #available(macOS 27, iOS 27, *) {
            try audio.connectNode(node,to:audio.mainMixerNode,format:format)
        } else {
            audio.connect(node,to:audio.mainMixerNode,format:format)
        }
        #else
        audio.connect(node,to:audio.mainMixerNode,format:format)
        #endif
        return audio
    }
}
