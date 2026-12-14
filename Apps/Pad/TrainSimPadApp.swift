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
                        .overlay {
                            if let frame {
                                SideCab(style:frame.style,right:right,plane:plane).allowsHitTesting(false)
                            }
                        }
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
            if backup == nil { backup = current }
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
        CabAlignment(width:size.width,height:size.height,ratio:ratio,gap:gap,
                     aspect:link.geometry?.aspect ?? 2.8,horizon:horizon)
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
                    if desk { ratio = plane.ratioForDesk(at:value.location.y) }
                    else { horizon = min(0.95,max(0.05,value.location.y/plane.height)) }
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
                adjust("① 高さ", $horizon,0.05...0.95,0.001).tint(.yellow)
                adjust("② 表示幅比", $ratio,0.2...2.5,0.002).tint(.cyan)
                adjust("③ 隙間 / Mac幅", $gap,0...0.35,0.001).tint(.pink)
                Button("適用して全画面へ") { backup = nil; settings = false }.buttonStyle(.borderedProminent)
                if let backup {
                    Button("撮影前に戻す") { apply(backup); self.backup = nil }
                }
                HStack {
                    Button("初期値") { ratio = 0.75; horizon = 0.46; gap = 0.035 }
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
    let plane: CabAlignment

    var body: some View {
        Canvas { context, size in
            let unit = plane.frontHeight / 500
            let top = plane.roofY
            let bottom = max(720,(size.height-top)/unit)
            let origin = right ? -plane.bezel : size.width + plane.bezel
            context.translateBy(x:origin,y:top)
            context.scaleBy(x:(right ? 1 : -1)*plane.frontWidth/1400,y:unit)
            let cab = CabInterior(g:context,style:style)
            let farEdge = 1400*(plane.ratio + plane.gap)
            let ceiling = min(-8,-top/unit-2)
            if farEdge > 1200 {
                cab.doorReturn(width:farEdge-1200,ceiling:ceiling,floor:bottom)
            }
            cab.paint(right:right,ceiling:ceiling,floor:bottom)
            if right {
                let scale = min(plane.frontWidth/1400,plane.frontHeight*0.43/0.57/310)
                cab.deskReturn(scale:scale/unit)
            }
        }.clipped()
    }
}

private struct CabInterior {
    let g: GraphicsContext
    let style: CabStyle
    private let chrome = [0x273745,0xa1bacb,0xf3fbff,0x8295a7,0x25323e]
    private let rubber = [0x0b131e,0x344555,0x101a24]
    private let alloy = [0x526878,0xc0d4e0,0x90a7b9,0x435669]
    private let shade = [0x263746,0x536777,0x344957]
    private let ivory = [0xd4e3e9,0x8298aa]

    private func color(_ v:Int) -> Color {
        Color(red:Double(v >> 16)/255,green:Double(v >> 8 & 255)/255,blue:Double(v & 255)/255)
    }
    private func fill(_ path:Path,_ palette:[Int],_ across:Bool = false) {
        let b = path.boundingRect
        let end = across ? CGPoint(x:b.maxX,y:b.minY) : CGPoint(x:b.minX,y:b.maxY)
        if palette.count == 1 { g.fill(path,with:.color(color(palette[0]))) }
        else { g.fill(path,with:.linearGradient(Gradient(colors:palette.map(color)),startPoint:b.origin,endPoint:end)) }
    }
    private func box(_ x:Double,_ y:Double,_ w:Double,_ h:Double,_ colors:[Int],_ r:Double = 0,_ across:Bool = false) {
        fill(Path(roundedRect:CGRect(x:x,y:y,width:w,height:h),cornerRadius:r),colors,across)
    }
    private func panel(_ xy:[Double],_ colors:[Int],_ across:Bool = false) {
        var path = Path()
        path.addLines(stride(from:0,to:xy.count,by:2).map { CGPoint(x:xy[$0],y:xy[$0+1]) })
        path.closeSubpath()
        fill(path,colors,across)
    }
    private func bolt(_ x:Double,_ y:Double,_ r:Double = 3) {
        box(x-r,y-r,r*2,r*2,chrome,r)
        box(x-r*0.56,y-0.6,r*1.12,1.2,[0x1e303c])
    }
    private func cable(_ start:CGPoint,_ end:CGPoint,_ control:CGPoint,_ width:Double) {
        var path = Path()
        path.move(to:start)
        path.addQuadCurve(to:end,control:control)
        g.stroke(path,with:.color(color(0x182430)),style:StrokeStyle(lineWidth:width,lineCap:.round))
    }

