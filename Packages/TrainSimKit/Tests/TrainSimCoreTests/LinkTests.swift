import Foundation
import Testing
@testable import TrainSimLink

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
    mac.synchronizeHandle(step:-8,held:true)
    try await wait { phone.inputHeld }
    phone.request(5)
    #expect(!phone.pending)
    try await Task.sleep(for:.milliseconds(1200))
    #expect(phone.phase == .driving && !stopped)
    mac.synchronizeHandle(step:-8,held:false)
    try await wait { !phone.inputHeld && phone.step == -8 }
    var applied: [Int] = []
    mac.apply = { applied.append($0); return $0 }
    // Cross an in-flight request with the result screen and an immediate retry.
    phone.request(4)
    mac.synchronizeHandle(step:-8,held:true)
    mac.synchronizeHandle(step:0,held:false)
    try await wait { phone.handleRevision == 4 && phone.step == 0 && !phone.pending }
    #expect(applied.isEmpty)
    phone.request(1)
    try await wait { phone.step == 1 && mac.step == 1 }
    #expect(applied == [1])
    #expect(!stopped)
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

import TrainSimViewModel3D

@Test func windowProjectionEdges() {
    for right in [true,false] {
        let sign: Float = right ? 1 : -1
        for ratio: Float in [0.6,0.85,1.1] {
            let map = WindowProjection(right:right,widthRatio:ratio,gapRatio:0,horizon:0.4,
                                       mainAspect:2,padAspect:1.4).transform
            #expect(abs(-sign*map.x+map.z-sign) < 0.00001)
            #expect(abs(0.2*map.y+map.w+0.12) < 0.00001)
            #expect(abs(map.y*1.4/map.x-2) < 0.00001)
            let gap = WindowProjection(right:right,widthRatio:ratio,gapRatio:0.05,horizon:0.4,
                                       mainAspect:2,padAspect:1.4).transform
            #expect(abs(gap.z-map.z-sign*0.1) < 0.00001)
        }
    }
}

