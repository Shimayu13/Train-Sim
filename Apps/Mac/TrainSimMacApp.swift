import CoreImage.CIFilterBuiltins
import TrainSimLink
import Combine
import SwiftUI
import TrainSimDrive
import TrainSimGraphics
import TrainSimViewModel3D

@main
struct TrainSimMacApp: App {
    var body: some Scene {
        Window("Train-Sim  •  直線運転", id: "practice") {
            Cab().frame(minWidth: 780, minHeight: 530)
        }.defaultSize(width: 1160, height: 740)
    }
}

private struct TrackSurface: NSViewRepresentable {
    let meters: Double
    let lateral: Double
    @Binding var errorMessage: String?

    func makeNSView(context: Context) -> PracticeView {
        let view = PracticeView(frame: .zero, device: nil)
        do { try view.prepare(target: PracticeRun.target) }
        catch {
            let message = String(describing: error)
            Task { @MainActor in errorMessage = message }
        }
        return view
    }

    func updateNSView(_ view: PracticeView, context: Context) {
        if view.eye.lateralMeters != Float(lateral) {
            view.eye = CabEye(lateralMeters: Float(lateral))
        }
        view.meters = meters
    }
}

private struct Cab: View {
    @AppStorage("cabOffsetCM") private var offsetCM = 65.0
    @State private var formation = Formation.main
    @State private var link = CabLink()
    @State private var pad = CabLink(viewport: true)
    @State private var guide = false
    @State private var windowAspect = 2.0
    @State private var epoch = 0.0
    @State private var lastSent = 0.0
    @State private var displayMeters = 0.0
    @State private var run = PracticeRun()
    @State private var clock = FrameClock()
    @State private var lastTime: TimeInterval?
    @State private var pauseReason: String?
    @State private var errorMessage: String?
    @State private var previous: String?
    @FocusState private var focused: Bool
    private let timer = Timer.publish(every: 1.0 / 60, on: .main, in: .common).autoconnect()
    private let accent = Color(red: 0.30, green: 0.91, blue: 0.79)
    private var active: Bool { run.result == nil && pauseReason == nil && errorMessage == nil }

    private func resultText(_ result: PracticeRun.Result) -> String {
        switch result {
        case .missed: "停車区間を通過"
        case .arrived(let error):
            abs(error) < 0.05 ? "目標位置に停車" : String(format: "%@ %.1f m", error < 0 ? "手前" : "超過", abs(error))
        }
    }

    private func select(_ step: Int) {
        if active && link.phase == .idle { run.select(step) }
    }

    private func reset() {
        if link.photographing { targets(false) }
        epoch += 1
        lastSent = 0
        displayMeters = 0
        link.synchronizeHandle(step: 0, held: false)
        if let result = run.result { previous = resultText(result) }
        run = PracticeRun(profile: run.profile)
        pauseReason = nil
        lastTime = nil
        clock = FrameClock()
        focused = true
    }

    private func togglePause() {
        guard run.result == nil else { return }
        let stopping = pauseReason == nil
        link.synchronizeHandle(step: run.step, held: stopping)
        pauseReason = stopping ? "一時停止" : nil
        lastTime = nil
        focused = true
    }

    private func update() {
        guard active else { return }
        if run.position == 0 && run.step == 0 && run.inputs.isEmpty {
            lastTime = nil
            return
        }
        let now = ProcessInfo.processInfo.systemUptime
        defer { lastTime = now }
        guard let lastTime else { return }
        guard let ticks = clock.consume(seconds: now - lastTime) else {
            pauseReason = "処理遅延のため一時停止"
            return
        }
        for _ in 0..<ticks { run.advance() }
    }

    private func syncWindow() {
        guard pad.phase == .driving else { return }
        let now = ProcessInfo.processInfo.systemUptime
        if now - lastSent >= 0.030 {
            let style: CabStyle = switch run.profile { case .e231: .e231; case .e233: .e233; case .e235: .e235 }
            pad.publish(WindowSample(time:now, meters:run.position, lateral:offsetCM / -100,
                                     aspect:windowAspect, epoch:epoch, speed:active ? run.speed : 0, style:style))
            lastSent = now
        }
        displayMeters = pad.display(at:now)?.meters ?? run.position
    }

