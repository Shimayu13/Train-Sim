import TrainSimCore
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

@Test func stereoTrafficAndMute() {
    let mix = RunningMix()
    mix.set(meters:5061,speed:24,step:-5,series:1,rain:false,effort:-0.75,
            branch:true,passing:SIMD2(1,0))
    var frame = mix.read()
    #expect(frame.branch && frame.enabled && !frame.rain && frame.effort == -0.75)
    #expect(frame.passing == SIMD2(1,0))
    var voice = RunningVoice()
    var energy = SIMD2<Float>.zero
    for block in 0..<60 {
        frame.position += 0.4
        if block == 45 { frame.enabled = false }
        let inc = voice.block(frame,frames:800)
        for _ in 0..<800 {
            _ = voice.sample(frame,increment:inc)
            energy += voice.stereo * voice.stereo
        }
    }
    #expect(energy.x > energy.y * 1.3 && energy.y > 0)
    #expect(abs(voice.stereo.x)+abs(voice.stereo.y) < 0.00001)
}

@Test func powerAndBridgeChangeSound() {
    func trace(_ position: Double, _ effort: Float, _ series: Int, _ branch: Bool) -> [Float] {
        var voice = RunningVoice()
        let frame = RunningFrame(position:position,speed:18,step:5,series:series,rain:false,
                                 effort:effort,branch:branch,enabled:true)
        let inc = voice.block(frame,frames:8192)
        return (0..<8192).map { _ in voice.sample(frame,increment:inc) }
    }
    let coast = trace(1800,0,0,false)
    #expect(coast != trace(1800,0,0,true))
    #expect(coast != trace(5065,0,0,false))
    let powered = (0...2).map { trace(1800,0.5,$0,false) }
    #expect(Set(powered).count == 3 && !powered.contains(coast))
}

@Test func e233CurveAndSwitches() {
    let mix = RunningMix()
    mix.set(meters:130,speed:25,step:0,series:0,rain:true,curvature:-0.003)
    var frame = mix.read()
    #expect(frame.curvature == -0.003 && frame.rain && frame.speed == 25)
    var left = CommuterAudio(), right = CommuterAudio(), straight = CommuterAudio()
    var energy:Float = 0
    for _ in 0..<48000 {
        let a = left.curve(speed:20,curvature:-0.003,noise:0)
        let b = right.curve(speed:20,curvature:0.003,noise:0)
        energy += a.x*a.x
        if a.x != b.x || a.y != -b.y || straight.curve(speed:20,curvature:0,noise:0) != .zero {
            Issue.record("Incorrect curve pan"); return
        }
    }
    #expect(energy > 0)
    var voice = RunningVoice()
    for i in 0...50 {
        frame.position = 130 + Double(i)*0.5
        let inc = voice.block(frame,frames:960)
        for _ in 0..<960 { _ = voice.sample(frame,increment:inc) }
    }
    #expect(voice.commuter.frogs == 4)
    frame.position = 0
    _ = voice.block(frame,frames:960)
    #expect(voice.commuter.frogs == 0)
}

@Test func e235YokosukaSound() {
    let mix = RunningMix()
    var voice = RunningVoice()
    for i in 0...50 {
        mix.set(meters:260+Double(i)*0.5,speed:25,step:0,series:1,rain:false,
                branch:true,curvature:0.0025)
        let frame = mix.read()
        #expect(frame.curvature == 0.0025 && frame.branch && frame.speed == 25)
        let increment = voice.block(frame,frames:960)
        for _ in 0..<960 { _ = voice.sample(frame,increment:increment) }
    }
    #expect(voice.commuter.frogs == 4 && voice.events == 4)
    #expect(voice.commuter.yokosukaStock)
    mix.set(meters:0,speed:0,step:0,series:0,rain:false)
    _ = voice.block(mix.read(),frames:800)
    #expect(!voice.commuter.yokosukaStock && voice.commuter.frogs == 0)
}

@Test func steadyCoastingNoiseIsBandLimited() {
    // Isolate continuous wheel and wind noise between impacts, away from stations.
    for series in 0...2 {
        var voice = RunningVoice()
        let frame = RunningFrame(position:3200,speed:28,step:0,series:series,rain:false,enabled:true)
        let increment = voice.block(frame,frames:48000)
        var previous = SIMD2<Float>.zero
        var energy = SIMD2<Float>.zero
        var difference = SIMD2<Float>.zero
        for i in 0..<48000 {
            _ = voice.sample(frame,increment:increment)
            let pair = voice.stereo
            if i >= 4800 {
                let delta = pair - previous
                energy += pair * pair
                difference += delta * delta
            }
            previous = pair
        }
        for c in 0...1 {
            #expect(energy[c] > 1)
            #expect(difference[c] < 0.04 * energy[c])
        }
    }
}

