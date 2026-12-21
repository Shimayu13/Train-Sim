// Offscreen review of exported vehicle meshes with the application Metal library.
import AppKit
import Metal
import simd

let gpu = MTLCreateSystemDefaultDevice()!
let folder = URL(fileURLWithPath:"Local/M3/Passing")
let lib = try gpu.makeLibrary(URL:URL(fileURLWithPath:CommandLine.arguments[1]))
let descriptor = MTLRenderPipelineDescriptor()
descriptor.vertexFunction = lib.makeFunction(name:"trackVertex")
descriptor.fragmentFunction = lib.makeFunction(name:"trackFragment")
descriptor.colorAttachments[0].pixelFormat = .bgra8Unorm
descriptor.depthAttachmentPixelFormat = .depth32Float
descriptor.colorAttachments[0].isBlendingEnabled = true
descriptor.colorAttachments[0].sourceRGBBlendFactor = .sourceAlpha
descriptor.colorAttachments[0].destinationRGBBlendFactor = .oneMinusSourceAlpha
let pipeline = try gpu.makeRenderPipelineState(descriptor:descriptor)
let queue = gpu.makeCommandQueue()!
let test = MTLDepthStencilDescriptor()
test.depthCompareFunction = .greater
test.isDepthWriteEnabled = true
let state = gpu.makeDepthStencilState(descriptor:test)!
let w = 1500, h = 620
func texture(_ format: MTLPixelFormat) -> MTLTexture {
    let t = MTLTextureDescriptor.texture2DDescriptor(pixelFormat:format,width:w,height:h,mipmapped:false)
    t.usage = [.renderTarget,.shaderRead]
    t.storageMode = format == .depth32Float ? .private : .shared
    return gpu.makeTexture(descriptor:t)!
}
let color = texture(.bgra8Unorm), depth = texture(.depth32Float)
let shadow = texture(.depth32Float), dummy = texture(.bgra8Unorm)
typealias V = SIMD4<Float>
for name in CommandLine.arguments.dropFirst(2) {
    let night = name.contains("night")
    let close = name.contains("close")
    let data = try Data(contentsOf:folder.appendingPathComponent(name+".mesh"))
    let mesh = data.withUnsafeBytes { gpu.makeBuffer(bytes:$0.baseAddress!,length:data.count)! }
    let cmd = queue.makeCommandBuffer()!
    let clear = MTLRenderPassDescriptor()
    clear.depthAttachment.texture = shadow
    clear.depthAttachment.loadAction = .clear
    clear.depthAttachment.storeAction = .store
    clear.depthAttachment.clearDepth = 1
    cmd.makeRenderCommandEncoder(descriptor:clear)!.endEncoding()
    let pass = MTLRenderPassDescriptor()
    pass.colorAttachments[0].texture = color
    pass.colorAttachments[0].loadAction = .clear
    pass.colorAttachments[0].storeAction = .store
    pass.colorAttachments[0].clearColor = night ? MTLClearColorMake(0.04,0.07,0.12,1) : MTLClearColorMake(0.65,0.73,0.81,1)
    pass.depthAttachment.texture = depth
    pass.depthAttachment.loadAction = .clear
    pass.depthAttachment.clearDepth = 0
    let e = cmd.makeRenderCommandEncoder(descriptor:pass)!
    e.setRenderPipelineState(pipeline)
    e.setDepthStencilState(state)
    e.setVertexBuffer(mesh,offset:0,index:1)
    let cab = name.contains("cab")
    let angle: Float = cab ? 2.77 : (close ? 1.47 : 1.29)
    let c = cos(angle), s = sin(angle)
    var model = simd_float4x4(columns:(V(c,0,-s,0),V(0,1,0,0),V(s,0,c,0),
        V(cab ? -9.7*s : 0,0,4000+(cab ? 7-9.7*c : (close ? 5.5 : 14)),1)))
    var blocks = SIMD32<UInt8>(repeating: 1)
    blocks[31] = 0
    e.setVertexBytes(&blocks,length:32,index:8)
    e.setVertexBytes(&model,length:64,index:7)
    let scale: Float = cab ? 0.71 : 0.73
    for (slot,var value) in [(0,V(0,2.15,0,Float(w)/Float(h))),(2,V(scale,scale,0,-0.12)),(4,V(0,4000,0,1)),(5,V.zero),(6,V.zero)] {
        e.setVertexBytes(&value,length:16,index:slot)
    }
    var sun = V(0.8,-0.48,night ? -0.45 : 0.36,0), center = V(0,2,4000,1500)
    e.setFragmentBytes(&sun,length:16,index:0)
    e.setFragmentBytes(&center,length:16,index:3)
    for j in 4...13 { e.setFragmentTexture(j == 8 ? shadow : dummy,index:j) }
    e.drawPrimitives(type:.triangle,vertexStart:0,vertexCount:data.count/16)
    e.endEncoding()
    cmd.commit()
    cmd.waitUntilCompleted()
    if let error = cmd.error { throw error }
    var bytes = [UInt8](repeating:0,count:w*h*4)
    color.getBytes(&bytes,bytesPerRow:w*4,from:MTLRegionMake2D(0,0,w,h),mipmapLevel:0)
    let provider = CGDataProvider(data:Data(bytes) as CFData)!
    let image = CGImage(width:w,height:h,bitsPerComponent:8,bitsPerPixel:32,bytesPerRow:w*4,
        space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:[.byteOrder32Little,CGBitmapInfo(rawValue:CGImageAlphaInfo.noneSkipFirst.rawValue)],
        provider:provider,decode:nil,shouldInterpolate:false,intent:.defaultIntent)!
    try NSBitmapImageRep(cgImage:image).representation(using:.png,properties:[:])!.write(to:folder.appendingPathComponent(name+".png"))
}
