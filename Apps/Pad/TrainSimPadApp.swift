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
    @AppStorage("mainWidthMM") private var mainWidth = 330.0
    @AppStorage("padWidthMM") private var padWidth = 260.0
    @AppStorage("gapMM") private var gap = 12.0
    @AppStorage("horizon") private var horizon = 0.45

    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()
            if link.phase == .driving {
                GeometryReader { geo in
                    let aspect = geo.size.width / max(1,geo.size.height)
                    TimelineView(.animation(minimumInterval: 1.0/60)) { _ in
                        let frame = link.display(at: ProcessInfo.processInfo.systemUptime)
                        // Keep the same Metal layer and its last pose across packet gaps.
                        SideSurface(frame:frame, projection:WindowProjection(
                            right:right, widthRatio:Float(padWidth/mainWidth), gapRatio:Float(gap/mainWidth),
                            horizon:Float(horizon), mainAspect:Float(frame?.aspect ?? 2), padAspect:Float(aspect)),
                            error:$error)
                        .overlay(alignment:.top) {
                            if frame == nil {
                                Text("車窓を同期中").padding(10).background(.ultraThinMaterial,in:Capsule()).padding()
                            }
                        }
                    }.frame(width:geo.size.width,height:geo.size.height)
                    if settings {
                        Rectangle().fill(.yellow.opacity(0.85)).frame(height:2).offset(y:geo.size.height*horizon)
                    }
                }.ignoresSafeArea().contentShape(Rectangle()).onTapGesture { settings.toggle() }
                if settings { calibration }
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
            if phase == .idle { settings = true }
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

    private func adjust(_ name:String, _ value:Binding<Double>, _ range:ClosedRange<Double>) -> some View {
        VStack {
            HStack { Text(name); Spacer(); Text("\(Int(value.wrappedValue)) mm").monospacedDigit() }
            Slider(value:value,in:range,step:1)
        }
    }

    private var calibration: some View {
        ScrollView {
            VStack(spacing:14) {
                Text("車窓の位置合わせ").font(.title2.bold())
                Picker("iPadの位置",selection:$right) {
                    Text("Macの左").tag(false)
                    Text("Macの右").tag(true)
                }.pickerStyle(.segmented)
                adjust("Macの車窓幅",$mainWidth,120...1200)
                adjust("iPadの表示幅",$padWidth,100...350)
                adjust("表示面の間隔",$gap,0...150)
                Text("黄色の線をMacの線路の消失点に合わせます")
                Slider(value:$horizon,in:0.05...0.95,step:0.001)
                Button("全画面で表示") { settings = false }.buttonStyle(.borderedProminent)
                Text("画面をタップすると再調整できます").font(.caption)
                Button("切断",role:.destructive) { link.close() }
            }.padding(24)
        }.frame(maxWidth:390,maxHeight:530)
            .background(.black.opacity(0.86),in:RoundedRectangle(cornerRadius:20))
    }
}

private struct SideSurface: UIViewRepresentable {
    let frame: WindowSample?
    let projection: WindowProjection
    @Binding var error: String

    func makeUIView(context: Context) -> PracticeView {
        let view = PracticeView(frame:.zero,device:nil)
        do { try view.prepare(target:1000) }
        catch { let message = String(describing:error); Task { @MainActor in self.error = message } }
        return view
    }

    func updateUIView(_ view: PracticeView, context: Context) {
        guard let frame else { return }
        view.projection = projection
        if view.isPaused { view.isPaused = false }
        if view.eye.lateralMeters != Float(frame.lateral) { view.eye = CabEye(lateralMeters:Float(frame.lateral)) }
        view.meters = frame.meters
    }
}