    private func targets(_ visible: Bool) {
        link.targets(visible)
        pad.targets(visible)
        focused = true
    }

    @ViewBuilder private var padControls: some View {
        switch pad.phase {
        case .idle:
            Button("iPad接続") { pad.listen() }
                .disabled(!active || run.speed != 0 || run.step != 0 || (link.phase != .idle && link.phase != .driving))
                .help(pad.message.isEmpty ? "停車中に拡張車窓を追加" : pad.message)
        case .approval:
            Button("iPad承認") { pad.approve(); lastSent = 0; focused = true }
            Button("拒否") { pad.close() }
        case .driving:
            if link.phase == .driving {
                Button(link.photographing ? "撮影中止" : "写真調整") { targets(!link.photographing) }
                    .disabled(!link.photographing && (run.speed != 0 || run.step != 0 || !active))
            }
            Button("iPad切断") { pad.close(); focused = true }
            Button(guide ? "線を隠す" : "位置合わせ") { guide.toggle(); focused = true }
        default:
            Button("iPad受付中止") { pad.close() }
        }
    }

    @ViewBuilder private var remote: some View {
        switch link.phase {
        case .idle:
            Button("iPhone接続") {
                link.listen()
                link.apply = { next in
                    guard active else { return nil }
                    run.select(next)
                    return run.step
                }
                link.onLoss = {
                    if run.result == nil {
                        run.select(0)
                        pauseReason = "iPhoneの操作を終了・一時停止"
                        lastTime = nil
                    }
                }
            }.disabled(!active || run.step != 0 || run.speed != 0 || (pad.phase != .idle && pad.phase != .driving))
            .help("停車中に切 N で受付を開始")
        case .searching, .connecting, .waiting:
            Text(link.phase == .searching ? "受付中" : "接続中")
            Button("中止") { link.close() }
        case .approval:
            Button("iPhone操作を承認") { link.approve() }.disabled(!active)
            Button("拒否") { link.close() }
        case .driving:
            Button("操作をMacに戻す") { link.close() }
        }
    }

    private var controls: some View {
        HStack(spacing: 12) {
            Group {
                Button("↑  ブレーキ") { select(run.step - 1) }
                Button("N  切") { select(0) }
                Button("↓  力行") { select(run.step + 1) }
            }.disabled(!active || link.phase != .idle)
            Spacer()
            remote
            Button(pauseReason == nil ? "Space  停止" : "再開") { togglePause() }
                .disabled(run.result != nil)
            Button("R  再試行") { reset() }
        }.controlSize(.large).padding(16)
    }