    func doorReturn(width:Double,ceiling:Double,floor:Double) {
        box(1199,ceiling,width+1,170-ceiling,shade)
        box(1199,666,width+1,floor-666,alloy)
        if width > 220 { box(1420,160,width-220,floor-160,shade) }
    }

    // Match the housing and the work surface at y=201 in the Mac's 1400×310 console.
    func deskReturn(scale:Double) {
        let lip = 500+201*scale
        let start = style == .e233 ? 500+23*scale : 500
        panel([0,500,150,500,162,lip-14,0,lip],[0x12171c,0x383d44])
        panel([0,start,124,start+10,143,lip-10,0,lip],[0x78848b,0x070c11,0x272d34,0x525960])
        panel([0,start+12,112,start+21,126,lip-13,0,lip-4],[0x05080b,0x34393f,0x484c50])
        for x in 0..<7 {
            for y in 0..<9 { bolt(35+Double(x)*7,start+Double(y)*7+29,1.7) }
        }
        panel([0,lip,145,lip-10,224,633,245,659,197,lip+64,0,lip+109*scale],
              [0x697782,0xc1ccd3,0xe0e4e4,0x77828e])
    }

    func paint(right:Bool,ceiling:Double,floor:Double) {
        let pillar = right ? 428.0 : 597.0
        let lean = style == .e233 ? -33.0 : 0
        roof(ceiling,pillar,right)
        windows(pillar,lean,right,floor)
        if right {
            upperEquipment()
            worktop(floor)
        } else {
            panel([0,468,600,494,1050,557,1200,530,1200,floor,0,floor],shade)
            panel([0,468,600,494,1040,555,980,632,0,550],[0xc4cdd3,0x8298aa,0x394957])
            box(0,521,344,39,alloy,5)
            box(0,560,318,37,shade,4)
            for x in [30.0,195,307] { bolt(x,544) }
        }
    }

    private func roof(_ y:Double,_ x:Double,_ right:Bool) {
        panel([0,y,1200,y,1200,106,x,157,0,106],[0x40515f,0x8596a4,0x526574])
        panel([0,y,300,y,423,-12,0,-33],[0x828f9d,0xa7b4bd,0x556878])
        for i in 0..<10 {
            let t = Double(i)
            box(24+t*3,-119+t*8,222-t*6,3.4,rubber,1.7)
        }
        panel([x,-19,1200,-187,1200,-153,x,2],alloy)
        panel([x+12,-12,1200,-178,1200,-167,x+12,-3],chrome)
        panel([0,-30,x,-9,x+12,100,0,103],[0x354754,0x5b6e80,0x415465])
        panel([0,0,x,10,x,19,0,11],shade)
        panel([0,93,x,91,x+10,117,0,112],alloy)
        panel([x,135,1200,64,1200,103,x,157],alloy)
        for a in [32.0,193,350] { bolt(a,100) }
        for a in [628.0,820,1035,1120] { bolt(a,145-(a-x)*0.085) }
        if !right {
            panel([0,29,x,67,x,151,0,110],[0xb0b8c0,0x677989,0x273846])
            box(327,7,142,83,shade,5)
            box(344,19,93,39,ivory,2)
            for i in 0..<4 { box(353,26+Double(i)*7,72,2,shade) }
        }
    }

