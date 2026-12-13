import SwiftUI
import TrainSimGraphics

struct Display: View {
    let title: String
    @State private var failure: String?

    var body: some View {
        VStack(spacing: 12) {
            HStack {
                Text(title).font(.headline)
                Spacer()
                BuildLabel()
            }
            if let failure {
                ContentUnavailableView("Metal 初期化エラー", systemImage: "exclamationmark.triangle",
                                       description: Text(failure))
            } else {
                MetalSurface { failure = $0 }
                    .clipShape(RoundedRectangle(cornerRadius: 12))
            }
            Text("Metal 描画テスト  ·  三角形を確認してください").font(.caption)
        }.padding().preferredColorScheme(.dark)
    }
}

private struct MetalSurface {
    let report: @MainActor (String) -> Void

    @MainActor func makeSurface() -> CalibrationView {
        let view = CalibrationView(frame: .zero, device: nil)
        do { try view.prepare() }
        catch { Task { @MainActor in report(String(describing: error)) } }
        return view
    }
}

#if os(macOS)
extension MetalSurface: NSViewRepresentable {
    func makeNSView(context: Context) -> CalibrationView { makeSurface() }
    func updateNSView(_ view: CalibrationView, context: Context) {}
}
#else
extension MetalSurface: UIViewRepresentable {
    func makeUIView(context: Context) -> CalibrationView { makeSurface() }
    func updateUIView(_ view: CalibrationView, context: Context) {}
}
#endif