    @ViewBuilder private var overlay: some View {
        if let errorMessage {
            Text("Metal 初期化エラー  " + errorMessage)
        } else if let result = run.result {
            VStack(spacing: 12) {
                Text("運転結果").foregroundStyle(accent)
                Text(resultText(result)).font(.largeTitle.bold())
                if let previous { Text("前回  " + previous) }
                Text(String(format: "走行時間 %.1f 秒  ·  操作 %d 回",
                            SimulationClock.seconds(at: run.tick), run.inputs.count))
                Button("もう一度運転  R") { reset() }.buttonStyle(.borderedProminent)
            }.padding(28).background(.black.opacity(0.84), in: RoundedRectangle(cornerRadius: 16))
        } else if let pauseReason {
            VStack(spacing: 16) {
                Text(pauseReason).font(.title2)
                Button("運転を再開") { togglePause() }
            }.padding(30).background(.black.opacity(0.84), in: RoundedRectangle(cornerRadius: 16))
        }
    }

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Text("M2").bold().foregroundStyle(accent)
                padControls
                Text("直線運転  /  1,000 m").bold().lineLimit(1)
                Spacer()
                Menu {
                    ForEach([0, 45, 55, 65, 75, 85], id: \.self) { cm in
                        Button(cm == 0 ? "車体中央" : "左へ " + String(cm) + " cm") {
                            offsetCM = Double(cm)
                            focused = true
                        }
                    }
                } label: {
                    Text(offsetCM == 0 ? "視点 中央" : "視点 左 " + String(Int(offsetCM)) + " cm")
                }.fixedSize()
                Menu {
                    ForEach(Formation.allCases, id: \.self) { choice in
                        Button("\(choice.cars(run.profile).count)両") {
                            if formation != choice {
                                formation = choice
                                previous = nil
                                reset()
                            }
                            focused = true
                        }
                    }
                } label: { Text("\(formation.cars(run.profile).count)両") }
                .fixedSize()
                .disabled(run.result == nil && !run.inputs.isEmpty)
                Menu {
                    ForEach(TrainProfile.allCases, id: \.self) { profile in
                        Button(profile.rawValue) {
                            if profile != run.profile {
                                run = PracticeRun(profile: profile)
                                previous = nil
                                reset()
                            }
                        }
                    }
                } label: { Text(run.profile.rawValue) }
                .fixedSize()
                .disabled(run.result == nil && !run.inputs.isEmpty)
                .help("車両変更は出発前または結果表示中。Rで初期位置へ戻ります")
                if link.phase == .searching {
                    Text("iPhoneでQRを読み取り").foregroundStyle(accent)
                } else if !link.message.isEmpty {
                    Text(link.message).font(.caption)
                } else if link.phase == .driving {
                    Text("iPhone 操作中").foregroundStyle(accent)
                } else {
                    Text(String(format: "起動 %.2f  /  常用最大 %.1f km/h/s", run.profile.startingRate, run.profile.serviceRate))
                    .font(.caption.monospacedDigit()).foregroundStyle(.secondary)
                }
            }.padding(.horizontal, 20).padding(.vertical, 12)
            GeometryReader { geo in
                let height = min(geo.size.height * 0.43, geo.size.width * 310 / 1400)
                VStack(spacing: 0) {
                    TrackSurface(meters: pad.phase == .driving ? displayMeters : run.position, lateral: offsetCM / -100, errorMessage: $errorMessage)
                        .allowsHitTesting(false)
                        .onGeometryChange(for: Double.self) { Double($0.size.width / max(1,$0.size.height)) } action: {
                            windowAspect = $0
                        }
                        .overlay { Windshield(profile: run.profile).allowsHitTesting(false) }
                        .overlay {
                            if guide && pad.phase == .driving {
                                Canvas { context, size in
                                    let w = size.width, h = size.height
                                    func line(_ a: CGPoint, _ b: CGPoint, _ color: Color) {
                                        var path = Path()
                                        path.addLines([a,b])
                                        context.stroke(path,with:.color(.black.opacity(0.6)),lineWidth:4)
                                        context.stroke(path,with:.color(color),lineWidth:2)
                                    }
                                    line(CGPoint(x:0,y:h*0.56),CGPoint(x:w,y:h*0.56),.yellow)
                                    line(CGPoint(x:0,y:h-1),CGPoint(x:w,y:h-1),.cyan)
                                    for x in [0.0,w] {
                                        let dx = min(w*0.2,h*0.35)
                                        line(CGPoint(x:x,y:h*0.35),CGPoint(x:x == 0 ? dx : w-dx,y:h*0.35+dx*0.45),.pink)
                                    }
                                }.allowsHitTesting(false)
                            }
                        }
                        .overlay { overlay }
                        .overlay { if pad.photographing { AlignmentTargets(pad:false) } }
                    Console(run: run, cars: formation.cars(run.profile))
                        .frame(height: height)
                }
            }
            .overlay {
                if link.phase == .searching {
                    PairingCard(code: link.code)
                } else if pad.phase == .searching {
                    PairingCard(code: pad.code, viewport: true)
                }
            }
            Divider()
            controls
        }
        .background(Color(red: 0.055, green: 0.084, blue: 0.12))
        .preferredColorScheme(.dark)
        .focusable().focused($focused).focusEffectDisabled()
        .onAppear { focused = true }
        .onKeyPress(phases: .down) { key in
            guard key.modifiers.intersection([.command, .control, .option]).isEmpty else { return .ignored }
            switch key.key {
            case .upArrow: select(run.step - 1)
            case .downArrow: select(run.step + 1)
            case "h": if pad.phase == .driving { guide.toggle() }
            case "n": select(0)
            case "r": reset()
            case .space: if active { togglePause() }
            default: return .ignored
            }
            return .handled
        }
        .onReceive(timer) { _ in
            update()
            syncWindow()
            if !active && link.phase == .driving && !link.inputHeld {
                link.synchronizeHandle(step: run.step, held: true)
            }
        }
        .onChange(of:link.alignment) { _, value in
            guard let value, pad.photographing else { return }
            pad.submit(value)
            targets(false)
        }
        .onChange(of:pad.phase) { _,phase in if phase != .driving && link.photographing { targets(false) } }
        .onChange(of:link.phase) { _,phase in if phase != .driving && pad.photographing { targets(false) } }
        .onChange(of:pad.guidesVisible) { _,visible in guide = visible }
        .onDisappear { link.close(); pad.close() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didResignActiveNotification)) { _ in
            if active {
                pauseReason = "運転画面を離れたため一時停止"
                link.synchronizeHandle(step: run.step, held: true)
            }
        }
    }
}

