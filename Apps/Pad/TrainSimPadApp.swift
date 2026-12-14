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
                    let frame = link.geometry
                    SideSurface(link:link, frame:frame, projection:WindowProjection(
                        right:right, widthRatio:Float(padWidth/mainWidth), gapRatio:Float(gap/mainWidth),
                        horizon:Float(horizon), mainAspect:Float(frame?.aspect ?? 2), padAspect:Float(aspect)),
                        error:$error)
                        .frame(width:geo.size.width,height:geo.size.height)
                    if let frame {
                        SideCab(style:frame.style, right:right, horizon:horizon,
                                frontHeight:geo.size.width * mainWidth / (padWidth * frame.aspect))
                            .allowsHitTesting(false)
                    }
                    TimelineView(.periodic(from:.now,by:0.1)) { _ in
                        if link.display(at:ProcessInfo.processInfo.systemUptime) == nil {
                            Text("車窓を同期中").padding(10).background(.ultraThinMaterial,in:Capsule()).padding()
                        }
                    }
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
    let link: CabLink
    let frame: WindowSample?
    let projection: WindowProjection
    @Binding var error: String

    func makeUIView(context: Context) -> PracticeView {
        let view = PracticeView(frame:.zero,device:nil)
        do { try view.prepare(target:1000) }
        catch { let message = String(describing:error); Task { @MainActor in self.error = message } }
        view.positionAtDraw = { [weak link] time in link?.renderPosition(at:time) }
        return view
    }

    func updateUIView(_ view: PracticeView, context: Context) {
        guard let frame else { return }
        view.projection = projection
        if view.isPaused { view.isPaused = false }
        if view.eye.lateralMeters != Float(frame.lateral) { view.eye = CabEye(lateralMeters:Float(frame.lateral)) }

    }
}

/// The horizon in the front Metal viewport is 56% below the top edge.
/// Keep the near edge of the valance and desk registered to that plane.
private struct SideCab: View {
    let style: CabStyle
    let right: Bool
    let horizon: Double
    let frontHeight: Double

    var body: some View {
        Canvas { context, size in
            let unit = frontHeight / 500
            let top = size.height*horizon - 280*unit
            let w = size.width/unit
            let bottom = max(720,(size.height-top)/unit)
            context.translateBy(x:right ? 0 : size.width,y:top)
            context.scaleBy(x:right ? unit : -unit,y:unit)

            func color(_ value: Int) -> Color {
                Color(red:Double(value >> 16)/255,green:Double(value >> 8 & 255)/255,blue:Double(value & 255)/255)
            }
            func panel(_ points:[Double], _ colors:[Int], horizontal:Bool = false) {
                var path = Path()
                path.addLines(stride(from:0,to:points.count,by:2).map { CGPoint(x:points[$0],y:points[$0+1]) })
                path.closeSubpath()
                let b = path.boundingRect
                let end = horizontal ? CGPoint(x:b.maxX,y:b.minY) : CGPoint(x:b.minX,y:b.maxY)
                context.fill(path,with:.linearGradient(Gradient(colors:colors.map(color)),startPoint:b.origin,endPoint:end))
            }
            func trim(_ x:Double,_ y:Double,_ width:Double,_ height:Double,_ colors:[Int]) {
                panel([x,y,x+width,y,x+width,y+height,x,y+height],colors)
            }
            let metal = [0x3c454e,0xb4c1cb,0x71808d,0x343d47]
            let seal = [0x080b0f,0x273039,0x090d12]
            let edge = right ? 112.0 : 110.0
            let sill = right ? 500.0 : 468.0
            let pillar = w * (right ? 0.80 : 0.69)
            let lean = style == .e233 ? -38.0 : 0
            let width = min(w*0.17,style == .e235 ? 95.0 : 74.0)
            let tip = pillar+lean
            trim(0,min(-2,-top/unit-2),w,max(4,top/unit+4),seal)
            panel([0,0,w,0,w,edge+26,0,edge],[0x545960,0xb3bdc5,0x363f4a])
            panel([0,edge-14,w,edge+12,w,edge+29,0,edge],seal)
            if !right {
                panel([0,29,w,54,w,101,0,75],[0xa5a9af,0x484f56])
            }
            panel([pillar-width,edge,pillar+15,edge,tip+15,510,tip-width,510],seal,horizontal:true)
            panel([pillar-width+8,edge-4,pillar,edge-4,tip,500,tip-width+8,500],metal,horizontal:true)
            panel([pillar-12,edge,pillar-7,edge,tip-7,500,tip-12,500],seal)
            if style == .e231 {
                trim(pillar-width+9,186,width-12,65,metal)
                trim(pillar-width+15,202,width-24,6,seal)
            } else if style == .e235 {
                trim(pillar-width+16,148,5,286,[0xcbd4db,0x6b7b83])
            }
            panel([0,sill,w,422,w,bottom,0,bottom],[0x252c32,0x56616a,0x20262d])
            panel([0,sill,w,422,w,465,0,sill+46],right ? seal : metal)
            panel([0,sill+4,w,426,w,433,0,sill+11],metal)
            panel([0,sill+46,w,465,w,547,0,sill+139],[0x424b55,0x191e22,0x333e47])
            panel([0,sill+139,w,547,w,590,0,sill+188],metal)
            for i in 0..<12 {
                let x = w*0.28 + Double(i)*7
                trim(x,sill+61-(sill-422)*x/w,3,23,seal)
            }
            trim(w-16,edge,16,380,seal)
        }.clipped()
    }
}
