import SwiftUI
import TrainSimLink
import VisionKit
import AVFoundation

@main
struct TrainSimPhoneApp: App {
    var body: some Scene { WindowGroup { Handset() } }
}

private struct Handset: View {
    @State private var link = CabLink()
    @State private var code = ""
    @State private var scanning = false
    @State private var issue = ""
    @State private var manual = false
    @Environment(\.scenePhase) private var scene

    private var status: String {
        switch link.phase {
        case .idle: link.message.isEmpty ? "Macで「iPhone接続」を押してください" : link.message
        case .searching: "同じネットワークのMacを検索中"
        case .connecting: "接続中"
        case .waiting, .approval: "Macで操作を承認してください"
        case .driving: link.pending ? "応答待ち" : "Mac 確定段"
        }
    }

    private func scan() async {
        guard DataScannerViewController.isSupported,
              await AVCaptureDevice.requestAccess(for: .video),
              DataScannerViewController.isAvailable else {
            issue = "カメラを使えません。設定で許可するか手入力してください。"
            manual = true
            return
        }
        issue = ""
        scanning = true
    }

    var body: some View {
        VStack(spacing: 12) {
            Text("M2    /    マスコン").font(.headline)
            Text(status).foregroundStyle(.secondary)
            if link.phase == .idle {
                Button { Task { await scan() } } label: {
                    Label("QRコードを読み取る", systemImage: "qrcode.viewfinder")
                }.buttonStyle(.borderedProminent)
                if !issue.isEmpty { Text(issue).font(.caption) }
                DisclosureGroup("コードを手入力", isExpanded: $manual) {
                    TextField("接続コード 16文字",text:$code)
                        .textInputAutocapitalization(.characters).autocorrectionDisabled()
                        .keyboardType(.asciiCapable).font(.title3.monospaced())
                        .multilineTextAlignment(.center).textFieldStyle(.roundedBorder)
                    Button("Macに接続") { link.join(code); code = "" }
                }
            } else {
                if link.phase == .driving {
                    if link.photographing {
                        MeasurePhoto(link:link)
                    } else if link.inputHeld {
                        Label("接続中 ・ Macで再開または再試行",systemImage:"pause.circle")
                    } else {
                        MasterHandle(link: link).id(link.handleRevision)
                    }
                }
                Button(link.phase == .driving ? "一時停止して切断" : "キャンセル",role:.destructive) { link.close() }
            }
        }.padding(20).buttonStyle(.bordered).controlSize(.large).preferredColorScheme(.dark)
            .sheet(isPresented: $scanning) {
                VStack {
                    Text("Macの接続用QRコードを映してください").padding()
                    QRScanner { key in
                        scanning = false
                        if let key { link.join(key) }
                        else { issue = "読み取りを開始できません。手入力してください。"; manual = true }
                    }
                    Button("キャンセル") { scanning = false }.padding()
                }
            }
            .onChange(of:scene) { _,phase in
                if phase == .background { scanning = false; link.close() }
            }
    }
}

private struct MasterHandle: View {
    let link: CabLink
    @State private var target: Int
    init(link: CabLink) {
        self.link = link
        _target = State(initialValue:link.step)
    }
    @GestureState private var origin: Int?

    private func label(_ n: Int) -> String { n == 0 ? "N" : n > 0 ? "P\(n)" : "B\(-n)" }
    private func tint(_ n: Int) -> Color { n == 0 ? .white : n < 0 ? .orange : .mint }

    private func sendTarget() {
        guard !link.pending else { return }
        link.request(HandleInput.next(confirmed: link.step, target: target))
    }

