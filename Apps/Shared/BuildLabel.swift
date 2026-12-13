import SwiftUI

struct BuildLabel: View {
    var body: some View {
        let info = Bundle.main.infoDictionary
        let version = info?["CFBundleShortVersionString"] as? String ?? "—"
        let build = info?["CFBundleVersion"] as? String ?? "—"
        Text("TRAIN SIM   /   M0   ·   " + version + " (" + build + ")")
            .font(.caption.monospaced()).foregroundStyle(.secondary)
    }
}
