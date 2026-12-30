import Foundation
import Testing
import TrainSimCore
@testable import TrainSimDrive
import TrainSimLink

@Test func yokohamaLampSlots() {
    for line in PracticeLine.ofunaLines {
        let sites = line == .tokaido ? YokohamaSignals.tokaido : YokohamaSignals.yokosuka
        let offset = line == .tokaido ? 32 : 48
        #expect(sites.count == (line == .tokaido ? 16 : 21))
        for i in sites.indices {
            let lights = SignalAspect.corridorLights(0x80000000 | (1 << i), line: line)
            #expect(lights[offset+i] == SignalAspect.stop.bit)
            if i > 0 {
                let expected: SignalAspect = sites[i-1].lamps == 5 ? .restricted : .caution
                #expect(lights[offset+i-1] == expected.bit)
                #expect(sites[i].metres > sites[i-1].metres)
            }
            #expect(lights[line == .tokaido ? 48 : 32] == SignalAspect.clear.bit)
        }
        var p = BlockProtection(line: line, stop: 5350, following: false, stationHold: true, extended: true, origin: 5350)
        #expect(p.limit == (line == .tokaido ? 110 : 120))
        p.update(front: sites.last!.metres-15, length: 300, seconds: 700, kmh: 40)
        #expect(p.aspect == .stop && p.braking && p.received?.speed == 0)
        #expect(SignalAspect.corridorLights(p.displayState, line: line)[offset+sites.count-1] == SignalAspect.stop.bit)
    }
}

@Test func driveViaTotsuka() throws {
    let base = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent()
        .appendingPathComponent("Sources/TrainSimGraphics/Resources")
    let data = try Data(contentsOf: base.appendingPathComponent("Yokohama.m3pack"), options: .mappedIfSafe)
    let n = data.withUnsafeBytes { Int($0.loadUnaligned(fromByteOffset: 4, as: UInt32.self)) }
    try #require((17500...20000).contains(n) && data.count >= 16 + 32*n)
    let main = data.withUnsafeBytes { raw in
        (0..<n).map { raw.loadUnaligned(fromByteOffset: 16+16*(n+$0), as: SIMD4<Float>.self) }
    }
    let branch = try BranchPath(data: Data(contentsOf: base.appendingPathComponent("YokohamaUp.bin")))
    for line in PracticeLine.ofunaLines {
        var r = PracticeRun(profile: line == .tokaido ? .e233 : .e235, line: line, journey: .through)
        var stations = [r.destination]
        for _ in 0..<140000 {
            if r.result != nil { break }
            let v = r.speed
            if r.remaining < 4 || r.remaining < 5 + v*v/1.8 { r.select(-8) }
            else if v < 22 { r.select(5) }
            else { r.select(0) }
            r.advance(route: line == .tokaido ? main : branch.profiles, cars: line == .tokaido ? 10 : 11)
            if r.destination != stations.last {
                stations.append(r.destination)
                #expect(r.speed < 0.1)
            }
        }
        #expect(stations == (line == .tokaido ? ["戸塚","横浜"] : ["戸塚","東戸塚","保土ケ谷","横浜"]))
        guard case .arrived = r.result else {
            Issue.record("Failed at \(r.position), remaining \(r.remaining)")
            continue
        }
        #expect(r.protection.count > 40)
    }
}

@Test func followingFromIntermediateStations() {
    for trip in [PracticeRun.Journey.east, .hodogaya] {
        let run = PracticeRun(profile: .e235, line: .yokosuka, following: true, journey: trip)
        let signals = YokohamaSignals.yokosuka
        #expect(signals.indices.contains { i in
            signals[i].metres > run.position && run.protection.occupied & (1 << i) != 0
        })
    }
}

@Test func downRoadContinuityAndTunnelSignals() throws {
    let url = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent()
        .appendingPathComponent("Sources/TrainSimGraphics/Resources/DownRoads.bin")
    let data = try Data(contentsOf: url)
    try data.withUnsafeBytes { raw in
        var offset = 0
        for _ in 0..<2 {
            try #require(offset+4 <= raw.count)
            let count = Int(raw.loadUnaligned(fromByteOffset: offset, as: UInt32.self))
            offset += 4
            try #require(count > 12000 && offset+12*count <= raw.count)
            var last: SIMD3<Float>?
            for _ in 0..<count {
                let p = SIMD3<Float>(raw.loadUnaligned(fromByteOffset: offset, as: Float.self),
                                     raw.loadUnaligned(fromByteOffset: offset+4, as: Float.self),
                                     raw.loadUnaligned(fromByteOffset: offset+8, as: Float.self))
                if let last {
                    let delta = p-last
                    try #require((0.98...1.02).contains((delta*delta).sum()))
                }
                last = p
                offset += 12
            }
        }
        #expect(offset == raw.count)
    }
    #expect(!YokohamaSignals.yokosuka.contains { (10247...11228).contains($0.metres) })
}