// Coordinates are in design points. The glazing stretches independently of the instruments.
private struct Paint {
    var g: GraphicsContext
    func color(_ rgb: Int) -> Color {
        Color(red: Double(rgb >> 16)/255, green: Double(rgb >> 8 & 255)/255, blue: Double(rgb & 255)/255)
    }
    func fill(_ path: Path, _ palette: [Int]) {
        let b = path.boundingRect
        if palette.count == 1 { g.fill(path, with: .color(color(palette[0]))) }
        else {
            g.fill(path, with: .linearGradient(Gradient(colors: palette.map(color)),
                startPoint: CGPoint(x:b.midX,y:b.minY), endPoint: CGPoint(x:b.midX,y:b.maxY)))
        }
    }
    func box(_ x: Double,_ y: Double,_ w: Double,_ h: Double,_ colors: [Int],_ r: Double = 0) {
        fill(Path(roundedRect: CGRect(x:x,y:y,width:w,height:h), cornerRadius:r),colors)
    }
    func disc(_ x: Double,_ y: Double,_ r: Double,_ colors: [Int]) {
        fill(Path(ellipseIn:CGRect(x:x-r,y:y-r,width:r*2,height:r*2)),colors)
    }
    func shape(_ xy: [Double],_ colors: [Int]) {
        var p = Path()
        p.addLines(stride(from:0,to:xy.count,by:2).map { CGPoint(x:xy[$0],y:xy[$0+1]) })
        p.closeSubpath()
        fill(p,colors)
    }
    func label(_ s: String,_ x: Double,_ y: Double,_ size: Double,_ ink: Int = 0xf2f7ff) {
        g.draw(Text(s).font(.system(size:size,weight:.semibold,design:.monospaced))
            .foregroundColor(color(ink)), at:CGPoint(x:x,y:y))
    }
}