    private func windows(_ x:Double,_ lean:Double,_ right:Bool,_ floor:Double) {
        let foot = x+lean
        panel([x-19,111,x+29,116,foot+29,515,foot-19,515],rubber,true)
        panel([x-8,110,x+112,133,foot+110,541,foot-8,510],alloy,true)
        panel([x+22,136,x+95,138,foot+92,532,foot+20,498],[0x7891a6,0xc0d3df,0x70879a])
        let start = x+79
        // The opening is cut out of the surround; Metal stays visible through both panes.
        panel([start,118,1006,98,1006,139,start,153],[0x657c8f,0x364b5b])
        var surround = Path()
        surround.addRect(CGRect(x:start,y:132,width:1005-start,height:479))
        let radius = style == .e235 ? 43.0 : style == .e233 ? 28.0 : 12.0
        let opening = CGRect(x:start+36,y:162,width:930-start,height:389)
        surround.addRoundedRect(in:opening,cornerSize:CGSize(width:radius,height:radius))
        g.fill(surround,with:.linearGradient(Gradient(colors:[0x536879,0xb0c6d6,0x6e8597].map(color)),
            startPoint:CGPoint(x:start,y:130),endPoint:CGPoint(x:1005,y:502)),style:FillStyle(eoFill:true))
        let seal = Path(roundedRect:opening,cornerRadius:radius)
        g.stroke(seal,with:.color(color(0x293a49)),lineWidth:23)
        g.stroke(seal,with:.color(color(0x101923)),lineWidth:12)
        g.stroke(seal,with:.color(color(0x627888)),lineWidth:2)
        var glass = g
        glass.clip(to:seal)
        glass.fill(seal,with:.linearGradient(Gradient(colors:[
            color(0x263e55).opacity(0.24),color(0x8fceeb).opacity(0.06),
            color(0x183449).opacity(0.15)
        ]),startPoint:CGPoint(x:start,y:162),endPoint:CGPoint(x:960,y:549)))
        for y in [193.0,205,463] {
            var streak = Path()
            streak.addLines([CGPoint(x:start,y:y),CGPoint(x:972,y:y-35),
                             CGPoint(x:972,y:y-32),CGPoint(x:start,y:y+6)])
            streak.closeSubpath()
            glass.fill(streak,with:.color(.white.opacity(0.11)))
        }
        let divider = start+(960-start)*0.44
        box(divider,153,26,404,rubber,2,true)
        box(divider+6,164,3,377,[0x627989])
        box(944,310,14,37,rubber,3)
        panel([start+21,493,968,536,958,564,start+14,520],rubber)
        panel([start+12,520,977,564,997,floor,start,floor],[0xa4bac8,0x657d92,0x364a60])
        panel([838,532,848,515,857,534],[0xb64145])
        box(979,94,155,floor-94,alloy,2,true)
        box(1095,85,47,floor-85,chrome,2,true)
        box(1139,94,61,45,shade)
        box(1143,132,57,38,alloy)
        box(1134,158,24,floor-158,rubber,0,true)
        box(1135,666,65,54,alloy)
        box(1055,187,80,96,shade,5)
        box(1050,183,78,94,chrome,4,true)
        for i in 0..<4 { box(1078,182+Double(i)*24,21,23,chrome,3,true) }
        for a in [1060.0,1118] {
            for i in 0..<4 { bolt(a,195+Double(i)*22,4) }
        }
        for i in 0..<12 { bolt(1080,111+Double(i)*49) }
        box(1002,533,28,162,shade,7)
        box(1008,540,13,146,chrome,6,true)
        for b in [543.0,684] { box(1014,b,33,10,chrome,4) }
        if right {
            box(985,307,76,171,[0x3b3542,0x572833],7)
            box(978,300,73,172,[0x903c46,0x61232f],6)
            box(987,310,50,13,ivory,3)
            box(988,333,45,32,[0x502832,0xc0a87a],2,true)
            box(959,377,81,111,[0x7e401c,0xeea54d,0xb16022,0x613017],10,true)
            box(966,388,64,92,[0xab581e,0xda893a,0x935021],8)
            box(958,372,82,39,[0xe8a551,0xaf5c1d],9)
            bolt(997,401,5)
        }
    }

