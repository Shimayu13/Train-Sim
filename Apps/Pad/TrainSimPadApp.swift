import SwiftUI
import AVFoundation
import VisionKit
import TrainSimLink
import TrainSimGraphics
import TrainSimViewModel3D

@main
struct TrainSimPadApp: App {
    var body: some Scene { WindowGroup { ExtensionWindow() } }
}

private struct ExtensionWindow: View {
    @State private var link = CabLink(viewport: true)
    @State private var scanning = false
    @State private var manual = ""
    @State private var error = ""
    @State private var settings = true
    @Environment(\.scenePhase) private var scene
    @AppStorage("extensionRight") private var right = true
    @AppStorage("alignmentRatio") private var ratio = 0.75
    @AppStorage("alignmentGap") private var gap = 0.035
    @AppStorage("alignmentHorizon") private var horizon = 0.46
    @AppStorage("screensTopAligned") private var topAligned = true
    @State private var previousMode = true
    @State private var backup: PhotoAlignment?

    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()
            if link.phase == .driving {
                GeometryReader { geo in
                    let plane = layout(geo.size)
                    let frame = link.geometry
                    SideSurface(link:link, frame:frame, projection:plane.projection(right:right),error:$error)
                        .frame(width:geo.size.width,height:geo.size.height)
                        .contentShape(Rectangle()).onTapGesture { settings = true }
                    TimelineView(.periodic(from:.now,by:0.1)) { _ in
                        if link.display(at:ProcessInfo.processInfo.systemUptime) == nil {
                            Text("車窓を同期中").padding(10).background(.ultraThinMaterial,in:Capsule()).padding()
                        }
                    }
                    if link.photographing { AlignmentTargets(pad:true) }
                    else if settings { guides(plane) }
                }.ignoresSafeArea()
                if settings && !link.photographing { calibration }
                if !error.isEmpty { Text(error).padding().background(.black) }
            } else {
                connection
            }
        }
        .preferredColorScheme(.dark)
        .statusBarHidden(link.phase == .driving)
        .persistentSystemOverlays(link.phase == .driving ? .hidden : .automatic)
        .sheet(isPresented:$scanning) {
            VStack {
                Text("Macの「iPad接続」で表示したQRコードを映してください").padding()
                QRScanner(viewport:true) { key in
                    scanning = false
                    if let key { link.join(key) } else { error = "カメラを開始できません。手入力をお試しください。" }
                }
                Button("キャンセル") { scanning = false }.padding()
            }
        }
        .onChange(of:scene) { _,phase in
            if phase == .background { scanning = false; link.close() }
        }
        .onChange(of:link.phase) { _,phase in
            if phase == .idle { settings = true; backup = nil }
            if phase == .driving { link.showGuides(settings) }
        }
        .onChange(of:settings) { _,visible in link.showGuides(visible) }
        .onChange(of:link.alignment) { _,result in
            guard let result else { return }
            if backup == nil { backup = current; previousMode = topAligned }
            topAligned = false
            apply(result)
            settings = true
            link.showGuides(true)
        }
    }

    private var connection: some View {
        VStack(spacing:22) {
            Image(systemName:"rectangle.split.2x1").font(.system(size:50)).foregroundStyle(.mint)
            Text("拡張車窓").font(.largeTitle.bold())
            if link.phase == .idle {
                Text("同じLANのMacで「iPad接続」を選択してください")
                Button {
                    error = ""
                    Task {
                        guard DataScannerViewController.isSupported,
                              await AVCaptureDevice.requestAccess(for:.video),
                              DataScannerViewController.isAvailable else {
                            error = "カメラを許可するか、コードを手入力してください。"
                            return
                        }
                        scanning = true
                    }
                } label: { Label("QRコードを読み取る",systemImage:"qrcode.viewfinder") }
                    .buttonStyle(.borderedProminent)
                HStack {
                    TextField("16文字の接続コード",text:$manual)
                        .textFieldStyle(.roundedBorder).autocorrectionDisabled()
                        .keyboardType(.asciiCapable).textInputAutocapitalization(.characters)
                    Button("接続") { error = ""; link.join(manual); manual = "" }
                }.frame(maxWidth:350)
                Text(error.isEmpty ? link.message : error).foregroundStyle(.secondary)
            } else {
                ProgressView(link.phase == .waiting ? "Macで「iPad承認」を押してください" : "Macに接続中")
                Button("キャンセル") { link.close() }
            }
        }.controlSize(.large).buttonStyle(.bordered)
    }

    private var current: PhotoAlignment? {
        PhotoAlignment(ratio:ratio,horizon:horizon,gap:gap,right:right)
    }

    private func apply(_ value:PhotoAlignment) {
        right = value.right
        ratio = value.ratio
        horizon = value.horizon
        gap = value.gap
    }

    private func layout(_ size: CGSize) -> CabAlignment {
        let aspect = link.geometry?.aspect ?? 2.8
        let manual = CabAlignment(width:size.width,height:size.height,ratio:ratio,gap:gap,
                                  aspect:aspect,horizon:horizon)
        guard topAligned, let inset = link.screenInset else { return manual }
        return CabAlignment(width:size.width,height:size.height,ratio:ratio,gap:gap,
                            aspect:aspect,horizon:manual.topAlignedHorizon(inset:inset))
    }

    private func guides(_ plane:CabAlignment) -> some View {
        ZStack {
            Canvas { context,size in
                let x = right ? 0.0 : size.width
                let y = plane.roofY+0.35*plane.frontHeight-0.45*plane.bezel
                let d = min(plane.frontWidth*0.2,plane.frontHeight*0.35)
                var path = Path()
                path.addLines([CGPoint(x:x,y:y),CGPoint(x:x+(right ? d : -d),y:y-d*0.45)])
                context.stroke(path,with:.color(.black.opacity(0.65)),lineWidth:4)
                context.stroke(path,with:.color(.pink),lineWidth:2)
            }
            ForEach([false,true],id:\.self) { desk in
                let color:Color = desk ? .cyan : .yellow
                ZStack(alignment:right ? .leading : .trailing) {
                    Rectangle().fill(.black.opacity(0.65)).frame(height:4)
                    Rectangle().fill(color).frame(height:2)
                    Label(desk ? "② 運転台" : "① 水平線", systemImage:"arrow.up.and.down")
                        .font(.headline).foregroundStyle(.black).padding(8).background(color,in:Capsule())
                        .padding(.horizontal,36)
                }
                .frame(width:plane.width,height:48).contentShape(Rectangle())
                .position(x:plane.width/2,y:desk ? plane.deskY : plane.eyeY)
                .gesture(DragGesture(coordinateSpace:.named("alignment")).onChanged { value in
                    if desk {
                        if topAligned, let inset = link.screenInset {
                            ratio = plane.topAlignedRatio(deskY:value.location.y,inset:inset)
                        } else { ratio = plane.ratioForDesk(at:value.location.y) }
                    } else {
                        topAligned = false
                        horizon = min(0.95,max(0.05,value.location.y/plane.height))
                    }
                })
            }
        }.coordinateSpace(name:"alignment")
    }

    private func adjust(_ title:String,_ binding:Binding<Double>,_ bounds:ClosedRange<Double>,_ step:Double) -> some View {
        VStack(spacing:3) {
            HStack {
                Text(title).font(.subheadline)
                Spacer()
                Text(String(format:"%.1f%%",binding.wrappedValue*100)).monospacedDigit()
            }
            HStack {
                Button { binding.wrappedValue = max(bounds.lowerBound,binding.wrappedValue-step) } label: { Image(systemName:"minus") }
                Slider(value:binding,in:bounds)
                Button { binding.wrappedValue = min(bounds.upperBound,binding.wrappedValue+step) } label: { Image(systemName:"plus") }
            }
        }
    }

    private var calibration: some View {
        ScrollView {
            VStack(spacing:12) {
                Text(backup == nil ? "車窓と運転台の位置合わせ" : "写真の推定結果を確認").font(.headline)
                Picker("iPadの位置",selection:$right) {
                    Text("Macの左").tag(false)
                    Text("Macの右").tag(true)
                }.pickerStyle(.segmented)
                Text("自動調整はiPhoneも接続し、Macで「写真調整」を選択。手動なら黄・水色の線を直接ドラッグし、ピンクの斜線がつながるよう隙間を調整します。")
                    .font(.caption).fixedSize(horizontal:false,vertical:true)
                Toggle("ディスプレイ上端を揃える",isOn:$topAligned)
                if topAligned {
                    Text("Macの上部余白を自動反映。水色の線で倍率を調整し、黄色の線を動かすと手動に切り替わります。").font(.caption)
                } else {
                    adjust("① 高さ", $horizon,0.05...0.95,0.001).tint(.yellow)
                }
                adjust("② 表示幅比", $ratio,0.2...2.5,0.002).tint(.cyan)
                adjust("③ 隙間 / Mac幅", $gap,0...0.35,0.001).tint(.pink)
                Button("適用して全画面へ") { backup = nil; settings = false }.buttonStyle(.borderedProminent)
                if let backup {
                    Button("撮影前に戻す") { apply(backup); topAligned = previousMode; self.backup = nil }
                }
                HStack {
                    Button("初期値") { topAligned = true; ratio = 0.75; horizon = 0.46; gap = 0.035 }
                    Button("切断",role:.destructive) { link.close() }
                }
                Text("画面タップで再調整").font(.caption)
            }.padding(18)
        }.frame(maxWidth:330,maxHeight:550)
            .background(.black.opacity(0.89),in:RoundedRectangle(cornerRadius:20)).padding(14)
            .frame(maxWidth:.infinity,alignment:right ? .trailing : .leading)
    }

}

private struct SideSurface: UIViewRepresentable {
    let link: CabLink
    let frame: WindowSample?
    let projection: WindowProjection
    @Binding var error: String

    func makeUIView(context: Context) -> PracticeView {
        let view = PracticeView(frame:.zero,device:nil)
        do { try view.prepare(target:5350) }
        catch { let message = String(describing:error); Task { @MainActor in self.error = message } }
        view.glassClock = { [weak link] time in link?.hostTime(time) ?? time }
        view.positionAtDraw = { [weak link] time in link?.renderPosition(at:time) }
        return view
    }

    func updateUIView(_ view: PracticeView, context: Context) {
        guard let frame else { return }
        view.occupied = frame.occupied
        view.line = frame.line
        view.projection = projection
        let style: CabShell.WindowStyle = switch frame.style {
        case .e231: .e231
        case .e233: .e233
        case .e235: .e235
        }
        do { try view.configureCab(style,lighting:CabLighting(Int(frame.lighting))) }
        catch {
            let message = error.localizedDescription
            Task { @MainActor in self.error = message }
        }
        if view.isPaused { view.isPaused = false }
        if view.eye.lateralMeters != Float(frame.lateral) { view.eye = CabEye(lateralMeters:Float(frame.lateral)) }

    }
}
