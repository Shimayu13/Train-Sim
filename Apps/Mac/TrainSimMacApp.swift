import SwiftUI

@main
struct TrainSimMacApp: App {
    var body: some Scene {
        WindowGroup {
            Display(title: "正面車窓").frame(minWidth: 560, minHeight: 360)
        }
    }
}