@Test func kawasakiExtension() throws {
    let base = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent()
        .appendingPathComponent("Sources/TrainSimGraphics/Resources")
    let data = try Data(contentsOf: base.appendingPathComponent("Kawasaki.m3pack"), options: .mappedIfSafe)
    let old = try Data(contentsOf: base.appendingPathComponent("Yokohama.m3pack"), options: .mappedIfSafe)
    let main: [SIMD4<Float>] = old.withUnsafeBytes { raw in
        (0..<17592).map { raw.loadUnaligned(fromByteOffset:16+16*(17592+$0),as:SIMD4<Float>.self) }
    }
    let north: [SIMD4<Float>] = data.withUnsafeBytes { raw in
        (0..<28701).map { raw.loadUnaligned(fromByteOffset:32+32*$0,as:SIMD4<Float>.self) }
    }
    #expect(main.last!.x == north[0].x)
    let route = main + north.dropFirst()
    for trip in [PracticeRun.Journey.kawasaki, .toKawasaki, .shinagawa, .toShinagawa, .tokyo, .toTokyo] {
        var run = PracticeRun(journey:trip)
        var stops = [run.destination]
        for _ in 0..<400000 {
            if run.result != nil { break }
            let v = run.speed
            run.select(run.remaining < 0.5 + v*v/1.8 ? -8 : v < 22 ? 5 : 0)
            run.advance(route:route, cars:run.origin > 0 ? 15 : 10)
            if stops.last != run.destination { stops.append(run.destination) }
        }
        var expected = run.origin == 0 ? ["戸塚","横浜","川崎"] : trip == .kawasaki ? ["川崎"] : []
        if trip.includesShinagawa && trip != .tokyo { expected.append("品川") }
        if trip.includesTokyo { expected += ["新橋","東京"] }
        #expect(stops == expected)
        if trip.includesTokyo {
            #expect(!run.platformLeft)
            #expect(run.protection.next == "東京1出発")
        } else if trip.includesShinagawa {
            #expect(run.platformLeft)
            #expect(run.protection.next == "品川1出発")
        }
        guard case .arrived = run.result else {
            Issue.record("Failed at \(run.position), remaining \(run.remaining)")
            continue
        }
    }
    for i in 16...26 {
        let lamps = SignalAspect.corridorLights(0x88000000 | (1 << i), line:.tokaido)
        #expect(lamps[64+i] == SignalAspect.stop.bit)
        #expect(lamps[48] == SignalAspect.clear.bit)
    }
}


@Test func shinagawaSignalSection() {
    var p = BlockProtection(line:.tokaido, stop:5350, following:false, stationHold:true,
                            extended:true, origin:27794, kawasaki:true)
    #expect(p.next == "川崎1出発")
    p.update(front:39450,length:301,seconds:540,kmh:40)
    #expect(p.braking && p.aspect == .stop && p.limit == 110)
    let lights = SignalAspect.corridorLights(p.displayState,line:.tokaido)
    #expect(lights[102] == SignalAspect.stop.bit)
    #expect(lights[48] == SignalAspect.clear.bit)
}

@Test func tokyoSignalSection() {
    var p = BlockProtection(line:.tokaido, stop:5350, following:false, stationHold:true,
                            extended:true, origin:39438, kawasaki:true)
    #expect(p.next == "品川1出発")
    p.update(front:46165,length:301,seconds:490,kmh:40)
    #expect(p.braking && p.aspect == .stop)
    let lights = SignalAspect.corridorLights(p.displayState,line:.tokaido)
    #expect(lights[112] == SignalAspect.stop.bit)
    #expect(lights[48] == SignalAspect.clear.bit)
}

@Test func yokosukaTokyoOrigins() {
    let legs: [PracticeRun.Journey] = [.joYokohama,.joShinKawasaki,.joKosugi,.joNishiOi,.joShinagawa,.joShimbashi]
    let metres: [Double] = [17598,29740,32395,38846,42474,47211,49133]
    for (index,leg) in legs.enumerated() {
        let run = PracticeRun(line:.yokosuka, journey:leg)
        #expect(run.origin == metres[index])
        #expect(run.stop == metres[index+1])
        #expect(run.platformLeft == (leg == .joKosugi))
        #expect(run.protection.next != "区間外")
        #expect(run.protection.limit == 120)
    }
    let through = PracticeRun(line:.yokosuka, journey:.joThrough)
    #expect(through.origin == 0 && through.destination == "戸塚")
    #expect(through.goalSeconds == 2700)
}

@Test func yokosukaTokyoProtection() {
    for (origin,target,slot) in [(17598.0,38876.0,70),(38846,49163,124)] {
        var p = BlockProtection(line:.yokosuka, stop:5350, following:false,
                                stationHold:true, extended:true, origin:origin)
        p.update(front:target-15,length:301,seconds:600,kmh:40)
        #expect(p.braking && p.aspect == .stop)
        let lights = SignalAspect.corridorLights(p.displayState,line:.yokosuka)
        #expect(lights[slot] == SignalAspect.stop.bit)
    }
}

@Test func driveYokosukaTokyo() throws {
    let base = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent()
        .appendingPathComponent("Sources/TrainSimGraphics/Resources")
    let old = try BranchPath(data: Data(contentsOf: base.appendingPathComponent("YokohamaUp.bin")))
    let data = try Data(contentsOf: base.appendingPathComponent("YokosukaTokyo.m3pack"), options: .mappedIfSafe)
    let north: [SIMD4<Float>] = data.withUnsafeBytes { raw in
        let count = Int(raw.loadUnaligned(fromByteOffset:4,as:UInt32.self))
        return (0..<count).map { raw.loadUnaligned(fromByteOffset:32+32*$0,as:SIMD4<Float>.self) }
    }
    #expect(old.profiles.last == north.first)
    let route = old.profiles + north.dropFirst()
    var run = PracticeRun(profile:.e235,line:.yokosuka,stop:old.stop,journey:.joThrough)
    var stations = [run.destination]
    for _ in 0..<450000 {
        if run.result != nil { break }
        let v = run.speed
        run.select(run.remaining < 0.5 + v*v/1.8 ? -8 : v < 22 ? 5 : 0)
        run.advance(route:route,cars:15)
        if stations.last != run.destination { stations.append(run.destination) }
    }
    #expect(stations == ["戸塚","東戸塚","保土ケ谷","横浜","新川崎","武蔵小杉","西大井","品川","新橋","東京"])
    guard case .arrived = run.result else {
        Issue.record("Stopped at \(run.position), destination \(run.destination)")
        return
    }
    #expect(run.protection.next == "東京出発")
}
