import Foundation
import Testing
import TrainSimCore
import TrainSimDrive

@Test func recordingRoundTrip() throws {
    let samples = [
        RunSample(tick: 0, notch: .neutral, positionMeters: 0, speedMetersPerSecond: 0),
        RunSample(tick: 60, notch: .power(1), positionMeters: 0.5,
                  speedMetersPerSecond: 1, frameSeconds: 1.0 / 60)
    ]
    let data = try JSONEncoder().encode(samples)
    let decoded = try JSONDecoder().decode([RunSample].self, from: data)
    #expect(decoded == samples)
    #expect(SimulationClock.seconds(at: decoded[1].tick) == 1)
}

@Test func notchLabels() {
    #expect(RunSample.Notch.neutral.label == "N")
    #expect(RunSample.Notch.power(2).label == "P2")
    #expect(RunSample.Notch.brake(3).label == "B3")
}