@Test func suburbanDriveAndTurnout() {
    #expect(CommuterAudio.carrierHz(series:2,hz:2) == 1050)
    #expect(CommuterAudio.carrierHz(series:2,hz:25) == 1050)
    #expect(CommuterAudio.carrierHz(series:2,hz:50) == 810)
    #expect(CommuterAudio.carrierHz(series:0,hz:41) == 1760)
    #expect(CommuterAudio.carrierHz(series:1,hz:60) == 1200)
    let mix = RunningMix()
    var voice = RunningVoice()
    for tick in 0...50 {
        mix.set(meters:130+Double(tick)*0.5,speed:25,step:5,series:2,rain:false,curvature:-0.002)
        let frame = mix.read()
        #expect(frame.speed == 25 && frame.curvature == -0.002)
        let inc = voice.block(frame,frames:960)
        for _ in 0..<960 { _ = voice.sample(frame,increment:inc) }
    }
    #expect(voice.commuter.series == 2 && voice.commuter.frogs == 4)
}

@Test func brakingContoursAndStop() {
    #expect(CommuterAudio.brakingCarrier(series:2,kmh:34) == 700)
    #expect(CommuterAudio.brakingCarrier(series:2,kmh:12) == 1050)
    #expect(CommuterAudio.brakingCarrier(series:0,kmh:14) == 1000)
    #expect(CommuterAudio.brakingCarrier(series:0,kmh:3) < 500)
    #expect(CommuterAudio.brakingCarrier(series:1,kmh:30) == 1200)
    for series in 0...2 {
        var voice = RunningVoice()
        let frame = RunningFrame(position:3000,speed:0,step:-4,series:series,rain:false,effort:-0.55,enabled:true)
        let inc = voice.block(frame,frames:800)
        var peak:Float = 0
        for _ in 0..<24000 { peak = max(peak,abs(voice.sample(frame,increment:inc))) }
        #expect(peak < 0.01)
    }
}

@Test func crossingReboundAndDecay() {
    for series in 0...2 {
        var joint = CommuterAudio(series:series)
        var crossing = CommuterAudio(series:series)
        joint.strike(at:100,strength:1,rear:false,frog:false)
        crossing.strike(at:132,strength:1,rear:false,frog:true,speed:15)
        var ordinary:Float = 0, turnout:Float = 0, tail:Float = 0
        for i in 0..<24000 {
            let a = joint.joints(noise:0), b = crossing.joints(noise:0)
            ordinary += a*a
            turnout += b*b
            if i >= 22000 { tail += b*b }
        }
        #expect(turnout > ordinary && tail < 0.001)
        #expect(crossing.frogs == 1 && joint.frogs == 0)
    }
}

@Test func tokaidoStationImpactsStayLocal() {
    func energy(_ position: Double, branch: Bool) -> Float {
        var voice = CommuterAudio(series:0,branch:branch)
        voice.strike(at:position,strength:1,rear:false,frog:true)
        var e:Float = 0
        for _ in 0..<12000 {
            let sample = voice.joints(noise:0)
            e += sample*sample
        }
        return e
    }
    let base = energy(2400,branch:false)
    for position in [132.0,4860,4880,5008] {
        #expect(energy(position,branch:false) > base)
        #expect(energy(position,branch:true) == base)
    }
    var voice = RunningVoice()
    var frame = RunningFrame(position:0,speed:0,step:0,series:0,rain:false)
    frame.branch = true
    _ = voice.block(frame,frames:800)
    #expect(voice.commuter.branch)
}

@Test func passingDistanceSpeedAndBogie() {
    func power(_ z:Float,_ gap:Float,_ speed:Float) -> Float {
        PassingField.power(along:z,lateral:gap,height:0,relativeSpeed:speed)
    }
    #expect(power(6.8,4,50) > power(0,4,50))
    #expect(power(6.8,4,50) == power(-6.8,-4,50))
    #expect(power(0,4,50) > power(0,8,50))
    #expect(power(0,4,50) > 20*power(0,4,2))
    #expect(power(60,4,50) == 0)
    #expect(power(0,45,50) == 0)
}

