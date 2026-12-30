import CoreImage.CIFilterBuiltins
import TrainSimLink
import Combine
import SwiftUI
import TrainSimCore
import TrainSimDrive
import TrainSimSound
import TrainSimGraphics
import TrainSimViewModel3D

// Replay identical fixed-step inputs and traffic for GPU comparisons.
#if DEBUG
private let replayLight = Int(ProcessInfo.processInfo.environment["M3_REPLAY_LIGHT"] ?? "") ?? 3
private let benchmark = ProcessInfo.processInfo.environment["M3_DRIVE_BENCH"] == "1"
#else
private let replayLight = 3
private let benchmark = false
#endif

@main
struct TrainSimMacApp: App {
    var body: some Scene {
        Window("Train-Sim  •  大船〜東京", id: "practice") {
            Cab().frame(minWidth: 780, minHeight: 530)
        }.defaultSize(width: 1160, height: 740)
        .commands {
            CommandGroup(after: .help) {
                Link("線路・ホーム地図データ © OpenStreetMap contributors",
                     destination: URL(string: "https://www.openstreetmap.org/copyright")!)
            }
        }
    }
}

@MainActor private final class ScreenReference {
    weak var view: NSView?
    var inset: Double? {
        guard let view, let window = view.window, let screen = window.screen else { return nil }
        let rect = window.convertToScreen(view.convert(view.bounds,to:nil))
        guard rect.width > 0 else { return nil }
        return max(0,screen.frame.maxY-rect.maxY)/rect.width
    }
}

private struct TrackSurface: NSViewRepresentable {
    let reference: ScreenReference
    let meters: Double
    let lateral: Double
    let scale: Double
    let lighting: CabLighting
    let console: Console
    final class Coordinator {
        var key = ""
        var panelKey = ""
        var panel: CGImage?
    }
    func makeCoordinator() -> Coordinator { Coordinator() }
    @Binding var errorMessage: String?

    func makeNSView(context: Context) -> PracticeView {
        let view = PracticeView(frame: .zero, device: nil)
        reference.view = view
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
        if benchmark {
            let seconds = Double(console.run.tick) * PracticeRun.dt
            view.glassClock = { _ in 196 + seconds - 50 }
        }
        view.occupied = console.run.protection.displayState
        view.line = console.run.line
        view.cabSpeed = Float(console.run.speed)
        view.meters = meters
        let run = console.run
        let key = "\(run.destination)-\(run.departure)-\(run.line)-\(run.profile)-\(run.tick/3)-\(run.doorsOpen)-\(run.step)-\(console.cars.count)"
        let changed = context.coordinator.key != key
        do {
            try view.configureCab(console.style, lighting:lighting, step:run.step, scale:scale,
                                  display:changed ? console.image(context.coordinator) : nil)
            context.coordinator.key = key
        } catch {
            let message = error.localizedDescription
            Task { @MainActor in errorMessage = message }
        }
    }
}

private struct Cab: View {
    @AppStorage("cabOffsetCM") private var offsetCM = 65.0
    @State private var rainAudio = RainAudio()
    @State private var audioUnavailable = false
    @AppStorage("runningSoundEnabled") private var runningSound = true
    @AppStorage("rainSoundEnabled") private var rainSoundEnabled = true
    @AppStorage("cabLightCode") private var lightCode = 0
    private var lighting: CabLighting { CabLighting(benchmark ? replayLight : lightCode) }
    @State private var formation = Formation.main
    @State private var link = CabLink()
    @State private var pad = CabLink(viewport: true)
    @State private var guide = false
    @State private var reference = ScreenReference()
    @State private var showInterior = false
    @State private var windowAspect = 2.0
    @State private var epoch = 0.0
    @State private var lastSent = 0.0
    @State private var displayMeters = 0.0
    @State private var following = false
    @State private var stationHold = false
    @State private var run = PracticeRun()
    @State private var clock = FrameClock()
    @State private var lastTime: TimeInterval?
    @State private var pauseReason: String?
    @State private var errorMessage: String?
    @State private var previous: String?
    @State private var scheduled = true
    @State private var proposedHour: Int?

    private func timeLabel(_ elapsed: Double) -> String {
        let seconds = lighting.hour * 3600 + Int(elapsed)
        return (seconds >= 86400 ? "翌 " : "") + String(format:"%02d:%02d:%02d",
            seconds / 3600 % 24, seconds / 60 % 60, seconds % 60)
    }

    private var arrivalSummary: String? {
        guard scheduled, let delta = run.arrivalDelta else { return nil }
        let timing = delta < 0 ? "早着" : (delta > 0 ? "遅着" : "定時")
        return String(format:"%@ %.1f秒",timing,abs(delta)) + (abs(delta) <= 5 ? "（目安内）" : "")
    }

    private var modeMenu: some View {
        Menu {
            Button("練習ダイヤ") { scheduled = true; previous = nil; focused = true }
            Button("フリー走行") { scheduled = false; previous = nil; focused = true }
            Divider()
            Text(run.journey.rawValue + "　発 " + timeLabel(0))
            Text(run.destination + "着 " + timeLabel(Double(run.scheduledSeconds)) + "（練習用）")
        } label: {
            Text(scheduled ? "練習ダイヤ" : "フリー走行").bold().foregroundStyle(accent)
        }.fixedSize().disabled(!run.inputs.isEmpty || run.result != nil)
    }
    @FocusState private var focused: Bool
    private let timer = Timer.publish(every: 1.0 / 60, on: .main, in: .common).autoconnect()
    private let accent = Color(red: 0.30, green: 0.91, blue: 0.79)
    @State private var choosingRoute = false
    private var active: Bool { !choosingRoute && run.result == nil && pauseReason == nil && errorMessage == nil }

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
        displayMeters = run.origin
        link.synchronizeHandle(step: 0, held: false)
        if let result = run.result { previous = resultText(result) + (arrivalSummary.map { "　" + $0 } ?? "") }
        run = PracticeRun(profile: run.profile, line: run.line, stop: run.restartedStop, following: following, stationHold: stationHold, journey: run.journey)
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

