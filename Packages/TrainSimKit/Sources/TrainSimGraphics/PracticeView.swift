import MetalKit
import TrainSimViewModel3D

private struct TrackBox {
    let center, size, tint: SIMD4<Float>
}

private func scenery(target: Float) -> [TrackBox] {
    var boxes: [TrackBox] = []
    func box(_ x: Float, _ y: Float, _ z: Float, _ w: Float, _ h: Float, _ d: Float, _ rgb: Int) {
        let color = SIMD4<Float>(Float(rgb >> 16), Float(rgb >> 8 & 255), Float(rgb & 255), 255) / 255
        boxes.append(TrackBox(center: [x,y,z,1], size: [w,h,d,0], tint: color))
    }
    box(0,-0.7,600,500,0.5,1600,0x869264)
    box(0,-0.29,600,3.8,0.32,1600,0x756f68)
    for i in -20...2000 {
        box(0,-0.11,Float(i)*0.65,2.25,0.12,0.21,0x484640)
    }
    for sign: Float in [-1,1] {
        box(sign*0.55,0,600,0.085,0.13,1600,0xb7bfc2)
        box(sign*0.55,0.076,600,0.105,0.03,1600,0xe1ebee)
        box(sign*4,0.45,600,0.08,0.09,1600,0xdedbce)
        for i in 0...440 {
            box(sign*4,0,Float(i)*3,0.1,1.55,0.1,0x9a9c90)
        }
        for i in 0...85 {
            let z = Float(i)*16
            let height = Float((i*17 + (sign > 0 ? 5 : 0)) % 11 + 4)
            let x = sign * Float(18 + i*11 % 13)
            box(x,height/2-0.5,z,12,height,12,i%3 == 0 ? 0xc3b8ac : 0xc7cccb)
            for level in 0..<Int(height/3) {
                box(x-sign*6,Float(level)*3+1.6,z,0.1,1.2,9,0x627783)
            }
            if i % 3 != 0 {
                box(sign*10,1,z,0.4,3,0.4,0x695749)
                box(sign*10,3,z,3.6,4,4,i%2 == 0 ? 0x426b4c : 0x68894a)
            }
        }
    }
    for i in 0...33 {
        let z = Float(i)*40
        for sign: Float in [-1,1] {
            box(sign*3,3.7,z,0.22,8.4,0.22,0x646e72)
            box(sign*3,0.3,z,0.55,1.5,0.55,0x999891)
        }
        box(0,7.6,z,6.4,0.23,0.25,0x59666a)
        box(0,6.5,z,0.06,2.2,0.06,0x353e42)
    }
    box(0,5.4,600,0.034,0.034,1600,0x353438)
    // Platform, edge strip and stop marker on the left.
    box(-4,0.28,target-70,5,1.4,175,0x959698)
    box(-1.87,1,target-70,0.29,0.05,175,0xf5c449)
    box(-1.68,1.95,target,0.07,1.9,0.07,0x34383a)
    box(-1.68,2.67,target,0.85,0.85,0.06,0xffaa16)
    box(-1.68,2.67,target-0.04,0.6,0.6,0.04,0x20282b)
    box(-1.68,2.67,target-0.08,0.47,0.1,0.04,0xffffff)
    return boxes
}

