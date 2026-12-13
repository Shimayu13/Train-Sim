import Testing
import TrainSimViewModel3D

@Test func driverSitsLeftOfTrack() {
    let eye = CabEye()
    let start = eye.position(frontMeters: 0)
    let end = eye.position(frontMeters: 1000)
    #expect(start.x == -0.65)
    #expect(start.x == end.x && start.y == end.y)
    #expect(end.z - start.z == 1000)
    #expect(CabEye(lateralMeters: 0).position(frontMeters: 1000).x == 0)
}