    #if DEBUG
    private let surveyLine = ProcessInfo.processInfo.environment["M4513_LINE"]
    private var checkpoints: [Int] {
        if surveyLine == "JT_A5_FULL" || surveyLine == "JO_A5_FULL" {
            return Array(stride(from: 9200, through: 9850, by: 10))
        }
        if surveyLine == "JT_A4_FULL" || surveyLine == "JO_A4_FULL" {
            let line = Array(stride(from: 5350, through: 9600, by: 100))
            let bridge = Array(stride(from: 5660, through: 6020, by: 10))
            let road = Array(stride(from: 6730, through: 6840, by: 10))
            let freight = Array(stride(from: 9090, through: 9450, by: 20))
            let sites = [5350, 5360, 5370, 6470, 6500, 6520, 6529, 6700, 6800, 7145, 7910, 7940, 7960, 8780, 8810, 8820, 9069, 9290, 9440, 9600]
            return Set(line + bridge + road + freight + sites).sorted()
        }
        if surveyLine == "JT_STRUCTURE_FULL" || surveyLine == "JO_STRUCTURE_FULL" {
            let bridge = Array(stride(from: 4900, through: 5100, by: 5))
            return [0, 15, 38, 280, 850, 2450, 3000, 3750, 4400] + bridge + [5140, 5200, 5290, 5340]
        }
        if surveyLine == "JT_A3_FULL" || surveyLine == "JO_A3_FULL" {
            let station = Array(stride(from: 4980, through: 5420, by: 5))
            let details = Array(stride(from: 5172, through: 5264, by: 2))
            let seam = Array(5328...5365)
            return Set(station + details + seam + [5039,5047,5157,5221,5376]).sorted()
        }
        if surveyLine == "JT_A2_ENTRY_FULL" || surveyLine == "JO_A2_ENTRY_FULL" {
            let approach = Array(stride(from: 2900, through: 4400, by: 50))
            let toyoda = Array(stride(from: 3700, through: 3870, by: 10))
            let station = Array(stride(from: 4400, through: 5200, by: 10))
            let sites = [3791,3842,4452,4581,4641,4772,4826,4838,4892,4902,4958,4975,5039,5047,5064,5157]
            return Set(approach + toyoda + station + sites).sorted()
        }
        if surveyLine == "JT_A2_RING_FULL" || surveyLine == "JO_A2_RING_FULL" {
            let hills = Array(stride(from: 1600, through: 2450, by: 25))
            let approach = Array(stride(from: 2450, through: 2900, by: 5))
            return Set(hills + approach + [2542,2702,2762,2833,2838]).sorted()
        }
        if surveyLine == "JT_A2_BRIDGES_FULL" || surveyLine == "JO_A2_BRIDGES_FULL" {
            let overview = stride(from: 480, through: 2480, by: 50)
            let crossings = Array(stride(from: 1100, through: 1380, by: 10))
                + Array(stride(from: 1840, through: 2080, by: 10))
            return Set(Array(overview) + crossings + [607,755,932,1030,1140,1316,1412,1575,1912,1944,1976,2008]).sorted()
        }
        if surveyLine == "JT_A2_EXIT_FULL" || surveyLine == "JO_A2_EXIT_FULL" {
            let sites = [32,39,41,82,93,96,105,132,138,153,164,194,232,237,322,328,354,378]
            return Set(Array(stride(from: 0, through: 480, by: 5)) + sites).sorted()
        }
        if surveyLine == "JT_A1_FULL" || surveyLine == "JO_A1_FULL" {
            let sites = surveyLine == "JT_A1_FULL" ? [27,39,41,46,164,272,284,322] : [38,80,96,164,272,284,322]
            return Set(Array(stride(from: 0, through: 325, by: 5)) + sites).sorted()
        }
        // Each line has its own metre axis from Ofuna. Include stops between ticks.
        if surveyLine == "JT_FULL" || surveyLine == "JO_FULL" {
            let stops = surveyLine == "JT_FULL"
                ? [5350,17392,27794,39438,44283,46145]
                : [5350,9600,14671,17598,29740,32395,38846,42474,47211,49133]
            return Set(Array(stride(from: 0, through: stops.last!, by: 100)) + stops).sorted()
        }
        // Measured from each line's Yokohama stop, including the final partial interval.
        if surveyLine == "JK_100" { return Array(stride(from: 17394, to: 24557, by: 100)) + [24557] }
        if surveyLine == "JO_100" { return Array(stride(from: 17598, to: 29740, by: 100)) + [29740] }
        if surveyLine == "JK_HAMA" { return [42730,43070,43420,43995] }
        if surveyLine == "JK_SHIBA" { return [39130,40015,40490,40780,41310] }
        if surveyLine == "JK_OI" { return [36595,36994,37148] }
        if surveyLine == "JK_TAMA" { return [27495,28345,31405] }
        if surveyLine == "JT_FREIGHT" { return [25070,25470,27450] }
        if surveyLine == "JT_BRIDGES" { return [20290,22270] }

        if surveyLine == "JT_ISLANDS" { return [16985,39190] }
        if surveyLine == "JT_STATIONS" { return [17750,27750] }
        if surveyLine == "JT_PLATEAU" { return [43690,44415] }
        if surveyLine == "JO" { return [17598,21200,25690,25855,26400,27800,29450,29620,31050,31900,32300,33500,36000,38500,39850,40100,40250,40450,40800,41100,41210,41350,41650,41800,42100,42700,43400,46900,48800,49100] }
        if surveyLine == "JK_FLYOVER" { return [39375,39760,40065,40260,40440,40540,40615,40780,41010,41460] }
        if surveyLine == "JT_CLEARANCE" { return [38170,39250,40490,43690,43950,44170,44340,44415,44600,45620,45710,45785] }
        if surveyLine == "JK" { return [17394,18920,21137,24435,27665,31602,34727,36766,39248,40069,41436,42887,44139,45208,46023,46140] }
        if surveyLine == "JO_TOKYO" { return [48660,48730,48795,48815,48860,48960,49090,49126] }
        if surveyLine == "JT_SHINAGAWA" { return [38850,38990,39042,39080,39118,39145,39190,39255,39310,39385,39430,39480] }
        if surveyLine == "JT_TOKYO" { return [45630,45705,45748,45812,45837,45895,46000,46138] }
        if surveyLine == "JO_SHINAGAWA" { return [41870,41945,42060,42130,42152,42195,42250,42315,42360,42410,42465,42540,42650,42765] }
        if surveyLine == "JO_STATIONS" { return [31950,32035,32120,32290,32370,36750,37050,37500,38200,38440,38505,38670,38820,41160,41670,41920,42060,42180,42390] }
        if surveyLine == "FIX" { return [5355,5590,6710,9250,14450,17480,18950,19400,20290,21730,22300,23700,24150,25120,25350,25500] }
        if surveyLine == "FIXJO" { return [5370,6650,9380,14400,17580,19460,20420,28800,29450] }
        if surveyLine == "BRIDGE" { return [38000,38090,38130,38160,38190,38210,38230,38250,38280,38350,38500,38700,38920] }
        if surveyLine == "YARD" { return [39560,39670,39770,39825,39885,40030,40190,40210,40330,40500,40750] }
        if surveyLine == "NORTH" { return [18680,19715,22960,23980,27470,30700,38120,38760,39560,39670,40210,40950,43050,43700,43800,44650,44900,45730] }
        if surveyLine == "TRAFFIC" { return [29210,35890,42570] }
        if surveyLine == "JT" { return [16895,16954,16985,17038,17435,17472] }
        if surveyLine == "YU" { return [9920,10170,10225,10241,11194,11240] }
        if surveyLine == "TU" { return [5620,7060,8960,10050,10145,10190,10200,10395,10438,10710,11010,11860,15450,16190,21800,33600,41600] }
        return [5100, 6200, 9100, 11150, 13700, 15000, 17150, 17590, 23600, 27590, 28430, 31520, 36630, 39200, 41390, 44070, 45160, 45600, 45628, 45705, 45740, 45940, 46125]
    }
    private let checkRoute = ProcessInfo.processInfo.environment["M458_CHECK"] == "1"
    @State private var surveyFrame = 0
    private let survey = ProcessInfo.processInfo.environment["M454_SURVEY"] == "1"
    #endif
    private var renderingDistance: Double {
        #if DEBUG
        if checkRoute { return Double(checkpoints[min(surveyFrame,checkpoints.count-1)]) }
        if survey {
            let anchors = [880, 5100, 5800, 8900, 10800, 13700, 15000, 17150]
            return Double(anchors[min(surveyFrame / 180, anchors.count-1)]) + Double(surveyFrame % 180)*0.4
        }
        #endif
        return pad.phase == .driving ? displayMeters : run.position
    }

