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
                if link.phase == .driving { MasterHandle(link: link) }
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
    @State private var target = 0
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

private struct QRScanner: UIViewControllerRepresentable {
    let finish: (String?) -> Void

    @MainActor final class Coordinator: NSObject, DataScannerViewControllerDelegate {
        var finish: ((String?) -> Void)?
        init(_ finish: @escaping (String?) -> Void) { self.finish = finish }

        func dataScanner(_ scanner: DataScannerViewController, didAdd items: [RecognizedItem],
                         allItems: [RecognizedItem]) {
            for item in items {
                guard case .barcode(let barcode) = item, let text = barcode.payloadStringValue,
                      let code = PairingQR.decode(text) else { continue }
                scanner.stopScanning()
                finish?(code)
                finish = nil
                break
            }
        }
    }
    func makeCoordinator() -> Coordinator { Coordinator(finish) }
    func makeUIViewController(context: Context) -> DataScannerViewController {
        let scanner = DataScannerViewController(recognizedDataTypes: [.barcode(symbologies: [.qr])],
                                                isHighlightingEnabled: true)
        scanner.delegate = context.coordinator
        return scanner
    }
    func updateUIViewController(_ scanner: DataScannerViewController, context: Context) {
        guard !scanner.isScanning, context.coordinator.finish != nil else { return }
        do { try scanner.startScanning() }
        catch { Task { @MainActor in finish(nil) } }
    }
    static func dismantleUIViewController(_ scanner: DataScannerViewController, coordinator: Coordinator) {
        coordinator.finish = nil
        scanner.stopScanning()
    }
}
