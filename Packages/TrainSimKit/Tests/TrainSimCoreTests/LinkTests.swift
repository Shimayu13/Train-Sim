import Foundation
import Testing
import TrainSimLink

@Test(.enabled(if: ProcessInfo.processInfo.environment["TRAINSIM_LAN_TEST"] == "1"))
@MainActor func pairedCab() async throws {
    let mac = CabLink(), phone = CabLink()
    defer { mac.close(); phone.close() }
    var stopped = false
    mac.listen()
    mac.apply = { $0 }
    mac.onLoss = { stopped = true }
    phone.join(mac.code)
    func wait(_ condition: () -> Bool) async throws {
        for _ in 0..<100 {
            if condition() { return }
            try await Task.sleep(for:.milliseconds(100))
        }
        print(mac.phase, phone.phase, mac.message, phone.message)
        try #require(condition())
    }
    try await wait { mac.phase == .approval }
    phone.request(2)
    #expect(!phone.pending)
    mac.approve()
    try await wait { phone.phase == .driving }
    try await Task.sleep(for:.milliseconds(1300))
    for n in [1,5,0,-8] {
        phone.request(n)
        try await wait { phone.step == n && mac.step == n && !phone.pending }
    }
    #expect(phone.receipts == 4)
    phone.close()
    try await wait { stopped }
    #expect(mac.phase == .idle)
}