    private func update() {
        #if DEBUG
        if survey || checkRoute {
            guard !PracticeView.routeProfiles.isEmpty else { return }
            if surveyFrame == 0 {
                NSApplication.shared.activate(ignoringOtherApps:true)
                NSApplication.shared.windows.first(where: { $0.canBecomeKey })?.makeKeyAndOrderFront(nil)
            }
            if let view = reference.view as? PracticeView {
                view.isPaused = true
                view.enableSetNeedsDisplay = false
                view.meters = renderingDistance
                if checkRoute {
                    let jo = ["JO_A5_FULL","JO_A4_FULL","JO_STRUCTURE_FULL","JO_A3_FULL","JO_A2_ENTRY_FULL","JO_A2_RING_FULL","JO_A2_BRIDGES_FULL","JO_A2_EXIT_FULL","JO_A1_FULL","JO_FULL","JO_100","JO_TOKYO","JO_SHINAGAWA","JO_STATIONS","FIXJO","JO","YU"]
                    view.line = (surveyLine == "JK_100" || surveyLine == "JK" || surveyLine == "JK_FLYOVER" || surveyLine == "JK_TAMA" || surveyLine == "JK_OI" || surveyLine == "JK_SHIBA" || surveyLine == "JK_HAMA") ? .keihin : jo.contains(surveyLine ?? "") ? .yokosuka : .tokaido
                    if surveyLine?.hasSuffix("_FULL") == true || surveyLine == "JK_100" || surveyLine == "JO_100" || surveyLine == "TRAFFIC" || surveyLine == "NORTH" || surveyLine == "YARD" || surveyLine == "BRIDGE" { view.glassClock = { _ in 1000 } }
                    view.checkpoint = checkpoints[surveyFrame]
                }
                view.draw()
            }
            surveyFrame += 1
            if surveyFrame >= (checkRoute ? checkpoints.count : 1440) { NSApplication.shared.terminate(nil) }
            return
        }
        #endif
        if benchmark && !PracticeView.routeProfiles.isEmpty {
            if run.tick == 0 {
                NSApplication.shared.activate(ignoringOtherApps: true)
                var moving = PracticeRun()
                moving.select(5)
                while Double(moving.tick)*PracticeRun.dt < 50 {
                    moving.advance(route: PracticeView.routeProfiles, cars: 10)
                }
                run = moving
                lastTime = nil
            }
            if Double(run.tick)*PracticeRun.dt >= 68 { NSApplication.shared.terminate(nil) }
            run.advance(route: PracticeView.routeProfiles, cars: 10)
            return
        }
        guard active else { return }
        if run.position == run.origin && run.step == 0 && run.inputs.isEmpty {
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
        let cars = formation.cars(run.profile).count
        let route = PracticeView.profiles(for: run.line)
        guard !route.isEmpty else { return }
        for _ in 0..<ticks { run.advance(route: route, cars: cars) }
    }

    private func syncWindow() {
        guard pad.phase == .driving else { return }
        let now = ProcessInfo.processInfo.systemUptime
        if now - lastSent >= 0.030 {
            let style: CabStyle = switch run.profile { case .e231: .e231; case .e233, .e2331000: .e233; case .e235: .e235 }
            if let inset = reference.inset { pad.publishInset(inset) }
            pad.publish(WindowSample(time:now, meters:run.position, lateral:offsetCM / -100,
                                     aspect:windowAspect, epoch:epoch, speed:active ? run.speed : 0, style:style, lighting:UInt8(lighting.code), line:run.line, occupied:run.protection.displayState))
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
            if run.doorsOpen {
                Text((run.platformLeft ? "左側開扉" : "右側開扉") + (run.result == nil ? "　閉扉まで \(run.doorSeconds)秒" : ""))
                    .foregroundStyle(.yellow).monospacedDigit()
            }
            if run.protection.requiresReset {
                Button(run.protection.aspect == .stop ? "開通待ち" : run.step == -8 ? "ATS-P 復帰" : "B8で復帰") {
                    run.resetATS()
                }.disabled(!active || !run.canResetATS)
            }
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
                Text(run.line.name + "　運転結果").foregroundStyle(accent)
                Text(resultText(result)).font(.largeTitle.bold())
                if let previous { Text("前回  " + previous) }
                Text(String(format: "走行時間 %.1f 秒  ·  操作 %d 回",
                            SimulationClock.seconds(at: run.arrivalTick ?? run.tick), run.inputs.count))
                if scheduled, let tick = run.departureTick {
                    Text(run.journey.rawValue + "　予定発 " + timeLabel(0) + "　実績 " + timeLabel(SimulationClock.seconds(at:tick)))
                }
                if let summary = arrivalSummary, let tick = run.arrivalTick {
                    Text(run.destination + "　予定着 " + timeLabel(Double(run.scheduledSeconds)) +
                         "　実績 " + timeLabel(SimulationClock.seconds(at:tick)))
                    Text(summary).foregroundStyle(accent)
                }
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
                modeMenu
                padControls
                Button {
                    lastTime = nil
                    choosingRoute = true
                } label: {
                    Label(run.line.name + "　" + run.journey.rawValue, systemImage: "map").bold()
                }.fixedSize().keyboardShortcut("l", modifiers: .command)
                .help("路線・区間を変更（⌘L）")
                Spacer()
                Menu {
                    Toggle(run.line == .keihin ? "D-ATC 非常停止（訓練）" : "特殊信号発光機を作動（訓練）",isOn:$run.specialActive)
                    if let telegram = run.protection.received {
                        Text(String(format:"ATS-P 受信 %d回　目標 %.0f m・%.0f km/h",run.protection.count,telegram.target,telegram.speed))
                    }
                    Toggle("走行音・環境音",isOn:$runningSound)
                    Toggle("雨音・ワイパー音",isOn:$rainSoundEnabled)
                    if audioUnavailable { Text("音声出力を開始できません") }
                    Divider()
                    Picker("時刻",selection:Binding(get:{lighting.hour},set:{ hour in
                        if scheduled && !run.inputs.isEmpty && hour != lighting.hour {
                            if active { togglePause() }
                            proposedHour = hour
                        } else {
                            lightCode = 16*lighting.sky + (CabLighting.hours.firstIndex(of:hour) ?? 0)
                            focused = true
                        }
                    })) {
                        ForEach(CabLighting.hours.sorted(),id:\.self) { hour in
                            Text(String(format:"%02d:00",hour)).tag(hour)
                        }
                    }
                    .disabled(run.result != nil)
                    Picker("天候",selection:Binding(get:{lighting.sky},set:{ sky in
                        lightCode = 16*sky + lighting.code%16
                        focused = true
                    })) {
                        ForEach(CabLighting.weather.indices,id:\.self) { i in
                            Text(CabLighting.weather[i]).tag(i)
                        }
                    }
                } label: {
                    Text(timeLabel(SimulationClock.seconds(at:run.arrivalTick ?? run.tick)) + " " + CabLighting.weather[lighting.sky])
                        .monospacedDigit()
                }.fixedSize().help("時刻と天候")
                Menu {
                    Button("運転室を見学…") {
                        if active { togglePause() }
                        showInterior = true
                    }
                    Divider()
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
                .disabled(run.line == .keihin || (run.result == nil && !run.inputs.isEmpty))
                Menu {
                    ForEach(run.line == .yokosuka ? [TrainProfile.e235] : TrainProfile.suburban, id: \.self) { profile in
                        Button(profile.rawValue) {
                            if profile != run.profile {
                                run = PracticeRun(profile: profile, line: run.line, stop: run.restartedStop, following: following, stationHold: stationHold, journey: run.journey)
                                previous = nil
                                reset()
                            }
                        }
                    }
                } label: { Text(run.profile.rawValue) }
                .fixedSize()
                .disabled(run.line == .keihin || (run.result == nil && !run.inputs.isEmpty))
                .help("車両変更は出発前または結果表示中。Rで初期位置へ戻ります")
                Menu {
                    Button("通常") { stationHold = false; following = false; reset() }
                    Button(run.line == .keihin ? "東神奈川手前で進路未開通（開始120秒後に開通）" : run.journey.viaKosugi && run.origin >= 17598 ? (run.origin >= 38790 ? "東京出発停止" : "西大井出発停止") : run.origin > 0 ? (run.journey == .tokyo ? "東京出発停止" : run.journey == .shinagawa ? "品川出発停止" : run.journey.includesKawasaki ? "川崎出発停止" : "横浜出発停止") : "戸塚出発停止") { stationHold = true; following = false; reset() }
                    Button("先行列車あり（仮想）") { stationHold = false; following = true; reset() }
                } label: { Text(stationHold ? (run.line == .keihin ? "進路未開通" : "出発停止") : following ? "先行あり" : "通常") }
                .disabled(run.result == nil && !run.inputs.isEmpty)
                Text(run.line == .keihin ? "D-ATC " + run.protection.status : run.specialActive ? "特発作動" : "ATS-P " + run.protection.status + "　" + run.protection.next + " " + run.protection.aspect.rawValue)
                    .font(.caption).foregroundStyle(run.protection.braking ? Color.red : run.protection.warning ? Color.orange : Color.primary)
                if link.phase == .searching {
                    Text("iPhoneでQRを読み取り").foregroundStyle(accent)
                } else if !link.message.isEmpty {
                    Text(link.message).font(.caption)
                } else if link.phase == .driving {
                    Text("iPhone 操作中").foregroundStyle(accent)
                } else {
                    Text((scheduled ? run.destination + "着 " + timeLabel(Double(run.scheduledSeconds)) + "　" : "") +
                         "上限 \(run.protection.limit) km/h")
                        .font(.caption.monospacedDigit()).lineLimit(1)
                        .foregroundStyle(run.speed*3.6 > Double(run.protection.limit) ? Color.orange : Color.secondary)
                        .help("練習用の仮設定です。実際のダイヤや速度制限とは異なります。")
                }
            }.padding(.horizontal, 20).padding(.vertical, 12)
            GeometryReader { geo in
                let height = CabShell.consoleHeight(width:geo.size.width, availableHeight:geo.size.height)
                let front = max(1,geo.size.height-height)
                ZStack(alignment:.top) {
                    TrackSurface(reference:reference, meters:renderingDistance,
                                 lateral:offsetCM / -100, scale:geo.size.height/front,
                                 lighting:lighting, console:Console(run:run,hour:lighting.hour,cars:run.line == .keihin ? Formation.commuterCars : formation.cars(run.profile)), errorMessage:$errorMessage)
                        .allowsHitTesting(false)
                    Color.clear.frame(height:front)
                        .onGeometryChange(for: Double.self) { Double($0.size.width / max(1,$0.size.height)) } action: {
                            windowAspect = $0
                        }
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
        .sheet(isPresented:$showInterior,onDismiss:{ focused = true }) {
            InteriorPreview(profile:run.profile)
        }
        .alert("フリー走行に切り替えますか？",isPresented: Binding(
            get: { proposedHour != nil }, set: { if !$0 { proposedHour = nil } }
        ), presenting: proposedHour) { hour in
            Button("フリー走行に切替えて続行") {
                scheduled = false
                previous = nil
                lightCode = lighting.sky*16 + (CabLighting.hours.firstIndex(of:hour) ?? 0)
                focused = true
            }
            Button("キャンセル",role:.cancel) { focused = true }
        } message: { _ in
            Text("時刻を変更すると、今回の到着時刻差は評価しません。走行時間は維持されます。再開にはスペースキーを押してください。")
        }
        .sheet(isPresented: $choosingRoute, onDismiss: {
            lastTime = nil
            focused = true
            if active { link.synchronizeHandle(step: run.step, held: false) }
        }) {
            RouteSelector(current: run.line, currentTrip: run.journey, commit: { line, trip in
                let stop: Double
                if line == .yokosuka {
                    guard let branch = PracticeView.yokosuka else { return false }
                    stop = branch.stop
                } else if line == .keihin {
                    guard let branch = PracticeView.keihin else { return false }
                    stop = branch.stop
                } else { stop = PracticeRun.target }
                stationHold = false
                following = false
                if run.line != line { formation = .main }
                let profile: TrainProfile = run.line == line ? run.profile : (line == .yokosuka ? .e235 : .e233)
                run = PracticeRun(profile: profile, line: line, stop: stop, journey: trip)
                previous = nil
                reset()
                return true
            })
        }
        .onAppear {
            focused = true
            #if DEBUG
            if checkRoute && (surveyLine == "JK_100" || surveyLine == "JK" || surveyLine == "JK_FLYOVER") {
                run = PracticeRun(line: .keihin)
                var sample = run
                sample.select(5)
                for _ in 0..<12000 {
                    sample.advance()
                    if sample.protection.braking && sample.speed < 18 { break }
                }
                let console = Console(run:sample,hour:7,cars:Formation.commuterCars)
                if let image = console.image(TrackSurface.Coordinator()) {
                    try? NSBitmapImageRep(cgImage:image).representation(using:.png,properties:[:])?.write(to:URL(fileURLWithPath:"JK-panel.png"))
                }
            }
            if benchmark || survey || checkRoute { return }
            #endif
            choosingRoute = true
        }
        .onChange(of:runningSound || (lighting.sky == 2 && rainSoundEnabled),initial:true) { _, enabled in
            audioUnavailable = false
            if enabled {
                do { try rainAudio.start() }
                catch { audioUnavailable = true }
            } else { rainAudio.stop() }
        }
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
            let wasOpen = run.doorsOpen
            let left = run.platformLeft
            update()
            if runningSound && wasOpen != run.doorsOpen {
                let model: DoorModel = switch run.profile {
                case .e233: .e2333000
                case .e231: .e2311000
                case .e235: .e2351000
                case .e2331000: .e2331000
                }
                rainAudio.playDoor(open: run.doorsOpen, left: left, model: model)
            }
            syncWindow()
            let audible = runningSound && active
            let road = PracticeView.profiles(for: run.line)
            let index = Int(run.position + 50 - 3.45) // leading bogie centre
            let curvature = road.indices.contains(index) ? road[index].w : 0
            rainAudio.update(meters:run.position,speed:audible ? run.speed : 0,
                             step:audible ? run.effectiveStep : 0,series:run.profile == .e233 || run.profile == .e2331000 ? 0 : (run.profile == .e235 ? 1 : 2),
                             rain:lighting.sky == 2 && rainSoundEnabled,
                             effort:run.effort, branch:run.line == .yokosuka, enabled:audible,
                             passing:(reference.view as? PracticeView)?.passingLevels ?? .zero, curvature:curvature)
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
        .onDisappear { rainAudio.stop(); link.close(); pad.close() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didResignActiveNotification)) { _ in
            if active {
                pauseReason = "運転画面を離れたため一時停止"
                link.synchronizeHandle(step: run.step, held: true)
            }
        }
    }
}

private struct RouteSelector: View {
    typealias Trip = PracticeRun.Journey
    let current: PracticeLine
    let currentTrip: Trip
    let commit: (PracticeLine, Trip) -> Bool
    @Environment(\.dismiss) private var dismiss
    @State private var line: PracticeLine?
    @State private var trip: Trip = .local
    @State private var unavailable = false

    private func tint(_ route: PracticeLine) -> Color {
        route == .keihin ? .cyan : route == .tokaido ? .orange : .blue
    }

    private func choose(_ route: PracticeLine) {
        trip = route == .keihin ? .keihinTokyo : route == current ? currentTrip : .local
        line = route
        unavailable = false
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 22) {
            HStack {
                Button("路線選択") { line = nil; unavailable = false }
                    .buttonStyle(.plain).foregroundStyle(line == nil ? Color.primary : .secondary)
                Image(systemName: "chevron.right").foregroundStyle(.secondary)
                Text("区間選択").foregroundStyle(line == nil ? Color.secondary : .primary)
                Spacer()
                Button("キャンセル") { dismiss() }.keyboardShortcut(.cancelAction)
            }
            if let line {
                map(line)
            } else {
                Text("運転する路線を選択").font(.title.bold())
                ForEach(PracticeLine.allCases, id: \.self) { route in
                    Button {
                        choose(route)
                    } label: {
                        HStack(spacing: 16) {
                            RoundedRectangle(cornerRadius: 3).fill(tint(route)).frame(width: 6, height: 48)
                            VStack(alignment: .leading, spacing: 6) {
                                Text(route.name).font(.title2.bold())
                                Text(route == .keihin ? "横浜 → 川崎 → 品川 → 東京　各駅停車" : route == .tokaido ? "大船 → 横浜 → 品川 → 東京" : "大船 → 横浜 → 武蔵小杉 → 品川 → 東京")
                                    .foregroundStyle(.secondary)
                            }
                            Spacer()
                            Image(systemName: "chevron.right")
                        }.padding(18).background(.white.opacity(0.065), in: RoundedRectangle(cornerRadius: 12))
                    }.buttonStyle(.plain)
                }
            }
            Spacer(minLength: 0)
        }.padding(28).frame(width: 890, height: 510)
            .background(Color(red: 0.055, green: 0.084, blue: 0.12))
            .preferredColorScheme(.dark)
    }

    private func map(_ route: PracticeLine) -> some View {
        let east = route == .tokaido
        let jk = route == .keihin
        let stations = jk ? PracticeRun.keihinStops.map(\.name) : east ? ["大船","戸塚","横浜","川崎","品川","新橋","東京"] : ["大船","戸塚","東戸塚","保土ケ谷","横浜","新川崎","武蔵小杉","西大井","品川","新橋","東京"]
        let legs: [Trip] = jk ? [.keihinTokyo] : east ? [.local,.north,.kawasaki,.shinagawa,.tokyo] : [.local,.north,.east,.hodogaya,.joYokohama,.joShinKawasaki,.joKosugi,.joNishiOi,.joShinagawa,.joShimbashi]
        let through: [Trip] = east ? [.through,.toKawasaki,.toShinagawa,.toTokyo] : [.through,.joThrough]
        let start = legs.firstIndex(of: trip) ?? 0
        let end = jk ? stations.count - 1 : east ? (trip.includesTokyo ? 6 : trip.includesShinagawa ? 4 : trip.includesKawasaki ? 3 : trip == .local ? 1 : 2) : (trip.viaKosugi ? 10 : trip == .local ? 1 : 4)
        let color = tint(route)
        return VStack(alignment: .leading, spacing: 16) {
            Text(route.name).font(.title.bold()).foregroundStyle(color)
            Text(jk ? "横浜から東京まで全15駅　10両編成・各駅停車" : "路線図で出発駅を選ぶか、下の運転区間を選択してください。").foregroundStyle(.secondary)
            HStack(spacing: 0) {
                ForEach(stations.indices, id: \.self) { i in
                    Button {
                        if legs.indices.contains(i) { trip = legs[i] }
                    } label: {
                        VStack(spacing: 7) {
                            HStack(spacing: 0) {
                                Rectangle().fill(i == 0 ? Color.clear : i > start && i <= end ? color : .gray.opacity(0.4))
                                Rectangle().fill(i == stations.count-1 ? Color.clear : i >= start && i < end ? color : .gray.opacity(0.4))
                            }.frame(height: 5).frame(height: 24)
                                .overlay {
                                    Circle().fill(i == start || i == end ? color : Color.black)
                                        .stroke(i >= start && i <= end ? color : .gray, lineWidth: 3)
                                        .frame(width: 14, height: 14)
                                }
                            Text(stations[i]).bold().font(jk ? .caption : .body).frame(height: jk ? 46 : 22)
                            Text(i == start ? "出発" : i == end ? "到着" : " ").font(.caption).foregroundStyle(color)
                        }.contentShape(Rectangle())
                    }.buttonStyle(.plain).disabled(i >= legs.count)
                }
            }
            if jk {
                Text("品川は左側、その他の到着駅は右側が開きます。").foregroundStyle(.secondary)
            } else {
                options("区間", legs, color)
                options("通し", through, color)
            }
            Divider()
            HStack {
                Text(trip.rawValue).font(.title3.bold())
                Spacer()
                if unavailable { Text("路線データを確認中です。再度お試しください。").font(.caption) }
                Button("運転開始") {
                    if commit(route, trip) { dismiss() } else { unavailable = true }
                }.buttonStyle(.borderedProminent).controlSize(.large).keyboardShortcut(.defaultAction)
            }
        }
    }

    private func options(_ title: String, _ trips: [Trip], _ color: Color) -> some View {
        HStack(spacing: 6) {
            Text(title).foregroundStyle(.secondary).frame(width: 34)
            LazyVGrid(columns: Array(repeating: GridItem(.flexible()), count: 5)) {
            ForEach(trips, id: \.self) { item in
                Button(item.rawValue) { trip = item }
                    .buttonStyle(.bordered).tint(trip == item ? color : .gray)
                    .font(.system(size: 12)).fixedSize()
            }
            }
        }
    }
}

private struct InteriorPreview: View {
    let profile: TrainProfile
    @State private var driver = true
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        let style: CabShell.WindowStyle = switch profile {
        case .e231: .e231
        case .e233, .e2331000: .e233
        case .e235: .e235
        }
        VStack(spacing:12) {
            HStack {
                Text(profile.rawValue).bold()
                Spacer()
                Picker("視点",selection:$driver) {
                    Text("客室側").tag(false)
                    Text("運転席").tag(true)
                }.labelsHidden().pickerStyle(.segmented).frame(width:200)
                Spacer()
                Button("閉じる") { dismiss() }.keyboardShortcut(.cancelAction)
            }
            if let image = CabShell.interior(style:style,driver:driver) {
                Image(decorative:image,scale:1).resizable().scaledToFit()
            } else {
                Text("運転室の画像を読み込めませんでした")
            }
            Text("停車時の内装見本です。計器は見学用の固定表示です。")
                .font(.caption).foregroundStyle(.secondary)
        }
        .padding(16).frame(width:900)
    }
}

private typealias Paint = CabPaint

@MainActor private struct Console {
    let run: PracticeRun
    let hour: Int
    let cars: [Formation.Car]
    var arrival: ClosedRange<Double> { run.arrivalRange(cars: cars.count) }
    var style: CabShell.WindowStyle {
        switch run.profile {
        case .e231: .e231
        case .e233, .e2331000: .e233
        case .e235: .e235
        }
    }

