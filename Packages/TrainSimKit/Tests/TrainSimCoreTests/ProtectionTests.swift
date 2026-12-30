import Testing
import TrainSimCore
@testable import TrainSimDrive
@testable import TrainSimLink

@Test func blockBoundaries() {
    for line in PracticeLine.ofunaLines {
        var p = BlockProtection(line: line, stop: 5350, following: true)
        let red = p.sites[4]
        #expect(red < 2831 && red > 2540)
        #expect(p.blocks(front: red+299, length: 300) == 24 << p.shift)
        #expect(p.blocks(front: red+300, length: 300) == 16 << p.shift)
        p.update(front: 1450, length: 300, seconds: 90, kmh: 115)
        #expect(p.aspect == .caution && p.braking)
        p.update(front: 2600, length: 300, seconds: 110, kmh: 10)
        #expect(p.aspect == .stop)
        p.update(front: 5350, length: 300, seconds: 400, kmh: 115)
        #expect(p.limit == (line == .tokaido ? 110 : 120))
        #expect(p.braking == (line == .tokaido))
    }
}

@Test func forcedStopAndRelease() {
    for line in PracticeLine.ofunaLines {
        var run = PracticeRun(profile: line == .tokaido ? .e233 : .e235, line: line, following: true)
        run.select(5)
        for _ in 0..<(260*SimulationClock.ticksPerSecond) { run.advance(gradePermille: -10, cars: 15) }
        #expect(run.position < run.protection.sites[4] && run.position > 2600)
        #expect(run.speed == 0 && run.effectiveStep == -8 && run.step == 5)
        #expect(run.protection.requiresReset)
        run.select(-8)
        let early = run.resetATS()
        #expect(!early)
        run.select(5)
        for _ in 0..<(25*SimulationClock.ticksPerSecond) { run.advance(cars: 15) }
        let powered = run.resetATS()
        #expect(run.speed == 0 && !powered)
        run.select(-8)
        let restored = run.resetATS()
        #expect(restored)
        run.select(5)
        for _ in 0..<(25*SimulationClock.ticksPerSecond) { run.advance(cars: 15) }
        #expect(run.position > 2765 && run.speed > 0)
    }
}

@Test func windowBlocks() {
    let sample = WindowSample(time: 1, meters: 1, lateral: 0, aspect: 1, epoch: 0, occupied: 0x100010)
    #expect(WindowSample(packet: sample.packet(1))?.occupied == sample.occupied)
}

@Test func fiveAspectsAndRepeaters() {
    let occupied: UInt32 = 1 << 9
    let expected: [SignalAspect] = [.clear,.reduced,.caution,.restricted,.stop]
    for (i,aspect) in expected.enumerated() {
        #expect(SignalAspect.at(5+i, occupied: occupied) == aspect)
        #expect(SignalAspect.lights(occupied)[5+i] == aspect.bit)
    }
    #expect(SignalAspect.at(23, occupied: 1 << 24) == .caution)
    #expect(SignalAspect.at(3, occupied: 1 << 5) == .clear)
}

@Test func pointTransmissionAndRelease() {
    var p = BlockProtection(line: .tokaido, stop: 5350, following: true)
    p.update(front: 2161, length: 200, seconds: 90, kmh: 90)
    #expect(p.received?.target == 2760 && p.received?.speed == 0)
    let count = p.count
    p.update(front: 2170, length: 200, seconds: 240, kmh: 90)
    #expect(p.count == count && p.pattern < 120)
    p.update(front: 2581, length: 200, seconds: 410, kmh: 80)
    #expect(p.received?.target == 2760 && p.received?.speed == 120)
    // The caution at the relocated third block applies until passing block two.
    #expect(p.pattern == 45)
    p.update(front: 2761, length: 200, seconds: 420, kmh: 45)
    #expect(p.pattern == 120)
    p.update(front: 4751, length: 200, seconds: 440, kmh: 90)
    #expect(p.received?.speed == 110)
}

@Test func flasherCycle() {
    var p = BlockProtection(line: .tokaido, stop: 5350, following: false)
    for i in 0..<10 {
        p.update(front: 3650, length: 200, seconds: Double(i)/5, kmh: 60, specialActive: true)
        #expect(SignalAspect.lights(p.displayState)[31] == UInt8(i%5+1))
        #expect(!p.braking && p.aspect == .clear)
    }
}
