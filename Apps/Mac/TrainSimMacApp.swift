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
        Window("Train-Sim  •  大船 → 戸塚", id: "practice") {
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
        let key = "\(run.line)-\(run.profile)-\(run.tick/3)-\(run.step)-\(console.cars.count)"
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
            Text("大船発 " + timeLabel(0))
            Text("戸塚着 " + timeLabel(Double(run.line.goalSeconds)) + "（練習用）")
        } label: {
            Text(scheduled ? "練習ダイヤ" : "フリー走行").bold().foregroundStyle(accent)
        }.fixedSize().disabled(!run.inputs.isEmpty || run.result != nil)
    }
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
        if let result = run.result { previous = resultText(result) + (arrivalSummary.map { "　" + $0 } ?? "") }
        run = PracticeRun(profile: run.profile, line: run.line, stop: run.stop, following: following, stationHold: stationHold)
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
        let cars = formation.cars(run.profile).count
        let route = run.line == .tokaido ? PracticeView.routeProfiles : (PracticeView.yokosuka?.profiles ?? [])
        guard !route.isEmpty else { return }
        for _ in 0..<ticks { run.advance(route: route, cars: cars) }
    }

    private func syncWindow() {
        guard pad.phase == .driving else { return }
        let now = ProcessInfo.processInfo.systemUptime
        if now - lastSent >= 0.030 {
            let style: CabStyle = switch run.profile { case .e231: .e231; case .e233: .e233; case .e235: .e235 }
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
                    Text("大船　予定発 " + timeLabel(0) + "　実績 " + timeLabel(SimulationClock.seconds(at:tick)))
                }
                if let summary = arrivalSummary, let tick = run.arrivalTick {
                    Text("戸塚　予定着 " + timeLabel(Double(run.line.goalSeconds)) +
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
                Menu {
                    ForEach(PracticeLine.allCases, id: \.self) { line in
                        Button(line.name + "　大船 → 戸塚") {
                            guard line != run.line, let branch = PracticeView.yokosuka else { return }
                            run = PracticeRun(profile: line == .tokaido ? .e233 : .e235,
                                              line: line, stop: line == .tokaido ? PracticeRun.target : branch.stop)
                            formation = .main
                            previous = nil
                            reset()
                        }
                    }
                } label: { Text(run.line.name + "　大船 → 戸塚").bold() }
                .fixedSize()
                .disabled(run.result == nil && !run.inputs.isEmpty)
                .help("出発前または結果表示中に路線変更できます。Rで出発位置に戻ります")
                Spacer()
                Menu {
                    Toggle("特殊信号発光機を作動（訓練）",isOn:$run.specialActive)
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
                .disabled(run.result == nil && !run.inputs.isEmpty)
                Menu {
                    ForEach(run.line == .yokosuka ? [TrainProfile.e235] : TrainProfile.allCases, id: \.self) { profile in
                        Button(profile.rawValue) {
                            if profile != run.profile {
                                run = PracticeRun(profile: profile, line: run.line, stop: run.stop, following: following, stationHold: stationHold)
                                previous = nil
                                reset()
                            }
                        }
                    }
                } label: { Text(run.profile.rawValue) }
                .fixedSize()
                .disabled(run.result == nil && !run.inputs.isEmpty)
                .help("車両変更は出発前または結果表示中。Rで初期位置へ戻ります")
                Menu {
                    Button("通常") { stationHold = false; following = false; reset() }
                    Button("戸塚出発停止") { stationHold = true; following = false; reset() }
                    Button("先行列車あり（仮想）") { stationHold = false; following = true; reset() }
                } label: { Text(stationHold ? "出発停止" : following ? "先行あり" : "通常") }
                .disabled(run.result == nil && !run.inputs.isEmpty)
                Text(run.specialActive ? "特発作動" : "ATS-P " + run.protection.status + "　" + run.protection.next + " " + run.protection.aspect.rawValue)
                    .font(.caption).foregroundStyle(run.protection.braking ? Color.red : run.protection.warning ? Color.orange : Color.primary)
                if link.phase == .searching {
                    Text("iPhoneでQRを読み取り").foregroundStyle(accent)
                } else if !link.message.isEmpty {
                    Text(link.message).font(.caption)
                } else if link.phase == .driving {
                    Text("iPhone 操作中").foregroundStyle(accent)
                } else {
                    Text((scheduled ? "戸塚着 " + timeLabel(Double(run.line.goalSeconds)) + "　" : "") +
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
                    TrackSurface(reference:reference, meters:pad.phase == .driving ? displayMeters : run.position,
                                 lateral:offsetCM / -100, scale:geo.size.height/front,
                                 lighting:lighting, console:Console(run:run,hour:lighting.hour,cars:formation.cars(run.profile)), errorMessage:$errorMessage)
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
        .onAppear { focused = true }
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
            update()
            syncWindow()
            let audible = runningSound && active
            let road = run.line == .tokaido ? PracticeView.routeProfiles : (PracticeView.yokosuka?.profiles ?? [])
            let index = Int(run.position + 50 - 3.45) // leading bogie centre
            let curvature = road.indices.contains(index) ? road[index].w : 0
            rainAudio.update(meters:run.position,speed:audible ? run.speed : 0,
                             step:audible ? run.effectiveStep : 0,series:run.profile == .e233 ? 0 : (run.profile == .e235 ? 1 : 2),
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

private struct InteriorPreview: View {
    let profile: TrainProfile
    @State private var driver = true
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        let style: CabShell.WindowStyle = switch profile {
        case .e231: .e231
        case .e233: .e233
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
        case .e233: .e233
        case .e235: .e235
        }
    }

    // The dial faces, formation diagram and lamps only change on state
    // transitions. Keep needles and numerical readouts at the original cadence.
    func image(_ cache: TrackSurface.Coordinator) -> CGImage? {
        let states = [run.speed > 0, run.acceleration > 0, run.acceleration < 0, run.effort > 0.001, run.effort < -0.001,
                      run.remaining > arrival.upperBound, run.remaining < arrival.lowerBound, run.stoppedTicks > 0, run.protection.braking]
        let key = "\(run.line)-\(run.profile)-\(cars.count)-\(run.step)-\(states)"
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
                status(Paint(g:context))
            } else {
                instruments(Paint(g:left))
                readouts(Paint(g:middle))
                context.translateBy(x:492,y:0)
                let p = Paint(g:context)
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
        let over = speed > Double(run.protection.limit)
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
        p.label("戸塚",617,79,10)
        p.label("大船",808,79,10)
        p.box(606,94,202,2,[0x659761])
        p.label(run.line == .tokaido ? "左ホーム" : "右ホーム",800,114,10)
        p.box(587,126,244,42,[0x62686d])
        p.label("ドア",602,136,9)
        p.label(run.line == .tokaido ? "←" : "→",602,153,12)
        let w = min(25,208.0/Double(cars.count))
        for (i,car) in cars.enumerated() {
            let left = 618+Double(i)*w
            let state = Formation.indication(car, step: run.effectiveStep, acceleration: abs(run.effort) > 0.001 ? run.effort : 0, speed: run.speed)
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

    }

    private func readouts(_ p: Paint) {
        p.label(String(format:"%02d:%02d:%02d",(hour+Int(run.tick/216000))%24,Int(run.tick/3600%60),Int(run.tick/60%60)),702,37,12)
        p.label(String(format:"%.0f km/h",run.speed*3.6),791,37,11,run.speed*3.6 > Double(run.protection.limit) ? 0xff9c42 : 0xffffff)
        p.label(String(format:"%.3f km",run.position/1000),782,58,11)
        let x = 808-202*min(1,max(0,run.position/run.stop))
        p.shape([x-6,95,x,90,x+5,90,x+5,100,x,100],[0x9ce6ff])
        p.label(run.remaining < 0 ? "超過" : "残距離",622,114,11)
        p.label(String(format:"%.1f m",abs(run.remaining)),711,113,19)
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
        p.label(run.stoppedTicks > 0 ? "停止確認中" : run.profile.rawValue,123,137,13)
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