    // The dial faces, formation diagram and lamps only change on state
    // transitions. Keep needles and numerical readouts at the original cadence.
    func image(_ cache: TrackSurface.Coordinator) -> CGImage? {
        let states = [run.speed > 0, run.acceleration > 0, run.acceleration < 0, run.effort > 0.001, run.effort < -0.001,
                      run.remaining > arrival.upperBound, run.remaining < arrival.lowerBound, run.stoppedTicks > 0, run.doorsOpen, run.protection.braking]
        let key = "\(run.destination)-\(run.departure)-\(run.line)-\(run.profile)-\(cars.count)-\(run.step)-\(states)"
        if cache.panel == nil || key != cache.panelKey {
            let renderer = ImageRenderer(content:panel(nil,background:true))
            renderer.scale = 2
            cache.panel = renderer.cgImage
            cache.panelKey = key
        }
        guard let base = cache.panel else { return nil }
        let renderer = ImageRenderer(content:panel(base,background:false))
        renderer.scale = 2
        return renderer.cgImage
    }

    private func panel(_ base: CGImage?, background: Bool) -> some View {
        Canvas { context, size in
            if let base {
                context.draw(Image(decorative:base,scale:2),in:CGRect(origin:.zero,size:size))
            }
            var left = context
            left.translateBy(x:-206,y:-26)
            var middle = context
            middle.translateBy(x:246-586,y:-26)
            if background {
                cluster(Paint(g:left))
                monitors(Paint(g:middle))
                context.translateBy(x:492,y:0)
                if run.line != .keihin { status(Paint(g:context)) }
            } else {
                instruments(Paint(g:left))
                readouts(Paint(g:middle))
                context.translateBy(x:492,y:0)
                let p = Paint(g:context)
                if run.line == .keihin { digitalPanel(p); return }
                let limit = Int(run.protection.pattern)
                p.label("ATS-P \(run.protection.status)  \(limit) km/h",123,155,11,run.protection.braking ? 0xffae64 : 0xd6ebff)
            }
        }.frame(width:738,height:168)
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
        if speed { return }
        let end = point(min(1,max(0,fraction)),r)
        var needle = Path()
        needle.move(to:CGPoint(x:x,y:y))
        needle.addLine(to:end)
        p.g.stroke(needle,with:.color(.white),lineWidth:speed ? 2.6 : 1.5)
        p.disc(x,y,speed ? 3 : 2,[0xf5f5ef])
        if !speed { p.label(unit,x+9,y+9,8) }
    }