@Test func windowTiming() throws {
    var buffer = WindowBuffer()
    for i in 0...4 {
        let sample = WindowSample(time:Double(i)/30,meters:Double(i),lateral:-0.65,aspect:2,epoch:0)
        buffer.append(try #require(WindowSample(packet:sample.packet(5))))
    }
    let frame = try #require(buffer.display(at:4.5/30))
    #expect(abs(frame.meters-2.5) < 0.0001)
    #expect(buffer.display(at:0.39) == nil)
    buffer.append(WindowSample(time:0.26,meters:0,lateral:-0.65,aspect:2,epoch:1))
    #expect(buffer.display(at:0.26)?.meters == 0)
    #expect(WindowSample(packet:Data([5])) == nil)
}

@Test(.enabled(if: ProcessInfo.processInfo.environment["TRAINSIM_LAN_TEST"] == "1"))
@MainActor func threeDevices() async throws {
    let host = CabLink(), phone = CabLink()
    let display = CabLink(viewport:true), pad = CabLink(viewport:true)
    defer { host.close(); phone.close(); display.close(); pad.close() }
    host.listen()
    host.apply = { $0 }
    phone.join(host.code)
    display.listen()
    let qr = PairingQR.encode(display.code,viewport:true)
    #expect(PairingQR.decode(qr) == nil)
    #expect(PairingQR.decode(PairingQR.encode(host.code),viewport:true) == nil)
    pad.join(try #require(PairingQR.decode(qr,viewport:true)))
    func wait(_ condition: () -> Bool) async throws {
        for _ in 0..<150 {
            if condition() { return }
            try await Task.sleep(for:.milliseconds(60))
        }
        try #require(condition())
    }
    try await wait { host.phase == .approval && display.phase == .approval }
    host.approve()
    display.approve()
    try await wait { phone.phase == .driving && pad.phase == .driving }
    display.publishInset(0.075)
    try await wait { pad.screenInset == 0.075 }
    host.targets(true)
    display.targets(true)
    try await wait { phone.photographing && pad.photographing }
    let measured = try #require(PhotoAlignment(ratio:0.75,horizon:0.46,gap:0.04,right:false))
    phone.submit(measured)
    try await wait { host.alignment == measured }
    display.submit(measured)
    display.targets(false)
    host.targets(false)
    try await wait { pad.alignment == measured && !pad.photographing && !phone.photographing }
    pad.request(4)
    #expect(!pad.pending)
    phone.request(3)
    var received = 0
    for i in 0..<45 {
        let now = ProcessInfo.processInfo.systemUptime
        display.publish(WindowSample(time:now,meters:Double(i),lateral:-0.65,aspect:2,epoch:0))
        try await Task.sleep(for:.milliseconds(33))
        if let frame = pad.display(at:ProcessInfo.processInfo.systemUptime), frame.meters > 0 {
            #expect(frame.lateral == -0.65)
            received += 1
        }
    }
    #expect(received > 30)
    #expect(host.step == 3)
    try await Task.sleep(for:.milliseconds(250))
    #expect(pad.display(at: ProcessInfo.processInfo.systemUptime) == nil)
    #expect(pad.phase == .driving)
    display.publish(WindowSample(time:ProcessInfo.processInfo.systemUptime,meters:0,lateral:-0.65,aspect:2,epoch:1))
    try await wait { pad.display(at:ProcessInfo.processInfo.systemUptime)?.meters == 0 }
    pad.close()
    try await wait { display.phase == .idle }
    phone.request(-1)
    try await wait { phone.step == -1 && host.step == -1 }
}

@Test func movingWindowDuringDelay() throws {
    var buffer = WindowBuffer()
    var motion = ViewMotion()
    let start = WindowSample(time:1,meters:30,lateral:-0.65,aspect:2,epoch:0,speed:20,style:.e235)
    let received = try #require(WindowSample(packet:start.packet(5)))
    #expect(received.style == .e235 && received.speed == 20)
    buffer.append(received)
    var previous = 30.0
    for i in 5...13 {
        let time = 1 + Double(i)/60
        let frame = try #require(buffer.display(at:time))
        let position = motion.follow(frame,now:time)
        #expect(abs(position - previous - 20.0/60) < 0.0001)
        previous = position
    }
    buffer.append(WindowSample(time:1.22,meters:34.3,lateral:-0.65,aspect:2,epoch:0,speed:20))
    let recovery = try #require(buffer.display(at:1.23))
    let resumed = motion.follow(recovery,now:1.23)
    #expect(resumed > previous && resumed - previous < 0.3)
    #expect(buffer.display(at:1.47) == nil)
    buffer.append(WindowSample(time:1.5,meters:0,lateral:-0.65,aspect:2,epoch:1))
    let stopped = try #require(buffer.display(at:1.65))
    #expect(motion.follow(stopped,now:1.65) == 0)
}

import SwiftUI

@Test func trapezoidAlignment() throws {
    for right in [false,true] {
        var points:[CGPoint] = []
        for screen in 0...1 {
            for i in 0..<4 {
                var x = i%2 == 0 ? 0.12 : 0.88
                var y = i<2 ? 0.18 : 0.82
                if screen == 1 {
                    x = (right ? 1.04 : -0.79) + x*0.75
                    y = 0.56+(y-0.46)*1.6
                }
                let z = 1+0.15*x+0.08*y
                points.append(CGPoint(x:(260+320*x-16*y)/z,y:(80+25*x+150*y)/z))
            }
        }
        let result = try #require(PhotoAlignment.solve(points))
        #expect(result.right == right)
        #expect(abs(result.ratio-0.75)<0.0001)
        #expect(abs(result.horizon-0.46)<0.0001)
        #expect(abs(result.gap-0.04)<0.0001)
        let plane = CabAlignment(width:1200,height:900,ratio:result.ratio,gap:result.gap,aspect:3,horizon:result.horizon)
        #expect(abs(plane.ratioForDesk(at:plane.deskY)-0.75)<0.0001)
        #expect(abs(plane.bezel-64)<0.001)
        #expect(abs(plane.roofY+plane.frontHeight-plane.deskY)<0.001)
    }
    #expect(PhotoAlignment.solve(Array(repeating:.zero,count:8)) == nil)
}

@Test @MainActor func alignmentImage() async throws {
    let image = ImageRenderer(content:ZStack(alignment:.topLeading) {
        Color.gray
        AlignmentTargets(pad:false).frame(width:1200,height:400).offset(x:40,y:150)
        AlignmentTargets(pad:true).frame(width:900,height:670).offset(x:1288,y:60)
    }.frame(width:2240,height:800))
    let cg = try #require(image.cgImage)
    let measurement = await Task.detached { PhotoAlignment.detect(cg) }.value
    let result = try #require(measurement)
    #expect(abs(result.ratio-0.75)<0.02)
    #expect(abs(result.horizon-314.0/670)<0.02)
    #expect(abs(result.gap-0.04)<0.02)
}

@Test func alignedTopEdges() {
    for inset in [0.0, 45.0/700, 0.14] {
        let base = CabAlignment(width:528,height:375,ratio:528.0/700,gap:0.04,aspect:700.0/228,horizon:0.5)
        let plane = CabAlignment(width:528,height:375,ratio:base.ratio,gap:base.gap,aspect:base.aspect,
                                 horizon:base.topAlignedHorizon(inset:inset))
        #expect(abs(plane.roofY-inset*700) < 0.001)
        #expect(abs(plane.deskY-inset*700-228) < 0.001)
        #expect(abs(plane.topAlignedRatio(deskY:plane.deskY,inset:inset)-base.ratio) < 0.001)
    }
}

@Test func cabPlanPerspective() {
    for offset in [0.0,-0.45,-0.65,-0.85] {
        let plan = CabPlan(eyeX:offset,aspect:3)
        #expect(abs((plan.sideFront-plan.mullion)-(plan.mullion-plan.sideRear)) < 1e-9)
        #expect(plan.pillarRear > plan.sideFront && plan.pillarRear < plan.windscreen)
        var widths: [Double] = []
        for wall in [-plan.wall,plan.wall] {
            let front = plan.project(x:wall,height:0.216,depth:plan.sideFront)
            let bar = plan.project(x:wall,height:0.216,depth:plan.mullion)
            let sill = plan.project(x:wall,height:-0.247,depth:plan.mullion)
            widths.append(abs(bar.x-front.x))
            #expect(bar.x == sill.x)
            #expect(abs((front.y-280)*(bar.x-700)-(bar.y-280)*(front.x-700)) < 0.000001)
        }
        if offset == 0 { #expect(abs(widths[0]-widths[1]) < 0.000001) }
        else { #expect(widths[0] < widths[1]) }
    }
}

@Test func viewportLightingRoundTrip() throws {
    for style in [CabStyle.e231,.e233,.e235] {
        for code in UInt8(0)...63 {
            let frame = WindowSample(time:1,meters:20,lateral:-0.65,aspect:2,epoch:1,style:style,lighting:code)
            let bytes = frame.packet(5)
            #expect(bytes.count == 54)
            let received = try #require(WindowSample(packet:bytes))
            #expect(received.lighting == code && received.style == style)
            var buffer = WindowBuffer()
            buffer.append(received)
            #expect(buffer.display(at:1.15)?.lighting == code)
        }
    }
}

@Test func windowNearTotsuka() {
    let sample = WindowSample(time:1,meters:5375.25,lateral:-0.65,aspect:2,epoch:1)
    #expect(WindowSample(packet:sample.packet(1))?.meters == sample.meters)
}

@Test(.enabled(if: ProcessInfo.processInfo.environment["TRAINSIM_PAD_STALL_TEST"] == "1"))
@MainActor func viewportColdStart() async throws {
    let mac = CabLink(viewport:true), pad = CabLink(viewport:true)
    defer { mac.close(); pad.close() }
    mac.listen()
    pad.join(mac.code)
    for _ in 0..<150 where mac.phase != .approval {
        try await Task.sleep(for:.milliseconds(60))
    }
    try #require(mac.phase == .approval)
    mac.approve()
    for _ in 0..<150 where pad.phase != .driving {
        try await Task.sleep(for:.milliseconds(60))
    }
    try #require(pad.phase == .driving)
    // Synchronous renderer setup delays Network.framework callbacks on the main queue.
    func prepareRenderer() { Thread.sleep(forTimeInterval:1.4) }
    prepareRenderer()
    try await Task.sleep(for:.milliseconds(400))
    try #require(mac.phase == .driving && pad.phase == .driving)
    mac.publish(WindowSample(time:ProcessInfo.processInfo.systemUptime,meters:12000,lateral:0,aspect:2,epoch:0))
    for _ in 0..<50 where pad.geometry == nil {
        try await Task.sleep(for:.milliseconds(40))
    }
    #expect(pad.geometry?.meters == 12000)
    pad.close()
    for _ in 0..<50 where mac.phase != .idle {
        try await Task.sleep(for:.milliseconds(40))
    }
    #expect(mac.phase == .idle)
}
