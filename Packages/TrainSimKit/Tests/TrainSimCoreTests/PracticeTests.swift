import Testing
@testable import TrainSimDrive

@Test func analyticalMotion() {
    let a = PracticeRun.integrate(speed: 0, acceleration: 1, duration: 10)
    #expect(a.speed == 10 && a.distance == 50)
    let b = PracticeRun.integrate(speed: 20, acceleration: 0, duration: 5)
    #expect(b.distance == 100)
    let c = PracticeRun.integrate(speed: 0.01, acceleration: -1, duration: PracticeRun.dt)
    #expect(c.speed == 0 && abs(c.distance - 0.00005) < 1e-9)
    #expect(PracticeRun.gravity(gradePermille: 10) == -PracticeRun.gravity(gradePermille: -10))
}

@Test func gradeAndCoasting() {
    var run = PracticeRun()
    run.select(-9)
    for _ in 0..<180 { run.advance(gradePermille: -10) }
    #expect(run.position == 0 && run.step == -8 && run.result == nil)
    run.select(6)
    for _ in 0..<600 { run.advance() }
    let peak = run.speed
    run.select(0)
    var uphill = run
    for _ in 0..<1200 {
        run.advance()
        uphill.advance(gradePermille: 10)
    }
    #expect(uphill.speed < run.speed && run.speed < peak)
    #expect(run.inputs.count == 3)
}

@Test func frameRateIndependence() {
    func trace(_ fps: Int) -> [[Double]] {
        var run = PracticeRun()
        var clock = FrameClock()
        var states = [[Double]]()
        for _ in 0..<(fps * 40) {
            for _ in 0..<(clock.consume(seconds: 1 / Double(fps)) ?? 0) {
                if run.tick == 0 { run.select(5) }
                if run.tick == 901 { run.select(0) }
                if run.tick == 1201 { run.select(-6) }
                run.advance()
                states.append([run.position, run.speed])
            }
        }
        return states
    }
    let states = trace(30)
    #expect(states.count == 2400)
    #expect(states == trace(60))
    var clock = FrameClock()
    #expect(clock.consume(seconds: 0.2) == nil)
}

@Test func arrivalAndOverrun() {
    var run = PracticeRun()
    run.select(5)
    for _ in 0..<24000 where run.remaining > 750 {
        if run.speed >= 26 && run.step > 0 { run.select(0) }
        if run.speed <= 23 && run.step == 0 { run.select(5) }
        run.advance()
    }
    #expect(run.position > 4500)
    var missed = run
    for _ in 0..<6000 { missed.advance() }
    #expect(missed.result == .missed)
    #expect(missed.arrivalTick == nil && missed.arrivalDelta == nil)
    let endTick = missed.tick
    missed.advance()
    #expect(missed.tick == endTick)

    run.select(0)
    for _ in 0..<3000 where run.remaining > run.speed * run.speed / 2.1 + 8 { run.advance() }
    run.select(-7)
    for _ in 0..<3000 where run.stoppedTicks < 119 { run.advance() }
    #expect(run.stoppedTicks == 119 && run.result == nil && run.arrivalTick == nil)
    run.advance()
    #expect(run.result == .arrived(error: run.position - PracticeRun.target))
    #expect(run.arrivalTick == run.tick - 120)
    #expect(run.arrivalDelta == SimulationClock.seconds(at:run.tick - 120) - 270)
}

@Test func profileRates() {
    for (profile, launch, braking) in [(TrainProfile.e231, 2.3, 4.2), (.e233, 2.3, 4.2), (.e235, 1.85, 4.5)] {
        var run = PracticeRun(profile: profile)
        run.select(5)
        for _ in 0..<900 { run.advance() }
        let initial = run.speed
        for _ in 0..<60 { run.advance() }
        #expect(abs((run.speed - initial) * 3.6 - launch) < 0.01)
        run.select(-8)
        for _ in 0..<180 { run.advance() }
        let before = run.speed
        for _ in 0..<60 { run.advance() }
        #expect(abs((before - run.speed) * 3.6 - braking) < 0.01)
        for notch in -8..<5 {
            #expect(profile.netRate(step: notch, speed: 10) < profile.netRate(step: notch + 1, speed: 10))
        }
    }
}

@Test func brakingDistanceAtMatchedSpeed() {
    func distance(_ profile: TrainProfile) -> Double {
        var run = PracticeRun(profile: profile)
        run.select(5)
        for _ in 0..<2000 where run.speed < 12 { run.advance() }
        let start = run.position
        run.select(-8)
        for _ in 0..<1200 { run.advance() }
        #expect(run.speed == 0)
        return run.position - start
    }
    #expect(distance(.e235) < distance(.e233))
    #expect(distance(.e231) == distance(.e233))
}

@Test func cabPressureResponse() {
    var run = PracticeRun()
    run.select(-8)
    for _ in 0..<120 { run.advance() }
    #expect(run.cylinderKPa > 390 && run.cylinderKPa <= 400)
    let low = run.reservoirKPa
    #expect(low < 850 && low >= 700)
    run.select(0)
    for _ in 0..<180 { run.advance() }
    #expect(run.cylinderKPa < 1)
    #expect(run.reservoirKPa > low && run.reservoirKPa <= 850)
    #expect(run.position == 0)
}