private struct Windshield: View {
    let profile: TrainProfile
    var body: some View {
        Canvas { context, size in
            context.scaleBy(x:size.width/1400,y:size.height/500)
            let p = Paint(g:context)
            switch profile {
            case .e231:
                p.shape([0,0,289,0,289,500,111,500,111,135,0,111],[0x343d42,0x12181a])
                p.shape([125,86,277,80,277,500,125,500],[0x777977,0xd4d2c8,0x858585])
                p.shape([151,119,160,119,160,500,151,500],[0x444a50])
                p.box(154,178,103,84,[0xc7c7be,0x767b80],4)
                p.box(164,193,81,5,[0x41474a])
            case .e233:
                p.shape([0,0,327,0,369,500,176,500,146,174,128,149,0,110],[0x687581,0x0b1017,0x151a21])
                p.shape([174,72,321,88,364,500,210,500],[0x434851,0xbecbd3,0x657583])
                p.shape([230,97,305,105,341,500,264,500],[0x747983,0xd7dce1,0x9faab7])
            case .e235:
                var frame = Path()
                frame.addLines([.zero,CGPoint(x:328,y:0),CGPoint(x:328,y:500),CGPoint(x:166,y:500),CGPoint(x:166,y:212)])
                frame.addQuadCurve(to:CGPoint(x:105,y:144),control:CGPoint(x:163,y:156))
                frame.addLine(to:CGPoint(x:0,y:120))
                frame.closeSubpath()
                p.fill(frame,[0x263036,0x090f16])
                p.shape([190,82,318,75,318,500,190,500],[0x525f69,0xb0c2cc,0x647a86])
                p.shape([246,105,304,98,304,500,246,500],[0x9ca9af,0xe0e6ea,0xa0acb4])
            }
            p.shape([0,0,1400,0,1400,112,1280,97,325,88,0,38],[0x545960,0xb3bdc5,0x363f4a])
            p.shape([0,29,271,105,275,142,0,75],[0xa5a9af,0x484f56])
            let trim = [0x22262b,0x757983,0x393e46,0x151920]
            p.box(266,-8,1036,50,trim,9)
            p.box(282,39,987,32,trim,5)
            p.box(307,71,938,16,[0x242830,0x88868a])
            for x in [316.0,1230.0] {
                let end = profile == .e233 ? (x < 600 ? x+19 : x-19) : x
                p.shape([x,71,x+9,71,end+9,314,end,314],[0x191c21,0x696874])
                p.box(end-4,310,18,7,trim)
                p.disc(x+12,25,4,[0xc1c9cd,0x25272a])
            }
            p.shape([387,226,393,226,406,482,400,482],[0x444952,0x11161a])
            p.shape([397,392,406,390,480,500,471,500],[0x191f27])
            p.box(394,351,12,52,trim,3)
            p.shape([0,468,181,416,232,423,234,500,0,500],[0xc4cdd3,0x52606e])
        }
    }
}

private struct Console: View {
    let run: PracticeRun
    let cars: [Formation.Car]
    var body: some View {
        Canvas { context, size in
            let scale = min(size.width/1400,size.height/310)
            context.translateBy(x:(size.width-1400*scale)/2,y:0)
            context.scaleBy(x:scale,y:scale)
            let p = Paint(g:context)
            housing(p)
            cluster(p)
            monitors(p)
            deck(p)
        }
        .background(LinearGradient(colors:[Color(white:0.1),Color(white:0.46)],startPoint:.top,endPoint:.bottom))
    }

    private let rubber = [0x101419,0x465361,0x141b22,0x05080d]
    private let metal = [0x667480,0xe3eaec,0x909eac,0x48535b]
    private func housing(_ p: Paint) {
        p.shape(run.profile == .e233 ? [174,0,1130,0,1400,23,1400,225,110,225] : [150,0,1390,0,1390,225,150,225],[0x78848b,0x070c11,0x272d34,0x525960])
        p.shape(run.profile == .e233 ? [185,12,1120,12,1400,35,1400,213,130,213] : [162,12,1378,12,1378,213,162,213],[0x05080b,0x34393f,0x484c50])
        for x in [408.0,752,1052,1356] {
            for y in [23.0,196] {
                p.disc(x,y,4,metal)
                p.box(x-2,y-1,4,2,[0x1a222b])
            }
        }
        p.box(478,22,81,175,[0x0c0e11,0x5b6064],5)
        for (y,c) in [(52.0,[0xff8881,0xcb1323,0x610513]),(100,rubber),(158,[0xfffecc,0xdaca88])] {
            let r = y > 120 ? 23.0 : 16.0
            p.disc(518,y,r+4,[0x040608,0x858990])
            p.disc(518,y,r,c)
        }
        p.label("緊急",518,52,10)
        p.box(512,90,12,19,metal,4)
        p.box(909,21,87,174,rubber,5)
        p.box(916,28,73,157,[0x606970,0x383d43],3)
        p.box(922,34,61,53,[0xad1823,0x690a10])
        p.disc(952,60,23,metal)
        p.disc(952,60,19,rubber)
        p.disc(952,60,6,[0xc92924])
        for i in 0..<6 {
            for j in 0..<8 {
                let x = Double(i)*6, y = Double(j)*6
                p.disc(857+x,84+y,1.9,[0x0a0e12])
                p.disc(937+x,102+y,1.8,[0x101316])
            }
        }
        p.disc(930,164,4,[0xc1f697])
        p.box(1006,25,50,167,[0x080a0e,0x202126],3)
        p.box(1019,81,24,77,[0x050709])
        p.box(1019,76,24,7,metal)
    }

