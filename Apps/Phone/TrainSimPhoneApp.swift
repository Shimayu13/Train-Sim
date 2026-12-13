import SwiftUI
import TrainSimCore

@main
struct TrainSimPhoneApp: App {
    @State private var notch = RunSample.Notch.neutral

    var body: some Scene {
        WindowGroup {
            VStack(spacing: 28) {
                BuildLabel()
                Text("マスコン単体テスト").font(.headline)
                Text(notch.label).font(.system(size: 88, weight: .medium, design: .rounded))
                    .foregroundStyle(.mint)
                Button("ブレーキ B1") { notch = .brake(1) }
                Button("切 N") { notch = .neutral }
                Button("力行 P1") { notch = .power(1) }
                Text("ローカル操作のみ・Mac 未接続").font(.caption).foregroundStyle(.secondary)
            }.buttonStyle(.bordered).controlSize(.large).preferredColorScheme(.dark)
        }
    }
}
