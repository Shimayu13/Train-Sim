import SwiftUI
import VisionKit
import TrainSimLink

struct QRScanner: UIViewControllerRepresentable {
    var viewport = false
    let finish: (String?) -> Void

    @MainActor final class Coordinator: NSObject, DataScannerViewControllerDelegate {
        var finish: ((String?) -> Void)?
        let viewport: Bool
        init(viewport: Bool, _ finish: @escaping (String?) -> Void) { self.viewport = viewport; self.finish = finish }

        func dataScanner(_ scanner: DataScannerViewController, didAdd items: [RecognizedItem],
                         allItems: [RecognizedItem]) {
            for item in items {
                guard case .barcode(let barcode) = item, let text = barcode.payloadStringValue,
                      let code = PairingQR.decode(text, viewport: viewport) else { continue }
                scanner.stopScanning()
                finish?(code)
                finish = nil
                break
            }
        }
    }
    func makeCoordinator() -> Coordinator { Coordinator(viewport: viewport, finish) }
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
