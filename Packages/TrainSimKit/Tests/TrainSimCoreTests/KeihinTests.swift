import Foundation
import Testing
import TrainSimCore
import TrainSimDrive

@Test func ratedSpeedOnLevelTrack() {
    for profile in TrainProfile.suburban {
        for cars in [profile.mainCars, 15] {
            var run = PracticeRun(profile: profile, stop: 12000)
            run.select(5)
            for _ in 0..<12000 { run.advance(cars: cars) }
            let kmh = run.speed * 3.6
            #expect(abs(kmh - 120) < 0.001, "\(profile) \(cars) cars: \(kmh)")
            #expect(!run.protection.braking)
        }
    }
}

@Test func keihinAllStopsAndDoors() throws {
    let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent()
    let data = try Data(contentsOf: root.appendingPathComponent("Sources/TrainSimGraphics/Resources/KeihinUp.bin"))
    let path = try BranchPath(keihin: data)
    var run = PracticeRun(line: .keihin)
    var stops = [String]()
    for _ in 0..<240000 {
        if run.doorsOpen {
            let name = run.destination
            stops.append(name)
            #expect(run.platformLeft == (name == "品川"))
            if run.result != nil { break }
            #expect(run.doorSeconds == 15)
            let position = run.position
            run.select(5)
            #expect(run.step <= 0)
            for _ in 0..<(15 * SimulationClock.ticksPerSecond) {
                run.advance(route: path.profiles, cars: 10)
            }
            #expect(!run.doorsOpen && run.destination != name)
            #expect(run.position == position && run.speed == 0)
        }
        if run.result != nil { break }
        let v = run.speed
        run.select(run.remaining < 0.5 + v*v/1.8 ? -8 : v < 20 ? 5 : 0)
        run.advance(route: path.profiles, cars: 10)
    }
    #expect(stops == PracticeRun.keihinStops.dropFirst().map(\.name))
    #expect(run.doorsOpen && run.destination == "東京")
}

@Test func commuterCabAndStationProtection() {
    var run = PracticeRun(line: .keihin)
    #expect(run.profile == .e2331000)
    let cars = Formation.main.cars(run.profile)
    #expect(cars.count == 10 && cars.filter(\.motor).count == 6)
    #expect(cars.filter(\.doubleDeck).isEmpty)
    run.select(5)
    for _ in 0..<300 { run.advance() }
    #expect(abs(run.acceleration*3.6 - 2.5) < 0.01)
    var warned = false, applied = false
    for _ in 0..<12000 {
        run.advance()
        if run.protection.warning && !run.protection.braking { warned = true }
        if run.protection.braking { applied = true }
        if run.doorsOpen || run.result != nil { break }
    }
    #expect(warned && applied)
    #expect(run.doorsOpen && run.destination == "東神奈川")
}

@Test func digitalAuthorityAndEmergency() {
    var run = PracticeRun(line: .keihin, following: true)
    let initial = run.protection.atc.target
    #expect(initial < run.stop && run.protection.atc.reason == "先行列車")
    for _ in 0..<5400 { run.advance() }
    #expect(run.protection.atc.target > initial)
    run.select(5)
    for _ in 0..<600 { run.advance() }
    run.specialActive = true
    for _ in 0..<600 { run.advance() }
    #expect(run.speed == 0 && run.effectiveStep == -8)
    #expect(!run.doorsOpen)
}

@Test func temporaryRouteHold() {
    var r = PracticeRun(line: .keihin, stationHold: true)
    #expect(r.profile.serviceRate == 5)
    r.select(5)
    for _ in 0..<6900 { r.advance() }
    #expect(r.remaining > 115 && r.speed == 0 && !r.doorsOpen)
    r.select(-8)
    for _ in 0..<360 { r.advance() }
    #expect(r.protection.atc.target > r.stop && !r.protection.braking)
}