@Test func formationLayoutsAndLights() {
    for profile in TrainProfile.allCases {
        for choice in Formation.allCases {
            let cars = choice.cars(profile)
            let mainCount = profile == .e235 ? 11 : 10
            let expected = choice == .combined ? 15 : choice == .main ? mainCount : 15-mainCount
            #expect(cars.count == expected)
            #expect(Set(cars.map(\.number)).count == expected)
            #expect(cars.filter(\.doubleDeck).map(\.number) == (choice == .auxiliary ? [] : ["4","5"]))
            for car in cars {
                #expect(Formation.indication(car, step: 2, acceleration: 0.3, speed: 5) == (car.motor ? .power : .off))
                #expect(Formation.indication(car, step: -3, acceleration: -0.5, speed: 5) == (car.motor ? .brake : .off))
                #expect(Formation.indication(car, step: 0, acceleration: -0.01, speed: 5) == .off)
                #expect(Formation.indication(car, step: -3, acceleration: -0.5, speed: 0) == .off)
            }
        }
    }
    #expect(Formation.combined.cars(.e235).filter(\.motor).map(\.number) == ["増2","増3","2","3","6","7","9","10"])
    #expect(Formation.combined.cars(.e233).filter(\.motor).map(\.number) == ["2","3","6","7","8","9","12","13"])
    #expect(Formation.combined.cars(.e231).filter(\.motor).map(\.number) == ["2","3","8","9","12","13"])
}

@Test func formationSamplesGradeAndUnsignedCurvature() {
    var samples = [SIMD4<Float>](repeating: .zero, count: 200)
    samples[60] = SIMD4(0,0.004,0,0.002)
    samples[61] = SIMD4(0,0.006,0,0.002)
    samples[40] = SIMD4(0,-0.001,0,-0.002)
    samples[41] = samples[40]
    let pair = PracticeRun.routeLoad(samples, front:20.5, cars:2)
    #expect(abs(pair.grade - 2) < 0.0001)
    #expect(abs(pair.curve - 9.80665*0.0012) < 0.000001)
    let long = PracticeRun.routeLoad(samples, front:20.5, cars:15)
    #expect(abs(long.grade*15 - pair.grade*2) < 0.0001)
}

@Test func routeResistanceAffectsPowerCoastingAndBraking() {
    let route = [SIMD4<Float>](repeating: SIMD4(0,0.003,0,-0.002), count: 1200)
    var level = PracticeRun()
    level.select(5)
    for _ in 0..<1200 { level.advance() }
    for step in [5,0,-5] {
        var reference = level
        reference.select(step)
        var loaded = reference
        loaded.advance(route:route,cars:5)
        reference.advance()
        #expect(abs(reference.acceleration-loaded.acceleration - PracticeRun.gravity(gradePermille:3) - 9.80665*0.0012) < 0.000001)
    }
}

@Test func departureBackdatedAfterHalfMetre() {
    var run = PracticeRun()
    run.select(5)
    while run.speed < 0.1 / 3.6 && run.tick < 120 { run.advance() }
    let start = run.tick
    #expect(run.departureTick == nil)
    while run.position < 0.5 && run.tick < 300 { run.advance() }
    #expect(run.departureConfirmed && run.departureTick == start)
    run.select(-8)
    for _ in 0..<300 { run.advance() }
    #expect(run.departureTick == start && run.arrivalTick == nil)
}

@Test func yokosukaScheduleExcludesConfirmation() {
    var run = PracticeRun(line:.yokosuka,stop:10)
    for _ in 0..<120 { run.advance() }
    #expect(run.arrivalTick == 0 && run.arrivalDelta == -300)
}

@Test func allFormationsFitBothPlatforms() {
    for profile in TrainProfile.allCases {
        for formation in Formation.allCases {
            let cars = formation.cars(profile).count
            let length = PracticeRun.formationLength(profile: profile, cars: cars)
            let zone = PracticeRun(profile: profile).arrivalRange(cars: cars)
            #expect(length <= 316)
            #expect(zone.contains(0))
            #expect(5350 - zone.upperBound - length >= 5047.5)
            #expect(5350 - zone.lowerBound <= 5358.5)
            if cars == 15 { #expect(!zone.contains(4)) }
        }
    }
}

@Test func formationPowerAndBlending() {
    for profile in TrainProfile.allCases {
        for formation in Formation.allCases {
            let cars = formation.cars(profile)
            let kw = cars.filter(\.motor).count * 4 * profile.motorKW
            #expect(profile.powerPerCar(cars.count) == Double(kw) / Double(cars.count))
            var run = PracticeRun(profile: profile)
            run.select(5)
            for _ in 0..<3600 { run.advance(cars: cars.count) }
            #expect(run.speed * 3.6 > 85 && run.speed * 3.6 <= 120)
            run.select(-8)
            for _ in 0..<120 { run.advance(cars: cars.count) }
            #expect(run.cylinderKPa > 0 && run.cylinderKPa < 300)
            for _ in 0..<2400 { run.advance(cars: cars.count) }
            #expect(run.speed == 0 && run.cylinderKPa > 390)
        }
    }
    #expect(TrainProfile.e233.netRate(step: 5, speed: 25) > TrainProfile.e231.netRate(step: 5, speed: 25))
}