    private func gauge(_ p: Paint, _ x: Double, _ y: Double, _ r: Double,
                       _ fraction: Double, _ marks: [String], _ unit: String) {
        let speed = unit == "km/h"
        let start = speed ? 145.0 : 150.0
        let sweep = speed ? 250.0 : 210.0
        func point(_ f: Double, _ radius: Double) -> CGPoint {
            let a = (start+sweep*f)*Double.pi/180
            return CGPoint(x:x+radius*cos(a),y:y+radius*sin(a))
        }
        var face = Path()
        face.move(to:CGPoint(x:x,y:y))
        face.addArc(center:CGPoint(x:x,y:y),radius:r,startAngle:.degrees(start),
                    endAngle:.degrees(start+sweep),clockwise:false)
        face.closeSubpath()
        p.fill(face,[0x070c0d,0x1a201d])
        let divisions = speed ? 20 : 5
        let count = (marks.count-1)*divisions
        var ticks = Path()
        for i in 0...count {
            let f = Double(i)/Double(count)
            let major = i%divisions == 0
            ticks.move(to:point(f,r))
            ticks.addLine(to:point(f,r+(major ? 4 : i%5 == 0 ? 2.5 : 1.4)))
            if major {
                let pos = point(f,r*0.76)
                p.label(marks[i/divisions],pos.x,pos.y,speed ? 8 : 6)
            }
        }
        p.g.stroke(ticks,with:.color(.white),lineWidth:0.65)
        let end = point(min(1,max(0,fraction)),r)
        var needle = Path()
        needle.move(to:CGPoint(x:x,y:y))
        needle.addLine(to:end)
        p.g.stroke(needle,with:.color(.white),lineWidth:speed ? 2.6 : 1.5)
        p.disc(x,y,speed ? 3 : 2,[0xf5f5ef])
        if !speed { p.label(unit,x+9,y+9,8) }
    }

    private func cluster(_ p: Paint) {
        p.shape(run.profile == .e233 ? [207,15,471,15,458,202,156,202] : [179,15,466,15,466,202,179,202],[0x040608,0x131922,0x63717a])
        p.box(202,20,255,180,[0x020508,0x151c26],5)
        p.box(209,27,241,166,[0x303e49])
        gauge(p,234,56,17,110/150,["0","50","100","150"],"V")
        gauge(p,284,56,17,0.75,["0",".5","1","1.5","2"],"kV")
        p.box(311,27,139,55,[0x344359,0x253346],3)
        let lamps = ["電源","力行","制動","停止","定速","故障"]
        let lit = [true,run.step>0,run.step<0,run.speed==0,false,false]
        for i in lamps.indices {
            let x = 315+Double(i)*22
            p.box(x,31,19,30,[lit[i] ? 0xacf19f : 0x151e29],2)
            p.label(lamps[i].map(String.init).joined(separator:"\n"),x+9.5,46,9,lit[i] ? 0x162521 : 0xc4cbd4)
        }
        p.label(run.notch.label,335,71,14,0xffdb95)
        p.label(String(format:"%+.2f m/s²",run.acceleration),399,71,10)
        for i in 1...8 {
            p.box(214,184-Double(i)*12,14,9,[i <= -run.step ? 0xf39754 : 0x121918])
        }
        // Display-only estimates, independent of the traction integrator.
        let bc = run.cylinderKPa
        let mr = run.reservoirKPa
        if run.profile == .e235 {
            p.label("BC / MR   kPa",277,84,10)
            p.disc(277,134,41,[0x111819])
            for (radius,value,ink) in [(36.0,mr,0xff8169),(27.0,bc,0xebf6ff)] {
                for (f,c) in [(1.0,0x42505b),(value/1000,ink)] {
                    var arc = Path()
                    arc.addArc(center:CGPoint(x:277,y:134),radius:radius,startAngle:.degrees(130),
                               endAngle:.degrees(130+280*f),clockwise:false)
                    p.g.stroke(arc,with:.color(p.color(c)),lineWidth:6)
                }
            }
            p.label(String(format:"%.0f",bc),277,127,15)
            p.label(String(format:"%.0f",mr),277,143,14,0xff8169)
            p.label("kPa",277,165,9)
        } else {
            for (x,name,low,high,value,ink) in [(235.0,"BC",0,800,bc,0xf9faf5),(282.0,"MR",700,1000,mr,0xff805d)] {
                p.label(name+" kPa",x+18,82,9)
                p.box(x,92,15,91,[0x0c1111,0x202620])
                let n = low == 0 ? 4 : 3
                for i in 0...n*5 {
                    let y = 183-91*Double(i)/Double(n*5)
                    p.box(x+15,y,i%5 == 0 ? 6 : 3,1,[0xffffff])
                    if i%5 == 0 { p.label(String(low+(high-low)*i/(5*n)),x+32,y,8) }
                }
                let y = 183-91*(value-Double(low))/Double(high-low)
                p.shape([x,y-2,x+13,y-2,x+17,y,x+13,y+2,x,y+2],[ink])
            }
        }
        let speed = run.speed*3.6
        gauge(p,388,135,47,speed/140,["0","20","40","60","80","100","120","140"],"km/h")
        p.label(String(Int(speed.rounded())),386,177,27)
        p.label("km/h",429,182,10)
    }

