import MetalKit

struct CabMesh {
    let style: CabShell.WindowStyle
    let data: any MTLBuffer
    let indexOffset, count: Int
    init(_ style: CabShell.WindowStyle, gpu: any MTLDevice) throws {
        self.style = style
        let name = switch style { case .e231: "E231"; case .e233: "E233"; case .e235: "E235" }
        guard let url = Bundle.module.url(forResource:name,withExtension:"cabmesh") else {
            throw CocoaError(.fileNoSuchFile)
        }
        let bytes = try Data(contentsOf:url,options:.mappedIfSafe)
        guard bytes.count >= 16, bytes.prefix(4) == Data("CAB1".utf8) else { throw CocoaError(.fileReadCorruptFile) }
        func word(_ offset:Int) -> Int {
            bytes.withUnsafeBytes { Int($0.loadUnaligned(fromByteOffset:offset,as:UInt32.self).littleEndian) }
        }
        count = word(8)
        indexOffset = 16 + word(4)*24
        guard word(12)==24, count > 0, count%3==0, bytes.count == indexOffset + count*4,
              let buffer = bytes.withUnsafeBytes({ gpu.makeBuffer(bytes:$0.baseAddress!,length:$0.count) })
        else { throw CocoaError(.fileReadCorruptFile) }
        data = buffer
    }
}
