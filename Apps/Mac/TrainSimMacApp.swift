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
        if active { run.select(step) }
    }

    private func reset() {
        if let result = run.result { previous = resultText(result) }
        run = PracticeRun(profile: run.profile)
        pauseReason = nil
        lastTime = nil
        clock = FrameClock()
        focused = true
    }

    private func togglePause() {
        guard run.result == nil else { return }
        pauseReason = pauseReason == nil ? "一時停止" : nil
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

    private var controls: some View {
        HStack(spacing: 12) {
            Group {
                Button("↑  ブレーキ") { select(run.step - 1) }
                Button("N  切") { select(0) }
                Button("↓  力行") { select(run.step + 1) }
            }.disabled(!active)
            Spacer()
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
                Text("M1").bold().foregroundStyle(accent)
                Text("直線運転  /  1,000 m").bold()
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
                Text(String(format: "起動 %.2f  /  常用最大 %.1f km/h/s", run.profile.startingRate, run.profile.serviceRate))
                    .font(.caption.monospacedDigit()).foregroundStyle(.secondary)
            }.padding(.horizontal, 20).padding(.vertical, 12)
            GeometryReader { geo in
                let height = min(geo.size.height * 0.43, geo.size.width * 310 / 1400)
                VStack(spacing: 0) {
                    TrackSurface(meters: run.position, lateral: offsetCM / -100, errorMessage: $errorMessage)
                        .allowsHitTesting(false)
                        .overlay { Windshield().allowsHitTesting(false) }
                        .overlay { overlay }
                    Console(run: run)
                        .frame(height: height)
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
            case "n": select(0)
            case "r": reset()
            case .space: if active { togglePause() }
            default: return .ignored
            }
            return .handled
        }
        .onReceive(timer) { _ in update() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didResignActiveNotification)) { _ in
            if active { pauseReason = "運転画面を離れたため一時停止" }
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
    var body: some View {
        Canvas { context, size in
            context.scaleBy(x:size.width/1400,y:size.height/500)
            let p = Paint(g:context)
            p.shape([0,0,327,0,369,500,176,500,146,174,128,149,0,110],[0x687581,0x0b1017,0x151a21])
            p.shape([174,72,321,88,364,500,210,500],[0x434851,0xbecbd3,0x657583])
            p.shape([230,97,305,105,341,500,264,500],[0x747983,0xd7dce1,0x9faab7])
            p.shape([0,0,1400,0,1400,112,1280,97,325,88,0,38],[0x545960,0xb3bdc5,0x363f4a])
            p.shape([0,29,271,105,275,142,0,75],[0xa5a9af,0x484f56])
            let trim = [0x22262b,0x757983,0x393e46,0x151920]
            p.box(266,-8,1036,50,trim,9)
            p.box(282,39,987,32,trim,5)
            p.box(307,71,938,16,[0x242830,0x88868a])
            for x in [316.0,1230.0] {
                let end = x < 600 ? x+19 : x-19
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
        p.shape([174,0,1130,0,1400,23,1400,225,110,225],[0x78848b,0x070c11,0x272d34,0x525960])
        p.shape([185,12,1120,12,1400,35,1400,213,130,213],[0x05080b,0x34393f,0x484c50])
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

    private func dial(_ p: Paint, x: Double, y: Double, r: Double, fraction: Double, title: String) {
        let dark = run.profile == .e231
        let ink = dark ? 0xf1efdc : 0x102f32
        p.disc(x,y,r+3,dark ? metal : [0x0b1523])
        p.disc(x,y,r,dark ? [0x0a1013,0x242b2f] : [0x83ddbb,0xc6ffe0])
        for i in 0...28 {
            let a = (135+Double(i)*270/28)*Double.pi/180
            let major = i%4 == 0
            let t = r*(major ? 0.84 : 0.92)
            var line = Path()
            line.move(to:CGPoint(x:x+t*cos(a),y:y+t*sin(a)))
            line.addLine(to:CGPoint(x:x+r*cos(a),y:y+r*sin(a)))
            p.g.stroke(line,with:.color(p.color(ink)),lineWidth:major ? 1.8 : 0.8)
            if major && r > 40 {
                p.label(String(i*5),x+r*0.69*cos(a),y+r*0.69*sin(a),10,ink)
            }
        }
        let a = (135+min(1,max(0,fraction))*270)*Double.pi/180
        p.label(title,x,y+r*0.46,r > 40 ? 11 : 8,ink)
        p.shape([x-3*sin(a),y+3*cos(a),x+r*0.92*cos(a),y+r*0.92*sin(a),x+3*sin(a),y-3*cos(a)],[ink])
        p.disc(x,y,3.5,[ink])
    }

    private func cluster(_ p: Paint) {
        p.shape([207,15,471,15,458,202,156,202],[0x040608,0x131922,0x63717a])
        p.box(205,24,249,171,[0x020508,0x151c26],5)
        p.box(213,32,233,155,[0x17283c,0x35435a])
        dial(p,x:246,y:62,r:23,fraction:Double(max(0,run.step))/5,title:"力行")
        dial(p,x:304,y:62,r:23,fraction:Double(max(0,-run.step))/8,title:"制動")
        let speed = run.speed*3.6
        dial(p,x:386,y:129,r:51,fraction:speed/140,title:"km/h")
        p.box(338,39,48,30,[run.step < 0 ? 0xba4526 : 0x22574d])
        p.label(run.notch.label,362,54,23)
        for i in 0..<5 {
            p.box(391+Double(i)*10,39,8,30,[i < run.step ? 0xa7e96b : 0x10192a])
        }
        for i in 1...8 {
            p.box(224,179-Double(i)*10,34,8,[i <= -run.step ? 0xff864d : 0x172131])
        }
        p.label("B",241,177,10)
        p.label(String(Int(speed.rounded())),295,130,36,0xc2ffe1)
        p.label("km/h",294,159,13)
    }

    private func monitors(_ p: Paint) {
        p.box(582,24,254,170,[0x05080b,0x1b2127,0x090e14],5)
        p.box(594,36,230,146,[0x182641,0x435878])
        p.label(run.profile == .e235 ? "INTEROS" : "TIMS",634,49,15)
        p.label(String(format:"経過 %02d:%02d",run.tick/3600,run.tick/60%60),767,49,14)
        p.box(598,61,222,64,[0x566d90,0x344865])
        p.label(run.remaining < 0 ? "目標超過" : "停止目標まで",709,74,14)
        p.label(String(format:"%.1f m",abs(run.remaining)),709,102,29,run.remaining < 0 ? 0xffb268 : 0xffffff)
        p.box(598,125,222,4,[0x142338])
        p.box(598,125,222*min(1,max(0,run.position/PracticeRun.target)),4,[0x9ee6cc])
        p.label(String(format:"%+.2f m/s²",run.acceleration),665,143,16)
        p.label(run.notch.label,787,144,21)
        for (i,s) in ["試験線","左ホーム","±25 m"].enumerated() {
            let x = 598+Double(i)*75
            p.box(x,157,72,21,[0x657da1,0x293c58])
            p.label(s,x+36,167,12)
        }

        p.shape([1080,25,1374,44,1398,210,1068,201],[0x05070a,0x202930,0x080b0e])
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