    private func cluster(_ p: Paint) {
        p.box(206,26,246,168,[0x303e49])
        gauge(p,234,56,17,110/150,["0","50","100","150"],"V")
        gauge(p,284,56,17,0.75,["0",".5","1","1.5","2"],"kV")
        p.box(311,27,139,55,[0x344359,0x253346],3)
        let lamps = ["電源","力行","制動","停止","定速","故障"]
        let lit = [true,run.effectiveStep>0,run.effectiveStep<0,run.speed==0,false,false]
        for i in lamps.indices {
            let x = 315+Double(i)*22
            p.box(x,31,19,30,[lit[i] ? 0xacf19f : 0x151e29],2)
            p.label(lamps[i].map(String.init).joined(separator:"\n"),x+9.5,46,9,lit[i] ? 0x162521 : 0xc4cbd4)
        }
        p.label(run.notch.label,335,71,14,0xffdb95)

        for i in 1...8 {
            p.box(214,184-Double(i)*12,14,9,[i <= -run.effectiveStep ? 0xf39754 : 0x121918])
        }
        gauge(p,388,135,47,0,["0","20","40","60","80","100","120","140"],"km/h")
        p.label("km/h",429,182,10)
    }

    private func instruments(_ p: Paint) {
        p.label(String(format:"%+.2f m/s²",run.acceleration),399,71,10)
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
        let a = (145+250*min(1,max(0,speed/140)))*Double.pi/180
        var needle = Path()
        needle.move(to:CGPoint(x:388,y:135))
        needle.addLine(to:CGPoint(x:388+47*cos(a),y:135+47*sin(a)))
        p.g.stroke(needle,with:.color(.white),lineWidth:2.6)
        p.disc(388,135,3,[0xf5f5ef])
        if run.line == .keihin {
            let a = (145 + 250 * run.protection.pattern / 140) * Double.pi / 180
            p.disc(388+51*cos(a),135+51*sin(a),3,[run.protection.warning ? 0xffb443 : 0x65e2f8])
        }
        let over = speed > run.protection.pattern.nextUp
        p.label(String(Int(speed.rounded())),386,177,27,over ? 0xffab55 : 0xffffff)
        if over { p.label("超過",429,169,10,0xffab55) }
    }