@Test func passingAtStandstillAndRelease() {
    var voice = RunningVoice()
    var frame = RunningFrame(position:0,speed:0,step:0,series:0,rain:false,enabled:true)
    frame.passing = SIMD2(0,1)
    var power = SIMD2<Float>.zero
    for block in 0..<150 {
        if block == 45 { frame.passing = .zero }
        let inc = voice.block(frame,frames:800)
        for _ in 0..<800 {
            _ = voice.sample(frame,increment:inc)
            if block < 45 { power += voice.stereo*voice.stereo }
        }
    }
    #expect(power.y > power.x*2)
    #expect(voice.stereo.x == voice.stereo.y)
}

@Test func slidingDoorsAndLongRouteAudio() {
    let mix = RunningMix()
    mix.set(meters:46145,speed:0,step:0,series:0,rain:false)
    #expect(mix.read().position == 46145)
    for opening in [true,false] {
        var voice = DoorVoice()
        voice.start(open: opening)
        var peak: Float = 0
        for _ in 0..<DoorVoice.sampleCount { peak = max(peak,abs(voice.sample())) }
        #expect(peak > 0.04 && peak < 0.5)
        #expect(voice.sample() == 0)
    }
}

@Test func scheduledTrafficDwellsBothWays() {
    let schedule = TrafficSchedule(stops:[1000])
    for v in [20.0,-20.0] {
        let a = schedule.motion(time:70,start:0,period:2000,speed:v)
        let b = schedule.motion(time:80,start:0,period:2000,speed:v)
        #expect(a.velocity == 0 && b.velocity == 0)
        #expect(a.position == 1000 && b.position == 1000)
        #expect(schedule.motion(time:90,start:0,period:2000,speed:v).velocity * v > 0)
    }
}

@Test func doorModelsAndChime() {
    for opening in [true, false] {
        var traces = Set<[Float]>()
        for model in DoorModel.allCases {
            var voice = DoorVoice()
            voice.start(open: opening, model: model)
            let samples = (0..<DoorVoice.sampleCount).map { _ in voice.sample() }
            traces.insert(Array(samples[57600..<58080]))
            #expect(samples.allSatisfy { abs($0) < 0.5 })
            #expect(samples.suffix(240).allSatisfy { $0 == 0 })
        }
        #expect(traces.count == 4)
    }
    // Count rising zero crossings after each attack, allowing for the first tone's tail.
    for cycle in 0...3 {
        for offset: Float in [0, 0.25] {
            let start = Float(cycle) + offset
            var previous: Float = 0
            var crossings = 0
            for i in 960..<5760 {
                let value = DoorVoice.chime(at: start + Float(i)/48000)
                if previous <= 0 && value > 0 { crossings += 1 }
                previous = value
            }
            let expected = cycle == 3 ? 0 : (offset == 0 ? 81 : 61)
            #expect(abs(crossings - expected) <= 1)
        }
    }
}

@Test func keihinDoorStops() {
    for opening in [true, false] {
        var voice = DoorVoice()
        voice.start(open: opening, model: .e2331000)
        let mechanical = (0..<DoorVoice.sampleCount).map { i in
            voice.sample() - DoorVoice.chime(at: Float(i) / 48000 - 0.22)
        }
        func energy(_ start: Int) -> Float {
            mechanical[start..<(start + 4800)].reduce(Float.zero) { $0 + $1 * $1 }
        }
        let stop = opening ? 125760 : 141120
        #expect(energy(48000) > 0.01)
        #expect(energy(stop) > 4 * energy(stop - 22080))
        #expect(energy(stop) > 4 * energy(stop + 9600))
        #expect(mechanical.suffix(4800).allSatisfy { $0 == 0 })
    }
}

@Test func suburbanDoorContactSequence() {
    for model in [DoorModel.e2333000, .e2311000, .e2351000] {
        var voice = DoorVoice()
        voice.start(open: false, model: model)
        let sound = (0..<DoorVoice.sampleCount).map { i in
            voice.sample() - DoorVoice.chime(at: Float(i) / 48000 - 0.22)
        }
        func energy(_ milliseconds: Int) -> Float {
            let start = milliseconds * 48
            return sound[start..<(start + 2880)].reduce(Float.zero) { $0 + $1 * $1 }
        }
        #expect(energy(900) > 0.005)
        switch model {
        case .e2333000:
            #expect(energy(2500) > energy(2350))
            #expect(energy(2640) > energy(2500))
        case .e2311000:
            #expect(energy(3000) > energy(3180))
            #expect(energy(3265) > energy(3000))
        case .e2351000:
            #expect(energy(2550) > energy(2705))
            #expect(energy(2705) > energy(3410))
            #expect(energy(3410) > 0.01)
        case .e2331000: break
        }
        #expect(sound.suffix(480).allSatisfy { $0 == 0 })
    }
}