    private func monitors(_ p: Paint) {
        p.box(579,19,260,182,[0x05080b,0x1b2127,0x090e14],5)
        p.box(586,26,246,168,[0x535153])
        p.label(run.profile == .e235 ? "INTEROS" : "TIMS",617,37,11,0xaee3a4)
        p.label(String(format:"%02d:%02d:%02d",run.tick/216000,run.tick/3600%60,run.tick/60%60),702,37,12)
        p.label(String(format:"%.0f km/h",run.speed*3.6),791,37,11)
        p.box(587,48,244,20,[0x686f79])
        p.label("運転情報",616,58,11,0xb0ebe8)
        p.label("試験線",683,58,10)
        p.label(String(format:"%.3f km",run.position/1000),782,58,11)
        p.box(587,68,244,58,[0x818d9e])
        p.label("停止目標",617,79,10)
        p.label("起点",808,79,10)
        p.box(606,94,202,2,[0x659761])
        let x = 808-202*min(1,max(0,run.position/PracticeRun.target))
        p.shape([x-6,95,x,90,x+5,90,x+5,100,x,100],[0x9ce6ff])
        p.label(run.remaining < 0 ? "超過" : "残距離",622,114,11)
        p.label(String(format:"%.1f m",abs(run.remaining)),711,113,19)
        p.label("左ホーム",800,114,10)
        p.box(587,126,244,42,[0x62686d])
        p.label("ドア",602,136,9)
        p.label("←",602,153,12)
        let w = min(25,208.0/Double(cars.count))
        for (i,car) in cars.enumerated() {
            let left = 618+Double(i)*w
            let state = Formation.indication(car, step: run.step, acceleration: run.acceleration, speed: run.speed)
            let fill = state == .power ? 0x9cdaea : state == .brake ? 0xffdb52 : 0x535357
            p.label("閉",left+w/2,135,9)
            p.box(left,144,w-1,15,[0xe1eced])
            p.box(left+1,145,w-3,13,[fill])
            if car.doubleDeck {
                p.box(left+1,141,w-3,5,[0x87c991])
                p.box(left+2,142,w-5,2,[0x253e36])
                p.box(left+2,156,w-5,2,[0x87c991])
            }
            let fontSize = w < 15 ? (car.number.hasPrefix("増") ? 7.0 : 8.5) : 10
            p.label(car.number,left+(w-1)/2,151,fontSize,state == .off ? 0xffffff : 0x182633)
            for dx in [3.0,w-4] { p.disc(left+dx,161,1.5,[car.motor ? 0xffffff : 0x303237]) }
        }
        for (i,title) in ["運転士","運転情報","列車種別","設定"].enumerated() {
            let left = 590+Double(i)*60
            p.box(left,170,57,21,[0xabc2d5,0x627a91,0x2a4054],3)
            p.label(title,left+28,180,10,i == 1 ? 0xbcffac : 0xffffff)
        }

        p.shape(run.profile == .e233 ? [1080,25,1374,44,1398,210,1068,201] : [1078,25,1374,25,1374,201,1078,201],[0x05070a,0x202930,0x080b0e])
        p.box(1094,49,266,142,[0x192e51,0x354a6c])
        let states = [("力行",run.step>0),("惰行",run.step==0 && run.speed>0),
                      ("制動",run.step<0),("停止",run.speed==0),("走行",run.speed>0),
                      ("加速",run.acceleration>0),("減速",run.acceleration<0),
                      ("手前",run.remaining>25),("範囲",abs(run.remaining)<=25),("通過",run.remaining < -25)]
        for (i,item) in states.enumerated() {
            let x = 1118+Double(i%5)*46, y = i<5 ? 56.0 : 110.0
            p.box(x,y,42,51,[item.1 ? 0xbbe989 : 0x15233d])
            p.label(item.0.map(String.init).joined(separator:"\n"),x+21,y+25,15,item.1 ? 0x192c28 : 0xaabbd1)
        }
        p.label(run.stoppedTicks > 0 ? "停止確認中" : run.profile.rawValue,1227,176,14)
    }

