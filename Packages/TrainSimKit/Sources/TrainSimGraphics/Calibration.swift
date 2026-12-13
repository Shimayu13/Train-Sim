import MetalKit

@MainActor
public final class CalibrationView: MTKView {
    private var pipeline: (any MTLRenderPipelineState)?
    private var queue: (any MTLCommandQueue)?

    public enum Failure: Error { case missingDeviceOrShader }

    public func prepare() throws {
        guard let device = MTLCreateSystemDefaultDevice(),
              let library = device.makeDefaultLibrary(),
              let vertex = library.makeFunction(name: "testVertex"),
              let fragment = library.makeFunction(name: "testFragment"),
              let queue = device.makeCommandQueue() else { throw Failure.missingDeviceOrShader }
        self.device = device
        self.queue = queue
        let descriptor = MTLRenderPipelineDescriptor()
        descriptor.vertexFunction = vertex
        descriptor.fragmentFunction = fragment
        descriptor.colorAttachments[0].pixelFormat = colorPixelFormat
        pipeline = try device.makeRenderPipelineState(descriptor: descriptor)
        clearColor = MTLClearColorMake(0.025, 0.06, 0.11, 1)
        isPaused = true
        enableSetNeedsDisplay = true
    }

    public override func draw(_ rect: CGRect) {
        guard let pipeline, let buffer = queue?.makeCommandBuffer(),
              let pass = currentRenderPassDescriptor, let drawable = currentDrawable,
              let encoder = buffer.makeRenderCommandEncoder(descriptor: pass) else { return }
        encoder.setRenderPipelineState(pipeline)
        encoder.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        encoder.endEncoding()
        buffer.present(drawable)
        buffer.commit()
    }
}
