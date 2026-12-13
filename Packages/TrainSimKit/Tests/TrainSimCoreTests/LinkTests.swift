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
    phone.join(try #require(PairingQR.decode(PairingQR.encode(mac.code))))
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

import CoreImage.CIFilterBuiltins

@Test func pairingImage() throws {
    let key = "ABCDEFGH23456789"
    let filter = CIFilter.qrCodeGenerator()
    filter.message = Data(PairingQR.encode(key).utf8)
    filter.correctionLevel = "M"
    let qr = try #require(filter.outputImage).transformed(by: .init(scaleX: 8,y: 8))
    let image = qr.composited(over: CIImage(color:.white).cropped(to:qr.extent.insetBy(dx:-32,dy:-32)))
    let detector = try #require(CIDetector(ofType:CIDetectorTypeQRCode,context:nil,options:nil))
    let feature = try #require(detector.features(in:image).first as? CIQRCodeFeature)
    #expect(PairingQR.decode(feature.messageString ?? "") == key)
    #expect(PairingQR.decode(key) == nil)
    #expect(PairingQR.decode(PairingQR.encode(key+"X")) == nil)
    #expect(PairingQR.decode(PairingQR.encode("0000000000000000")) == nil)
}

@Test func handleDetents() {
    for n in -8...5 { #expect(HandleInput.target(position:Double(n),previous:0) == n) }
    #expect(HandleInput.target(position:-20,previous:0) == -8)
    #expect(HandleInput.target(position:20,previous:0) == 5)
    #expect(HandleInput.target(position:0.75,previous:0) == 0)
    #expect(HandleInput.target(position:0.75,previous:1) == 1)
    #expect(HandleInput.target(position:-0.7,previous:-1) == 0)
    #expect(HandleInput.next(confirmed:5,target:-8) == 0)
    #expect(HandleInput.next(confirmed:-8,target:5) == 0)
    #expect(HandleInput.next(confirmed:0,target:5) == 5)
}