    private func upperEquipment() {
        // Suspended equipment and the cable returning to the front corner.
        cable(CGPoint(x:344,y:181),CGPoint(x:298,y:209),CGPoint(x:410,y:218),9)
        box(55,108,313,96,rubber,7)
        box(62,114,294,80,[0x172432,0x2d3d4a],3)
        box(128,198,204,19,shade,2)
        box(189,202,115,10,ivory,1)
        box(218,140,48,39,shade)
        box(273,120,49,9,alloy)
        for i in 0..<4 {
            box(276,144+Double(i)*10,55,5,[0x88949c])
            box(350,119+Double(i)*20,3,11,[0xbacfd8])
        }
        for a in [70.0,339] { bolt(a,187,2) }
        box(194,214,4,35,rubber)
        box(441,190,50,82,rubber,6)
        box(441,191,41,77,alloy,5,true)
        for i in 0..<10 { box(447,198+Double(i)*3.6,28,2,[0x293744]) }
        bolt(467,255,6)
        cable(CGPoint(x:460,y:268),CGPoint(x:440,y:298),CGPoint(x:473,y:293),4)
        g.stroke(Path(ellipseIn:CGRect(x:423,y:289,width:28,height:19)),with:.color(color(0x394854)),lineWidth:4)

        // Ceiling bracket, horn housings and identification plates.
        box(832,-60,137,138,shade,4,true)
        box(812,-50,99,99,[0x293d4f,0x4b6073],5,true)
        box(818,-42,82,83,shade,3)
        box(827,-34,53,14,[0x74293c])
        box(827,-9,59,32,ivory)
        for i in 0..<5 { box(831,-6+Double(i)*5,48,2,shade) }
        panel([571,49,630,27,674,108,612,126],rubber)
        box(480,8,103,93,alloy,42)
        box(521,9,83,86,rubber,40)
        box(531,16,80,72,shade,36)
        box(568,19,48,50,rubber,24)
        panel([487,73,531,61,534,71,490,83],[0xa23f4b])
        box(660,40,161,66,alloy,25)
        box(673,44,135,50,ivory,18)
        box(781,37,38,70,alloy,6,true)
        box(709,75,74,9,[0x883845])
        cable(CGPoint(x:773,y:57),CGPoint(x:801,y:94),CGPoint(x:807,y:26),4)
        panel([669,102,823,88,831,100,668,117],chrome)
    }

    private func worktop(_ floor:Double) {
        // Front window ledge and the sloping right-hand return of the desk.
        panel([0,500,403,486,643,559,660,floor,0,floor],[0x94aaba,0x4f687a,0x263648])
        panel([0,500,403,486,634,580,645,615,0,647],[0x728da1,0xb9cfdf,0x92aebf,0xe0edf3])
        panel([0,544,515,531,521,535,0,548],alloy)
        panel([0,567,305,557,400,605,0,624],[0x435d70,0x8caabc,0x7894aa])
        panel([0,573,297,563,373,600,0,616],[0x9dbaca,0xe3f3fc,0x819fb1])
        for i in 0..<9 {
            let a = Double(i)*33
            panel([a,574-a*0.033,a+2,574-a*0.033,a+61,612-a*0.04,a+56,612-a*0.04],[0x648497])
        }
        panel([0,585,337,575,342,578,0,588],shade)
        panel([0,599,353,588,358,592,0,602],shade)
        panel([360,557,478,552,558,586,433,594],alloy)
        panel([376,562,475,557,538,584,433,588],shade)
        panel([457,566,471,565,476,586,462,586],rubber)
        box(0,467,174,65,shade,4)
        box(0,471,168,32,ivory,3)
        box(0,506,168,22,alloy,2)
        box(0,502,171,4,rubber)
        bolt(152,517)
        cable(CGPoint(x:526,y:513),CGPoint(x:564,y:440),CGPoint(x:506,y:416),10)
        panel([544,430,667,454,667,550,544,512],alloy)
        panel([544,430,665,445,703,462,667,467],ivory)
        panel([545,434,667,466,667,505,545,477],[0x859fb3,0xc5ddea])
        box(665,462,41,46,shade,3)
        box(670,468,30,31,alloy)
        for a in [606.0,622,638] { box(a,465,6,21,chrome,1,true) }

        panel([0,642,632,607,660,633,642,floor,0,floor],[0x688398,0x3a4e62,0x253544],true)
        panel([0,640,625,604,631,615,0,651],alloy)
        panel([215,626,571,607,595,649,234,671],rubber)
        panel([230,636,557,619,563,636,237,654],chrome)
        panel([0,657,201,647,221,679,616,659,610,floor,0,floor],[0x6d869a,0x4c6277,0x25384b])
        box(274,678,2,max(2,floor-678),[0x263947])
        box(239,691,25,33,alloy,5)
        bolt(251,704,8)
        for i in 0..<4 {
            let a = 26+Double(i)*44
            box(a,730,39,85,ivory,2)
            for j in 0..<6 { box(a+13,739+Double(j)*11,11,5,[i == 0 ? 0x913c48 : 0x324457]) }
        }
        for i in 0..<3 {
            let y = 601 + Double(i)*60
            panel([681,y,797,y+19,797,y+73,681,y+55],rubber)
            panel([683,y,793,y+19,793,y+69,683,y+51],alloy)
            box(705,y+18,46,8,chrome,3)
            bolt(869,y+48,13)
        }
    }
}