    private func monitors(_ p: Paint) {
        p.box(586,26,246,168,[0x535153])
        p.label(run.profile == .e235 ? "INTEROS" : "TIMS",617,37,11,0xaee3a4)
        p.box(587,48,244,20,[0x686f79])
        p.label("運転情報",616,58,11,0xb0ebe8)
        p.label("\(cars.count)両  \(cars.filter(\.motor).count)M",683,58,10)
        p.box(587,68,244,58,[0x818d9e])
        p.label(run.destination,617,79,10)
        p.label(run.departure,808,79,10)
        p.box(606,94,202,2,[0x659761])
        p.label(run.platformLeft ? "左ホーム" : "右ホーム",800,114,10)
        p.box(587,126,244,42,[0x62686d])
        p.label("ドア",602,136,9)
        p.label(run.platformLeft ? "←" : "→",602,153,12)
        let w = min(25,208.0/Double(cars.count))
        for (i,car) in cars.enumerated() {
            let left = 618+Double(i)*w
            let state = Formation.indication(car, step: run.effectiveStep, acceleration: abs(run.effort) > 0.001 ? run.effort : 0, speed: run.speed)
            let fill = state == .power ? 0x9cdaea : state == .brake ? 0xffdb52 : 0x535357
            p.label(run.doorsOpen ? "開" : "閉",left+w/2,135,9,run.doorsOpen ? 0xffdb52 : 0xffffff)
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

    }

    private func readouts(_ p: Paint) {
        p.label(String(format:"%02d:%02d:%02d",(hour+Int(run.tick/216000))%24,Int(run.tick/3600%60),Int(run.tick/60%60)),702,37,12)
        p.label(String(format:"%.0f km/h",run.speed*3.6),791,37,11,run.speed*3.6 > Double(run.protection.limit) ? 0xff9c42 : 0xffffff)
        p.label(String(format:"%.3f km",run.position/1000),782,58,11)
        let x = 808-202*min(1,max(0,(run.position-run.previousStop)/(run.stop-run.previousStop)))
        p.shape([x-6,95,x,90,x+5,90,x+5,100,x,100],[0x9ce6ff])
        p.label(run.remaining < 0 ? "超過" : "残距離",622,114,11)
        p.label(String(format:"%.1f m",abs(run.remaining)),711,113,19)
    }

    private func digitalPanel(_ p: Paint) {
        let atc = run.protection.atc
        let ink = run.protection.braking ? 0xff775b : run.protection.warning ? 0xffd455 : 0x8ee9af
        p.box(0,0,246,168,[0x0d1825])
        p.box(0,0,246,22,[0x134a65])
        p.label("D-ATC",30,11,13)
        p.label("京浜東北線  北行",120,11,11)
        p.label(run.protection.status,216,11,12,ink)
        p.box(7,28,72,113,[0x172939])
        let rear = atc.leaderRear.map { $0 - run.position }
        let d = max(0,atc.target - run.position)
        for i in 0..<6 {
            let y = 121.0 - 15*Double(i)
            let track = Double(i)*200
            let occupied = rear.map { $0 >= track && $0 < track+200 } ?? false
            p.box(26,y,5,13,[occupied ? 0xff5751 : track < d ? 0x68eebd : 0x607180])
            p.label(String(i*200),54,y+6,8,0xbad1e3)
        }
        p.shape([18,133,28,119,38,133],[0x6acbfc])
        p.label("進路  m",43,36,9)
        p.label("照査速度",120,38,10,0xbdd5eb)
        p.label(String(Int(atc.allowed)),120,65,31,ink)
        p.label("km/h",120,88,10)
        p.label(atc.reason,198,38,11)
        p.label(String(format:"%.0f m",d),198,60,13)
        let brake = run.protection.braking
        p.box(160,77,78,21,[brake ? 0xb04228 : 0x223544],3)
        p.label(brake ? "ATC B" + String(atc.notch) : "制動解除",199,87,11)
        p.box(88,106,150,30,[0x203349],3)
        p.label(run.doorsOpen ? (run.platformLeft ? "左側開扉" : "右側開扉") :
            run.protection.warning ? "パターン接近" : "戸閉",163,121,13,ink)
        p.label("E233系1000番台",65,154,11,0x8bdafa)
        p.label(rear.map { String(format:"先行 %.0f m",$0) } ?? "各駅停車",183,154,11)
    }

    private func status(_ p: Paint) {
        p.box(0,0,246,168,[0x192e51,0x354a6c])
        let states = [("力行",run.effectiveStep>0),("惰行",run.effectiveStep==0 && run.speed>0),
                      ("制動",run.effectiveStep<0),("停止",run.speed==0),("走行",run.speed>0),
                      ("加速",run.acceleration>0),("減速",run.acceleration<0),
                      ("手前",run.remaining > arrival.upperBound),("範囲",arrival.contains(run.remaining)),("通過",run.remaining < arrival.lowerBound)]
        for (i,item) in states.enumerated() {
            let x = 10+Double(i%5)*46, y = i<5 ? 12.0 : 70.0
            p.box(x,y,42,51,[item.1 ? 0xbbe989 : 0x15233d])
            p.label(item.0.map(String.init).joined(separator:"\n"),x+21,y+25,15,item.1 ? 0x192c28 : 0xaabbd1)
        }
        p.label(run.doorsOpen ? (run.platformLeft ? "左側開扉" : "右側開扉") : run.stoppedTicks > 0 ? "停止確認中" : run.line == .keihin ? "E233系" : run.profile.rawValue,123,137,13)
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
