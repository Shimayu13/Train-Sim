import SwiftUI
import TrainSimLink

@main
struct TrainSimPhoneApp: App {
    var body: some Scene { WindowGroup { Handset() } }
}

private struct Handset: View {
    @State private var link = CabLink()
    @State private var code = ""
    @Environment(\.scenePhase) private var scene
    @FocusState private var editing: Bool

    private var status: String {
        switch link.phase {
        case .idle: link.message.isEmpty ? "Macで「iPhone接続」を押してください" : link.message
        case .searching: "同じネットワークのMacを検索中"
        case .connecting: "接続中"
        case .waiting, .approval: "Macで操作を承認してください"
        case .driving: link.pending ? "応答待ち" : "Mac 確定段"
        }
    }

    var body: some View {
        VStack(spacing:20) {
            Text("M2    /    マスコン").font(.headline)
            Text(status).foregroundStyle(.secondary)
            if link.phase == .idle {
                TextField("接続コード 16文字",text:$code)
                    .textInputAutocapitalization(.characters).autocorrectionDisabled()
                    .keyboardType(.asciiCapable).font(.title3.monospaced())
                    .multilineTextAlignment(.center).textFieldStyle(.roundedBorder).focused($editing)
                Button("Macに接続") {
                    editing = false
                    link.join(code)
                    code = ""
                }.buttonStyle(.borderedProminent)
            } else {
                if link.phase == .driving {
                    let n = link.step
                    Text(n == 0 ? "N" : n > 0 ? "P\(n)" : "B\(-n)")
                        .font(.system(size:84,weight:.bold,design:.rounded))
                        .foregroundStyle(n < 0 ? Color.orange : Color.mint)
                    VStack(spacing:14) {
                        Button { link.request(n-1) } label: { Text("↑　ブレーキ").frame(maxWidth:.infinity,minHeight:44) }
                            .disabled(n == -8).tint(.orange)
                        Button { link.request(0) } label: { Text("切　N").frame(maxWidth:.infinity,minHeight:44) }
                        Button { link.request(n+1) } label: { Text("↓　力行").frame(maxWidth:.infinity,minHeight:44) }
                            .disabled(n == 5).tint(.mint)
                    }.disabled(link.pending)
                }
                Button(link.phase == .driving ? "一時停止して切断" : "キャンセル",role:.destructive) { link.close() }
            }
        }.padding(24).buttonStyle(.bordered).controlSize(.large).preferredColorScheme(.dark)
            .sensoryFeedback(.selection,trigger:link.receipts)
            .onChange(of:scene) { _,phase in if phase == .background { link.close() } }
    }
}
