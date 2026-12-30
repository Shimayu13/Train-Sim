import Foundation
import Testing
import TrainSimCore
import TrainSimDrive
@testable import TrainSimLink

private func pathData() throws -> Data {
    let kit = URL(fileURLWithPath:#filePath).deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent()
    return try Data(contentsOf:kit.appendingPathComponent("Sources/TrainSimGraphics/Resources/YokosukaUp.bin"))
}

@Test func yokosukaRouteAndStops() throws {
    let data = try pathData()
    let path = try BranchPath(data:data)
    #expect(throws: CocoaError.self) { try BranchPath(data:data.dropLast()) }
    #expect(path.profiles[1950].x > 9)
    #expect(path.profiles[1650].y > 0.02)
    #expect(path.profiles[2350].y < -0.02)
    for cars in [11,15] {
        var run = PracticeRun(profile:.e235,line:.yokosuka,stop:path.stop)
        run.select(5)
        for _ in 0..<40000 where run.remaining > 500 {
            if run.speed > 25 { run.select(0) }
            if run.speed < 22 { run.select(5) }
            run.advance(route:path.profiles,cars:cars)
        }
        #expect(run.remaining <= 500)
        var missed = run
        missed.select(5)
        for _ in 0..<5000 { missed.advance(route:path.profiles,cars:cars) }
        #expect(missed.result == .missed)
        run.select(0)
        for _ in 0..<4000 where run.remaining > run.speed*run.speed/2.5 + run.speed*0.32 {
            run.advance(route:path.profiles,cars:cars)
        }
        run.select(-8)
        for _ in 0..<4000 { run.advance(route:path.profiles,cars:cars) }
        #expect(run.result == .arrived(error:run.position-path.stop))
    }
}

@Test func switchLineWithoutChangingStyle() throws {
    var buffer = WindowBuffer()
    for (index,line) in PracticeLine.allCases.enumerated() {
        let sample = WindowSample(time:1 + Double(index)*0.03,meters:line == .tokaido ? 300 : 0,
                                  lateral:-0.65,aspect:2,epoch:0,style:.e235,lighting:63,line:line)
        let decoded = try #require(WindowSample(packet:sample.packet(5)))
        #expect(decoded.style == .e235 && decoded.line == line && decoded.lighting == 63)
        buffer.append(decoded)
    }
    #expect(buffer.samples.count == 1)
    #expect(buffer.display(at:1.12)?.line == .keihin)
}