@MainActor
public final class PracticeView: MTKView {
    private var mesh: CabMesh?
    private var lcd: (any MTLTexture)?
    private var step: Float = 0
    private var scaleY: Float = 1
    private var sun = CabLighting().sun
    private var wetScene: (any MTLTexture)?
    private var exteriorMap: (any MTLTexture)?
    private var exteriorPipeline, glass: (any MTLRenderPipelineState)?
    private var casters: (any MTLBuffer)?
    private var casterCount = 0
    private var lastShadowZ: Float?
    public var glassClock: (@MainActor (Double) -> Double)?
    private var shadowDirty = true
    private var shadowMap: (any MTLTexture)?
    private var shadowPipeline: (any MTLRenderPipelineState)?
    public func configureCab(_ style: CabShell.WindowStyle, lighting: CabLighting = CabLighting(), step: Int = 0,
                             scale: Double = 1, display: CGImage? = nil) throws {
        guard let gpu = device else { return }
        if mesh?.style != style || sun != lighting.sun || self.step != Float(step) {
            shadowDirty = true
            lastShadowZ = nil
            sun = lighting.sun
            #if os(macOS)
            isPaused = lighting.sky != 2
            enableSetNeedsDisplay = isPaused
            preferredFramesPerSecond = 60
            #endif
        }
        if mesh?.style != style { mesh = try CabMesh(style,gpu:gpu) }
        self.step = Float(step)
        scaleY = Float(scale)
        if let display {
            let w = display.width, h = display.height
            let spec = MTLTextureDescriptor.texture2DDescriptor(pixelFormat:.rgba8Unorm,width:w,height:h,mipmapped:false)
            guard let bitmap = CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:w*4,
                                         space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue),
                  let data = bitmap.data, let texture = gpu.makeTexture(descriptor:spec)
            else { throw CocoaError(.fileReadUnknown) }
            bitmap.draw(display,in:CGRect(x:0,y:0,width:w,height:h))
            texture.replace(region:MTLRegionMake2D(0,0,w,h),mipmapLevel:0,withBytes:data,bytesPerRow:w*4)
            lcd = texture
        }
        invalidateFrame()
    }
    private var sky, track, cab: (any MTLRenderPipelineState)?
    private var depth: (any MTLDepthStencilState)?
    private var queue: (any MTLCommandQueue)?
    private var buffer: (any MTLBuffer)?
    private var count = 0
    public var positionAtDraw: (@MainActor (Double) -> Double?)?
    public var projection = WindowProjection() {
        didSet { if projection != oldValue { invalidateFrame() } }
    }
    private func invalidateFrame() {
        #if os(macOS)
        needsDisplay = true

        #endif
    }
    public var eye = CabEye() {
        didSet { invalidateFrame() }
    }
    public var meters: Double = 0 {
        didSet { if meters != oldValue { invalidateFrame() } }
    }

    public func prepare(target: Double) throws {
        guard let gpu = MTLCreateSystemDefaultDevice(), let library = gpu.makeDefaultLibrary()
        else { throw CalibrationView.Failure.missingDeviceOrShader }
        device = gpu
        depthStencilPixelFormat = .depth32Float
        let descriptor = MTLRenderPipelineDescriptor()
        descriptor.colorAttachments[0].pixelFormat = colorPixelFormat
        descriptor.depthAttachmentPixelFormat = depthStencilPixelFormat
        func pipeline(_ name: String) throws -> any MTLRenderPipelineState {
            descriptor.vertexFunction = library.makeFunction(name: name + "Vertex")
            descriptor.fragmentFunction = library.makeFunction(name: name + "Fragment")
            return try gpu.makeRenderPipelineState(descriptor: descriptor)
        }
        sky = try pipeline("sky")
        track = try pipeline("track")
        cab = try pipeline("cab")
        glass = try pipeline("glass")
        let shadow = MTLRenderPipelineDescriptor()
        shadow.depthAttachmentPixelFormat = .depth32Float
        shadow.vertexFunction = library.makeFunction(name:"sunVertex")
        shadowPipeline = try gpu.makeRenderPipelineState(descriptor:shadow)
        let map = MTLTextureDescriptor.texture2DDescriptor(pixelFormat:.depth32Float,width:1536,height:1536,mipmapped:false)
        map.storageMode = .private
        map.usage = [.renderTarget,.shaderRead]
        shadowMap = gpu.makeTexture(descriptor:map)
        shadow.vertexFunction = library.makeFunction(name:"exteriorVertex")
        exteriorPipeline = try gpu.makeRenderPipelineState(descriptor:shadow)
        map.width = 512
        map.height = 512
        exteriorMap = gpu.makeTexture(descriptor:map)
        guard shadowMap != nil, exteriorMap != nil else { throw CalibrationView.Failure.missingDeviceOrShader }
        let pixel = MTLTextureDescriptor.texture2DDescriptor(pixelFormat:.rgba8Unorm,width:1,height:1,mipmapped:false)
        lcd = gpu.makeTexture(descriptor:pixel)
        var dark: UInt32 = 0xff21140d
        lcd?.replace(region:MTLRegionMake2D(0,0,1,1),mipmapLevel:0,withBytes:&dark,bytesPerRow:4)
        let test = MTLDepthStencilDescriptor()
        test.depthCompareFunction = .less
        test.isDepthWriteEnabled = true
        depth = gpu.makeDepthStencilState(descriptor: test)
        queue = gpu.makeCommandQueue()
        let boxes = scenery(target: Float(target))
        // Use the same world-space geometry as the view, excluding ground and sleepers.
        let tall = boxes.filter { $0.center.y + $0.size.y*0.5 > 2.1 }
        casterCount = tall.count
        casters = gpu.makeBuffer(bytes:tall,length:casterCount * MemoryLayout<TrackBox>.stride)
        count = boxes.count
        buffer = gpu.makeBuffer(bytes: boxes, length: count * MemoryLayout<TrackBox>.stride)
        guard depth != nil, queue != nil, buffer != nil, casters != nil else { throw CalibrationView.Failure.missingDeviceOrShader }
        isPaused = true
        #if os(macOS)
        enableSetNeedsDisplay = true
        invalidateFrame()
        #else
        // Let MetalKit pace presentation independently of UIKit invalidation.
        enableSetNeedsDisplay = false
        preferredFramesPerSecond = 60
        #endif
    }

    public override func draw(_ rect: CGRect) {
        guard let sky, let track, let command = queue?.makeCommandBuffer(),
              let pass = currentRenderPassDescriptor, let drawable = currentDrawable,
              let shadowMap, let exteriorMap, let exteriorPipeline else { return }
        let now = ProcessInfo.processInfo.systemUptime
        if let position = positionAtDraw?(now) { meters = position }
        var z = eye.position(frontMeters:meters).z
        if lastShadowZ != z {
            let outside = MTLRenderPassDescriptor()
            outside.depthAttachment.texture = exteriorMap
            outside.depthAttachment.loadAction = .clear
            outside.depthAttachment.clearDepth = 1
            outside.depthAttachment.storeAction = .store
            guard let light = command.makeRenderCommandEncoder(descriptor:outside) else { return }
            if sun.z > 0 {
                light.setRenderPipelineState(exteriorPipeline)
                light.setDepthStencilState(depth)
                light.setVertexBuffer(casters,offset:0,index:1)
                light.setVertexBytes(&sun,length:16,index:2)
                light.setVertexBytes(&z,length:4,index:3)
                light.drawPrimitives(type:.triangle,vertexStart:0,vertexCount:36,instanceCount:casterCount)
            }
            light.endEncoding()
            lastShadowZ = z
        }
        if shadowDirty, let mesh, let shadowPipeline {
            let caster = MTLRenderPassDescriptor()
            caster.depthAttachment.texture = shadowMap
            caster.depthAttachment.loadAction = .clear
            caster.depthAttachment.clearDepth = 1
            caster.depthAttachment.storeAction = .store
            guard let light = command.makeRenderCommandEncoder(descriptor:caster) else { return }
            light.setRenderPipelineState(shadowPipeline)
            light.setDepthStencilState(depth)
            light.setVertexBuffer(mesh.data,offset:16,index:1)
            light.setVertexBytes(&sun,length:16,index:2)
            light.setVertexBytes(&step,length:4,index:3)
            light.drawIndexedPrimitives(type:.triangle,indexCount:mesh.count,indexType:.uint32,
                                        indexBuffer:mesh.data,indexBufferOffset:mesh.indexOffset)
            light.endEncoding()
            shadowDirty = false
        }
        // Only rain needs a readable copy of the scenery, before drawing the cab.
        var sceneryPass = pass
        if sun.w == 2, let target = pass.colorAttachments[0].texture {
            if wetScene?.width != target.width || wetScene?.height != target.height {
                let spec = MTLTextureDescriptor.texture2DDescriptor(pixelFormat:colorPixelFormat,
                    width:target.width,height:target.height,mipmapped:false)
                spec.storageMode = .private
                spec.usage = [.shaderRead,.renderTarget]
                wetScene = target.device.makeTexture(descriptor:spec)
            }
            if let wetScene {
                sceneryPass = MTLRenderPassDescriptor()
                sceneryPass.colorAttachments[0].texture = wetScene
                sceneryPass.colorAttachments[0].storeAction = .store
                sceneryPass.depthAttachment.texture = pass.depthAttachment.texture
                sceneryPass.depthAttachment.loadAction = .clear
                sceneryPass.depthAttachment.clearDepth = 1
            }
        } else { wetScene = nil }
        guard var encoder = command.makeRenderCommandEncoder(descriptor:sceneryPass) else { return }
        encoder.setFragmentBytes(&sun,length:16,index:0)
        encoder.setFragmentTexture(shadowMap,index:1)
        encoder.setDepthStencilState(depth)
        var mapping = projection.transform
        // Extend the Mac frustum down across the desk, keeping the top edge fixed.
        mapping.y *= scaleY
        mapping.w -= scaleY - 1
        encoder.setVertexBytes(&mapping, length: MemoryLayout<SIMD4<Float>>.stride, index: 2)
        encoder.setRenderPipelineState(sky)
        encoder.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        encoder.setRenderPipelineState(track)
        let aspect = Float(drawableSize.width / max(1, drawableSize.height)) * mapping.y / mapping.x

        var camera = SIMD4(eye.position(frontMeters: meters), aspect)
        encoder.setVertexBytes(&camera, length: MemoryLayout<SIMD4<Float>>.stride, index: 0)
        encoder.setVertexBuffer(buffer, offset: 0, index: 1)
        encoder.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 36, instanceCount: count)
        if let glass, let wetScene {
            encoder.endEncoding()
            guard let composite = command.makeRenderCommandEncoder(descriptor:pass) else { return }
            encoder = composite
            encoder.setDepthStencilState(depth)
            encoder.setVertexBytes(&camera,length:16,index:0)
            encoder.setVertexBytes(&mapping,length:16,index:2)
            encoder.setFragmentBytes(&sun,length:16,index:0)
            encoder.setFragmentTexture(shadowMap,index:1)
            encoder.setFragmentTexture(wetScene,index:3)
            var phase = Float((glassClock?(now) ?? now).truncatingRemainder(dividingBy:120))
            encoder.setRenderPipelineState(glass)
            encoder.setFragmentBytes(&phase,length:4,index:1)
            encoder.setFragmentBytes(&camera,length:16,index:2)
            encoder.drawPrimitives(type:.triangle,vertexStart:0,vertexCount:3)
        }
        if let mesh, let cab, let lcd {
            encoder.setFragmentTexture(exteriorMap,index:2)
            encoder.setRenderPipelineState(cab)
            encoder.setVertexBuffer(mesh.data,offset:16,index:1)
            encoder.setVertexBytes(&step,length:4,index:3)
            encoder.setFragmentTexture(lcd,index:0)
            encoder.drawIndexedPrimitives(type:.triangle,indexCount:mesh.count,indexType:.uint32,
                                          indexBuffer:mesh.data,indexBufferOffset:mesh.indexOffset)
        }
        encoder.endEncoding()
        command.present(drawable)
        command.commit()
    }
}