    private func deck(_ p: Paint) {
        p.shape([0,211,1400,201,1400,310,0,310],[0x697782,0xc1ccd3,0xe0e4e4,0x77828e])
        p.shape([149,220,453,216,412,287,64,287],[0x111921,0x36414c])
        p.shape([316,222,389,222,347,284,268,284],[0x070b0f])
        for i in -8...5 {
            let n = Double(i+8)
            p.box(363-n*3,223+n*4.3,21,3,[i == run.step ? 0xffffff : i < 0 ? 0xbb4d31 : i == 0 ? 0x859294 : 0x409165])
        }
        p.box(188,231,12,38,rubber,3)
        p.disc(194,229,13,rubber)
        let x = 312-Double(run.step)*3, y = 222+Double(run.step)*2.7
        p.shape([289,273,308,273,x+11,y,x-10,y],[0x262d34,0xeee4ce,0x848383])
        p.box(x-28,y-18,73,27,rubber,7)
        p.disc(x+43,y-6,9,metal)
        p.label(run.notch.label,246,254,19)
        for x in [532.0,646,1000,1055] {
            p.disc(x,251,14,metal)
            p.disc(x,251,9,x == 532 ? [0xffde83,0xb98838] : rubber)
        }
        p.box(731,222,206,39,[0x666c73,0xe2ecf1],4)
        p.box(738,227,192,27,[0x162331,0x53667a])
        p.box(802,234,36,40,rubber,4)
        p.box(741,222,157,28,rubber,9)
        for i in 0..<4 {
            let x = 953+Double(i)*32
            p.box(x,212,21,20,[0x17212a])
            p.box(x+4,202,12,25,rubber,4)
        }
        p.box(23,281,897,60,rubber,18)
        p.shape([1107,205,1254,205,1400,299,1236,299],[0x656e78,0xcdd2d3,0x636b74])
        for i in 0..<14 {
            p.disc(1320+Double(i)*2,265+Double(i)*4,6,rubber)
        }
        p.shape([1102,208,1111,193,1185,198,1317,251,1313,276,1259,269,1243,247,1156,222,1123,224],
                [0xe6e6de,0x8b9191,0xd3d7d2,0x575e64])
    }
}

private struct PairingCard: View {
    let code: String
    var viewport = false
    @State private var image: CGImage?

    var body: some View {
        VStack(spacing: 10) {
            Text(viewport ? "iPadの拡張車窓で読み取り" : "iPhoneのマスコンで読み取り").font(.headline)
            if let image {
                Image(decorative: image, scale: 1)
                    .interpolation(.none).resizable().frame(width: 216, height: 216)
                    .padding(32).background(.white)
            }
            Text("手入力  " + code).monospaced()
            Text("有効期間 120秒 ・ 共有しないでください").font(.caption)
        }
        .padding(16).background(.black.opacity(0.95), in: RoundedRectangle(cornerRadius: 16))
        .task(id: code) {
            let qr = CIFilter.qrCodeGenerator()
            qr.message = Data(PairingQR.encode(code, viewport: viewport).utf8)
            qr.correctionLevel = "M"
            if let output = qr.outputImage {
                image = CIContext().createCGImage(output, from: output.extent)
            }
        }
    }
}