    var body: some View {
        Text(label(link.step)).font(.system(size: 54, weight: .bold, design: .rounded))
            .foregroundStyle(tint(link.step))
        GeometryReader { geo in
            let pitch = (geo.size.height - 52) / 13
            let center = geo.size.width / 2
            ZStack {
                Capsule().fill(.black).frame(width: 22)
                    .overlay(Capsule().stroke(.white.opacity(0.18)))
                ForEach(-8...5, id: \.self) { n in
                    HStack {
                        Text(label(n)).font(.body.monospaced().bold())
                        Rectangle().frame(width: n == 0 ? 40 : 21, height: n == 0 ? 4 : 2)
                        Spacer()
                        Text(n == -8 ? "制動 ↑" : n == 0 ? "切" : n == 5 ? "力行 ↓" : "")
                            .font(.caption.bold())
                    }.foregroundStyle(tint(n).opacity(target == n ? 1 : 0.7))
                        .frame(width: geo.size.width - 30)
                        .position(x: center, y: 26 + Double(n+8)*pitch)
                }
                RoundedRectangle(cornerRadius: 12)
                    .fill(LinearGradient(colors: [.gray,Color(white:0.23),.black],startPoint:.top,endPoint:.bottom))
                    .overlay(RoundedRectangle(cornerRadius:12).stroke(tint(target),lineWidth:2))
                    .overlay(Text(label(target)).bold().foregroundStyle(tint(target)))
                    .frame(width:min(116,geo.size.width*0.37),height:48)
                    .position(x:center,y:26+Double(target+8)*pitch)
            }
            .frame(width:geo.size.width,height:geo.size.height)
            .background(Color(white:0.09),in:RoundedRectangle(cornerRadius:18))
            .contentShape(Rectangle())
            .gesture(DragGesture(minimumDistance: 0)
                .updating($origin) { _,start,_ in if start == nil { start = target } }
                .onChanged { value in
                    guard let origin, pitch > 0 else { return }
                    target = HandleInput.target(position:Double(origin)+value.translation.height/pitch, previous:target)
                    sendTarget()
                })
            .accessibilityElement(children:.ignore)
            .accessibilityLabel("マスコン")
            .accessibilityValue(label(link.step))
            .accessibilityAdjustableAction { direction in
                target = max(-8,min(5,target + (direction == .increment ? 1 : -1)))
                sendTarget()
            }
        }
        .onChange(of:link.receipts) { _,_ in
            UIImpactFeedbackGenerator(style: link.step == 0 ? .heavy : .light).impactOccurred()
            sendTarget()
        }
        Text("上下にスライド ・ 指を離すと段を保持").font(.caption).foregroundStyle(.secondary)
    }
}

private struct MeasurePhoto: View {
    let link: CabLink
    @State private var camera = false
    @State private var busy = false
    @State private var note = "横向きでMacとiPadの8個の印をすべて写してください"
    var body: some View {
        VStack(spacing:22) {
            Image(systemName:"camera.viewfinder").font(.largeTitle)
            Text(note).multilineTextAlignment(.center)
            if busy { ProgressView() }
            Button("撮影して位置合わせ") {
                Task {
                    guard UIImagePickerController.isSourceTypeAvailable(.camera),
                          await AVCaptureDevice.requestAccess(for:.video) else {
                        note = "カメラの使用を許可してください。中止するにはMacの撮影中止を押します。"
                        return
                    }
                    camera = true
                }
            }.buttonStyle(.borderedProminent).disabled(busy)
        }.fullScreenCover(isPresented:$camera) {
            CameraPhoto { image in
                camera = false
                guard let image else { return }
                busy = true
                Task {
                    let result = await Task.detached { PhotoAlignment.detect(image) }.value
                    busy = false
                    guard link.photographing else { return }
                    if let result {
                        note = "iPadで位置を確認してください"
                        link.submit(result)
                    } else {
                        note = "目印を認識できませんでした。両画面を平行に並べ、正面から反射を避けて撮り直してください。"
                    }
                }
            }.ignoresSafeArea()
        }
    }
}

private struct CameraPhoto: UIViewControllerRepresentable {
    let finish: (CGImage?) -> Void
    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let finish: (CGImage?) -> Void
        init(_ finish: @escaping (CGImage?) -> Void) { self.finish = finish }
        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { finish(nil) }
        func imagePickerController(_ picker: UIImagePickerController,
                                   didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey:Any]) {
            finish((info[.originalImage] as? UIImage)?.cgImage)
        }
    }
    func makeCoordinator() -> Coordinator { Coordinator(finish) }
    func makeUIViewController(context:Context) -> UIImagePickerController {
        let picker = UIImagePickerController()
        picker.sourceType = .camera
        picker.cameraFlashMode = .off
        picker.delegate = context.coordinator
        return picker
    }
    func updateUIViewController(_ controller:UIImagePickerController,context:Context) {}
}
