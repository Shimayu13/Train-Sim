import MetalKit
import Accelerate
#if DEBUG && os(macOS)
import CoreImage
#endif
import TrainSimCore
import TrainSimViewModel3D

// Keep every triangle intersecting a pass, including off-camera shadow casters.
// Units are metres. Each slab is a pair of parallel clipping planes.
private struct PassBounds {
    typealias V = SIMD3<Float>
    #if DEBUG
    static let unclipped = ProcessInfo.processInfo.environment["M3_UNCLIPPED"] == "1"
    #endif
    let origin: V
    let u, v: V
    let width: Float
    let forwardOnly: Bool

    func intersects(_ center: V, _ radius: V) -> Bool {
        #if DEBUG
        if Self.unclipped { return true }
        #endif
        let delta = center - origin
        let x = simd_dot(delta,u)
        let extent = simd_dot(simd_abs(u),radius)
        if forwardOnly { return x + extent >= -0.1 }
        return abs(x) <= width + extent &&
            abs(simd_dot(delta,v)) <= width + simd_dot(simd_abs(v),radius)
    }

    func includes(_ car: RouteTraffic.Instance) -> Bool {
        let p = car.transform.columns.3
        return intersects(V(p.x,p.y,p.z), V(repeating:12))
    }

    static func corridor(_ center: SIMD4<Float>, _ sun: SIMD4<Float>) -> Self {
        let light = V(sun.x,sun.z,sun.y)
        let u = simd_normalize(simd_cross(V(0,1,0),light))
        // corridorSpace snaps to the nearest shadow texel.
        return Self(origin:V(center.x,center.y,center.z),u:u,v:simd_cross(light,u),
                    width:96.5,forwardOnly:false)
    }

    static func cab(_ pose: SIMD4<Float>, _ profile: SIMD4<Float>, sun: SIMD4<Float>? = nil) -> Self {
        let origin = V(pose.x,profile.x,pose.y)
        let right = V(pose.w,0,-pose.z)
        let forward = V(pose.z,0,pose.w)
        let up = V(0,1,0)
        let f = (forward + profile.y*up)/sqrt(1+profile.y*profile.y)
        guard let sun else {
            return Self(origin:origin,u:f,v:.zero,width:0,forwardOnly:true)
        }
        // Transpose of relativePoint followed by the axis swap in exteriorVertex.
        let vertical = (up-profile.y*forward)/sqrt(1+profile.y*profile.y)
        let scale = sqrt(1+profile.z*profile.z)
        let r = (right+profile.z*vertical)/scale
        let h = (vertical-profile.z*right)/scale
        func world(_ a: V) -> V { r*a.x + f*a.y + h*a.z }
        let light = V(sun.x,sun.y,sun.z)
        let u = simd_normalize(simd_cross(light,V(0,0,1)))
        // Allow for the cab origin offset in lightSpace and camera roll.
        return Self(origin:origin,u:world(u),v:world(simd_cross(u,light)),width:5,forwardOnly:false)
    }
}

private struct RouteBlock {
    let range: Range<Int>
    let center, radius: SIMD3<Float>

    init(_ vertices: UnsafePointer<Float>, _ range: Range<Int>) {
        self.range = range
        var lo = SIMD3<Float>.zero, hi = SIMD3<Float>.zero
        for axis in 0..<3 {
            let p = vertices.advanced(by:range.lowerBound*4+axis)
            vDSP_minv(p,4,&lo[axis],vDSP_Length(range.count))
            vDSP_maxv(p,4,&hi[axis],vDSP_Length(range.count))
        }
        center = (lo+hi)*0.5
        radius = (hi-lo)*0.5 + SIMD3<Float>(repeating:0.1) // passenger sway
    }
}

// East, north and unit forward vector at one-metre intervals, starting at -50 m.
private struct OfunaPack {
    let northMesh: MTLBuffer
    let northBlocks: [[RouteBlock]]
    let joMesh: MTLBuffer
    let joBlocks: [[RouteBlock]]
    let joReference: [Float]
    let branch: BranchPath
    let keihin: BranchPath
    let traffic: RouteTraffic
    let points: [SIMD4<Float>]
    let profiles: [SIMD4<Float>]
    let photos: [any MTLTexture]
    let mesh: any MTLBuffer
    let count, casterCount: Int
    let blocks: [[RouteBlock]]
    func draw(_ encoder: MTLRenderCommandEncoder, _ meters: Float, line: PracticeLine, shadows: Bool, bounds: PassBounds) {
        var meters = meters
        if line == .yokosuka && meters > 16590 {
            let sample = max(0,min(joReference.count-1,Int(meters)-17690))
            if shadows {
                let block = sample/100
                encoder.setVertexBuffer(joMesh,offset:0,index:1)
                drawVisible(encoder,joBlocks[max(0,block-5)..<min(block+11,joBlocks.count)],bounds)
                encoder.setVertexBuffer(mesh,offset:0,index:1)
            }
            if meters >= 17690 {
                meters = joReference[sample]
                if meters < 0 {
                    // Keep adjacent JT scenery until the junction leaves the rear window.
                    guard let last = joReference[max(0,sample-400)..<sample].lastIndex(where: { $0 >= 0 }),
                          sample-last <= 400 else { return }
                    meters = joReference[last] + Float(sample-last)
                }
            }
        }
        if shadows {
            let block = Int(floor((meters - 17541)/100))
            let lo = max(0, block-4), hi = min(northBlocks.count, block+11)
            if lo < hi {
                encoder.setVertexBuffer(northMesh,offset:0,index:1)
                drawVisible(encoder, northBlocks[lo..<hi], bounds)
                encoder.setVertexBuffer(mesh,offset:0,index:1)
            }
        }
        if meters > 18600 { return }
        let i = max(0,min(179,Int(meters/100)))
        let base = shadows ? 0 : 181
        // Distant terrain lives in the non-casting stream. Keep shadow draws local.
        let ahead = shadows ? 8 : 11
        drawVisible(encoder, blocks[(base+max(0,i-4))..<(base+min(180,i+ahead))], bounds)
    }

    private func drawVisible(_ encoder: MTLRenderCommandEncoder,
                             _ sections: ArraySlice<[RouteBlock]>, _ bounds: PassBounds) {
        var start = 0, end = 0
        for section in sections {
            for block in section where bounds.intersects(block.center,block.radius) {
                if end != block.range.lowerBound {
                    if end > start { encoder.drawPrimitives(type:.triangle,vertexStart:start,vertexCount:end-start) }
                    start = block.range.lowerBound
                }
                end = block.range.upperBound
            }
        }
        if end > start { encoder.drawPrimitives(type:.triangle,vertexStart:start,vertexCount:end-start) }
    }

    init(gpu: any MTLDevice) throws {
        guard let jk = Bundle.module.url(forResource:"KeihinUp",withExtension:"bin") else {
            throw CocoaError(.fileNoSuchFile)
        }
        keihin = try BranchPath(keihin: Data(contentsOf:jk))
        guard let url = Bundle.module.url(forResource:"Yokohama",withExtension:"m3pack") else {
            throw CocoaError(.fileNoSuchFile)
        }
        let dataPack = try RoutePack(url, gpu: gpu, magic: "M3A4")
        let data = dataPack.metadata
        let buffer = dataPack.mesh
        guard data.count >= 16, data.prefix(4) == Data("M3A4".utf8) else { throw CocoaError(.fileReadCorruptFile) }
        func word(_ i:Int) -> Int {
            data.withUnsafeBytes { Int($0.loadUnaligned(fromByteOffset:4*i,as:UInt32.self).littleEndian) }
        }
        let n = word(1)
        casterCount = word(2)
        count = casterCount + word(3)
        let offset = 16 + 32*n
        guard n >= 17500, data.count == offset+362*4, buffer.length == count*16, count%3==0, casterCount%3==0 else {
            throw CocoaError(.fileReadCorruptFile)
        }
        let table = (0..<362).map { word((data.count/4)-362+$0) }
        guard table[0]==0, table[180]==casterCount, table[181]==casterCount,
              table.last==count, table.allSatisfy({$0%3==0}),
              zip(table,table.dropFirst()).allSatisfy({$0 <= $1}) else {
            throw CocoaError(.fileReadCorruptFile)
        }
        blocks = {
            let vertices = buffer.contents().assumingMemoryBound(to:Float.self)
            return zip(table,table.dropFirst()).map { first, last in
                stride(from:first,to:last,by:12288).map { start in
                    RouteBlock(vertices,start..<min(start+12288,last))
                }
            }
        }()
        guard let fileNorth = Bundle.module.url(forResource:"Kawasaki",withExtension:"m3pack") else {
            throw CocoaError(.fileNoSuchFile)
        }
        let northPack = try RoutePack(fileNorth, gpu: gpu, magic: "KW01")
        let north = northPack.metadata
        let storage = northPack.mesh
        guard north.count >= 16 else { throw CocoaError(.fileReadCorruptFile) }
        let samples = field(4)
        let sections = field(12)
        guard samples == 28701, sections == (samples+99)/100 else { throw CocoaError(.fileReadCorruptFile) }
        let base = 16 + samples*44
        let start = base + (sections+1)*4
        func field(_ i:Int) -> Int {
            north.withUnsafeBytes { Int($0.loadUnaligned(fromByteOffset:i,as:UInt32.self)) }
        }
        guard n == 17592, north.count == start, north.prefix(4) == Data("KW01".utf8),
              storage.length == 16*field(8) else {
            throw CocoaError(.fileReadCorruptFile)
        }
        let offsets = (0...sections).map { field(base+4*$0) }
        guard offsets.first == 0, offsets.last == field(8), offsets.allSatisfy({$0%3 == 0}),
              zip(offsets,offsets.dropFirst()).allSatisfy({$0 <= $1}) else {
            throw CocoaError(.fileReadCorruptFile)
        }
        northMesh = storage
        northBlocks = {
            let vertices = storage.contents().assumingMemoryBound(to:Float.self)
            return zip(offsets,offsets.dropFirst()).map { first, last in
                stride(from:first,to:last,by:12288).map { j in
                    RouteBlock(vertices,j..<min(j+12288,last))
                }
            }
        }()
        func extensionSamples(_ offset:Int) -> [SIMD4<Float>] {
            north.withUnsafeBytes { raw in
                (1..<samples).map { raw.loadUnaligned(fromByteOffset:16+32*$0+offset,as:SIMD4<Float>.self) }
            }
        }
        let down: [SIMD3<Float>] = north.withUnsafeBytes { raw in
            (0..<samples).map { i in
                let j = 16+32*samples+12*i
                return SIMD3(raw.loadUnaligned(fromByteOffset:j,as:Float.self),
                             raw.loadUnaligned(fromByteOffset:j+4,as:Float.self),
                             raw.loadUnaligned(fromByteOffset:j+8,as:Float.self))
            }
        }
        points = data.withUnsafeBytes { raw in
            (0..<n).map { raw.loadUnaligned(fromByteOffset:16+16*$0,as:SIMD4<Float>.self) }
        } + extensionSamples(0)
        profiles = data.withUnsafeBytes { raw in
            (0..<n).map { raw.loadUnaligned(fromByteOffset:16+16*(n+$0),as:SIMD4<Float>.self) }
        } + extensionSamples(16)
        guard let file = Bundle.module.url(forResource:"YokohamaUp",withExtension:"bin") else {
            throw CocoaError(.fileNoSuchFile)
        }
        // The extension repeats the last original sample to anchor both meshes.
        guard let joURL = Bundle.module.url(forResource:"YokosukaTokyo",withExtension:"m3pack")
            else { throw CocoaError(.fileNoSuchFile) }
        let joPack = try RoutePack(joURL, gpu: gpu, magic: "JO01")
        let jo = joPack.metadata
        let joStorage = joPack.mesh
        let bad = CocoaError(.fileReadCorruptFile)
        guard jo.count >= 16, jo.prefix(4) == Data("JO01".utf8) else { throw bad }
        func joWord(_ i: Int) -> Int {
            jo.withUnsafeBytes { Int($0.loadUnaligned(fromByteOffset:i,as:UInt32.self)) }
        }
        let length = joWord(4), total = joWord(8), bins = joWord(12)
        let tableAt = 16 + length*36
        let meshAt = tableAt + (bins+1)*4
        guard (30000...34000).contains(length), bins == (length+99)/100,
              total>0, jo.count == meshAt, joStorage.length == total*16 else { throw bad }
        let ranges = (0...bins).map { joWord(tableAt+$0*4) }
        guard ranges.first == 0, ranges.last == total, ranges.allSatisfy({$0%3==0}),
              zip(ranges,ranges.dropFirst()).allSatisfy({$0 <= $1})
            else { throw bad }
        joMesh = joStorage
        joBlocks = {
            let vertices = joStorage.contents().assumingMemoryBound(to:Float.self)
            return zip(ranges,ranges.dropFirst()).map { first,last in
                stride(from:first,to:last,by:12288).map { j in
                    RouteBlock(vertices,j..<min(j+12288,last))
                }
            }
        }()
        joReference = (0..<length).map { Float(bitPattern:UInt32(joWord(16+length*32+4*$0))) }
        guard joReference.allSatisfy({ $0.isFinite && $0 >= -1 && $0 < 47000 }) else { throw bad }
        var branchData = try Data(contentsOf:file)
        guard branchData.count == 16+17741*32 else { throw bad }
        branchData.append(jo[48..<(16+length*32)])
        withUnsafeBytes(of:UInt32(17740+length).littleEndian) {
            branchData.replaceSubrange(4..<8,with:$0)
        }
        branch = try BranchPath(data:branchData)
        // The old Tsurumi embankment continues across the diverging JO tracks.
        let terrain = storage.contents().assumingMemoryBound(to: SIMD4<Float>.self)
        let split = branch.points[25844+50]
        for j in stride(from: offsets[79], to: offsets[92], by: 3) {
            let v = terrain[j]
            guard [2,6,28].contains(Int(v.w.bitPattern >> 24)) else { continue }
            let along = (v.x-split.x)*split.z + (v.z-split.y)*split.w
            guard along > -90 && along < 1060 else { continue }
            let k = 25894 + Int(along)
            let pose = branch.points[k]
            let across = (v.x-pose.x)*pose.w - (v.z-pose.y)*pose.z
            guard abs(across) < 70 else { continue }
            for index in j...j+2 { terrain[index].y = min(terrain[index].y,branch.profiles[k].x-1.1) }
        }
        traffic = try RouteTraffic(gpu:gpu, main:points, heights:profiles, branch:branch, down:down)
        let loader = MTKTextureLoader(device:gpu)
        photos = try ["14204-data47", "14204-data48", "OfunaBalcony", "StationConcrete",
                      "HouseBays", "CityBays", "VergeSoil", "CrownLeaves", "LeafSpray", "Plateau"].map { tile in
            guard let file = Bundle.module.url(forResource:tile,withExtension:"png")
                else { throw CocoaError(.fileNoSuchFile) }
            return try loader.newTexture(URL:file,options:[.SRGB:false,.generateMipmaps:true])
        }
        // The Yokohama backdrop extends beyond the former end of track.
        // Lower only overlapping ground and vegetation in the shared GPU copy.
        let vertices = buffer.contents().assumingMemoryBound(to:SIMD4<Float>.self)
        for base in [0,181] {
            for j in stride(from:table[base+174],to:table[base+180],by:3) {
                let v = vertices[j]
                let tint = v.w.bitPattern
                let kind = tint >> 24
                let plant = kind == 6 || kind == 25 || kind == 28 || kind == 30
                guard kind == 2 || plant || tint == 0xb79981 else { continue }
                let delta = SIMD2(v.x,v.z) - SIMD2(points[n-1].x,points[n-1].y)
                let distance = simd_dot(delta,SIMD2(points[n-1].z,points[n-1].w))
                guard distance > (plant ? -15 : 0) && distance < 1000 else { continue }
                let k = n-1+Int(distance)
                let pose = points[k]
                let lateral = (v.x-pose.x)*pose.w - (v.z-pose.y)*pose.z
                if plant && abs(lateral) < 18 {
                    // Drop complete foliage triangles, including their shadow geometry.
                    vertices[j+1] = v
                    vertices[j+2] = v
                    continue
                }
                guard abs(lateral) < (kind == 2 ? 40 : 13) else { continue }
                for index in j...j+2 {
                    vertices[index].y = min(vertices[index].y,profiles[k].x-1.5)
                }
            }
        }
        mesh = buffer
    }

    func pose(_ distance: Float, line: PracticeLine) -> (SIMD4<Float>, SIMD4<Float>) {
        let points = line == .keihin ? keihin.points : line == .yokosuka ? branch.points : self.points
        let profiles = line == .keihin ? keihin.profiles : line == .yokosuka ? branch.profiles : self.profiles
        let t = max(0,min(Float(points.count-2),distance+50))
        let i = Int(t)
        let f = t-Float(i)
        return (points[i]+(points[i+1]-points[i])*f, profiles[i]+(profiles[i+1]-profiles[i])*f)
    }
}

@MainActor
public final class PracticeView: MTKView {
    private var mesh: CabMesh?
    private var lcd: (any MTLTexture)?
    private var step: Float = 0
    private var scaleY: Float = 1
    private var crowdLimit: Float = 10
    private var sun = CabLighting().sun
    private var wetScene: (any MTLTexture)?
    private var corridorMap: (any MTLTexture)?
    private var corridorPipeline: (any MTLRenderPipelineState)?
    private var exteriorMap: (any MTLTexture)?
    private var exteriorPipeline, glass: (any MTLRenderPipelineState)?
    // The Mac simulation uses the same immutable metre samples as the renderer.
    public private(set) static var routeProfiles: [SIMD4<Float>] = []
    public private(set) static var yokosuka: BranchPath?
    public private(set) static var keihin: BranchPath?
    public static func profiles(for line: PracticeLine) -> [SIMD4<Float>] {
        switch line {
        case .tokaido: routeProfiles
        case .yokosuka: yokosuka?.profiles ?? []
        case .keihin: keihin?.profiles ?? []
        }
    }
    public var cabSpeed:Float = 0
    public private(set) var passingLevels = SIMD2<Float>.zero
    public var occupied: UInt32 = 0
    public var line: PracticeLine = .tokaido {
        didSet {
            if line != oldValue {
                lastShadowZ = nil
                shadowDirty = true
                invalidateFrame()
            }
        }
    }
    private var route: OfunaPack?
    private var lastShadowZ: Float?
    public var glassClock: (@MainActor (Double) -> Double)?
    private var shadowSun = SIMD4<Float>.zero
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
            switch lighting.hour {
            case 7...9,17...19: crowdLimit = 16
            case 5,22: crowdLimit = 4
            case 6: crowdLimit = 7
            default: crowdLimit = 10
            }
            #if os(macOS)
            isPaused = false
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
    private var sky, track, glazing, cab: (any MTLRenderPipelineState)?
    private var viewDepth: (any MTLDepthStencilState)?
    private var depth: (any MTLDepthStencilState)?
    private var queue: (any MTLCommandQueue)?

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
    #if DEBUG && os(macOS)
    public var checkpoint: Int?
    private lazy var snapshotContext = CIContext(mtlDevice:device!)
    #endif
    public var meters: Double = 0 {
        didSet {
            if meters != oldValue { invalidateFrame() }
        }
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
        cab = try pipeline("cab")
        glass = try pipeline("glass")
        descriptor.colorAttachments[0].isBlendingEnabled = true
        descriptor.colorAttachments[0].sourceRGBBlendFactor = .sourceAlpha
        descriptor.colorAttachments[0].destinationRGBBlendFactor = .oneMinusSourceAlpha
        descriptor.colorAttachments[0].destinationAlphaBlendFactor = .oneMinusSourceAlpha
        glazing = try pipeline("track")
        track = glazing // The wayside lens halos use source alpha too.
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
        shadow.vertexFunction = library.makeFunction(name:"corridorVertex")
        corridorPipeline = try gpu.makeRenderPipelineState(descriptor:shadow)
        #if os(macOS)
        map.width = 2048
        #else
        map.width = 1024
        #endif
        map.height = map.width
        corridorMap = gpu.makeTexture(descriptor:map)
        map.width = 512
        map.height = 512
        exteriorMap = gpu.makeTexture(descriptor:map)
        guard shadowMap != nil, corridorMap != nil, exteriorMap != nil else { throw CalibrationView.Failure.missingDeviceOrShader }
        let pixel = MTLTextureDescriptor.texture2DDescriptor(pixelFormat:.rgba8Unorm,width:1,height:1,mipmapped:false)
        lcd = gpu.makeTexture(descriptor:pixel)
        var dark: UInt32 = 0xff21140d
        lcd?.replace(region:MTLRegionMake2D(0,0,1,1),mipmapLevel:0,withBytes:&dark,bytesPerRow:4)
        let test = MTLDepthStencilDescriptor()
        test.depthCompareFunction = .less
        test.isDepthWriteEnabled = true
        depth = gpu.makeDepthStencilState(descriptor: test)
        // Reverse only the camera passes. Shadow-map comparison remains less.
        test.depthCompareFunction = .greater
        viewDepth = gpu.makeDepthStencilState(descriptor: test)
        queue = gpu.makeCommandQueue()
        let pack = try OfunaPack(gpu:gpu)
        #if DEBUG && os(macOS)
        if ProcessInfo.processInfo.environment["M458_CHECK"] == "1" { framebufferOnly = false }
        #endif
        route = pack
        Self.routeProfiles = pack.profiles
        Self.yokosuka = pack.branch
        Self.keihin = pack.keihin
        guard viewDepth != nil, depth != nil, queue != nil else { throw CalibrationView.Failure.missingDeviceOrShader }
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

    // Optional CPU draw cadence probe. Exclude stationary demand-driven frames.
    private static let timingOutput: FileHandle = {
        #if DEBUG && os(macOS)
        if ProcessInfo.processInfo.environment["M454_SURVEY"] == "1",
           let file = FileHandle(forWritingAtPath:"Local/M453/survey.log") { return file }
        #endif
        return .standardError
    }()
    private let measureFrames = ProcessInfo.processInfo.environment["M3_TIMING"] == "1"
    private var lastDraw: (time: Double, meters: Double, sun: SIMD4<Float>)?
    private var intervals = [Double]()

    private func recordFrame(_ now: Double) {
        defer { lastDraw = (now, meters, sun) }
        guard let lastDraw, lastDraw.sun == sun else {
            intervals.removeAll(keepingCapacity: true)
            return
        }
        guard meters > lastDraw.meters else { return }
        intervals.append((now-lastDraw.time)*1000)
        if intervals.count == 600 {
            print("M3 draw 600 frames p95(ms)", intervals.sorted()[569], "sun/weather", sun)
            intervals.removeAll(keepingCapacity: true)
        }
    }

    public override func draw(_ rect: CGRect) {
        guard let route, let sky, let track, let glazing, let command = queue?.makeCommandBuffer(),
              let pass = currentRenderPassDescriptor, let drawable = currentDrawable,
              let corridorMap, let corridorPipeline, let shadowMap, let exteriorMap, let exteriorPipeline else { return }
        let now = ProcessInfo.processInfo.systemUptime
        if let position = positionAtDraw?(now) { meters = position }
        if measureFrames { recordFrame(now) }
        let z = eye.position(frontMeters:meters).z
        var (pose, profile) = route.pose(z,line:line)
        let right = SIMD2(pose.w,-pose.z)
        let forward = SIMD2(pose.z,pose.w)
        let horizontal = SIMD2(sun.x,sun.y)
        var skyLight = SIMD4(simd_dot(horizontal,right),simd_dot(horizontal,forward),sun.z,sun.w)
        let pitch = atan(profile.y), roll = atan(profile.z)
        let vertical = skyLight.z*cos(pitch)-skyLight.y*sin(pitch)
        skyLight.y = skyLight.y*cos(pitch)+skyLight.z*sin(pitch)
        skyLight.z = vertical*cos(roll)-skyLight.x*sin(roll)
        skyLight.x = skyLight.x*cos(roll)+vertical*sin(roll)
        // Reuse the cab shadow until the sun direction has moved about half a degree.
        if simd_distance(skyLight,shadowSun) > 0.008 { shadowDirty = true }
        if shadowDirty { shadowSun = skyLight }
        skyLight = shadowSun
        var crowd = SIMD2<Float>(Float(glassClock?(now) ?? now), crowdLimit)
        let vehicles = route.traffic.visible(at:glassClock?(now) ?? now, eye:SIMD2(pose.x,pose.y), line:line, meters:meters)
        // Pan in the driver's frame, independent of the other car's orientation.
        var levels = SIMD2<Float>.zero
        for car in vehicles where car.isTrain && car.distance < 75 {
            let c = car.transform.columns.3
            let delta = SIMD2(c.x-pose.x,c.z-pose.y)
            let side = simd_dot(delta,right)
            let relative = simd_length(car.velocity-forward*cabSpeed)
            levels[side < 0 ? 0 : 1] += PassingField.power(along:simd_dot(delta,forward),
                lateral:side,height:c.y-profile.x,relativeSpeed:relative)
        }
        passingLevels = simd_min(SIMD2(repeating:1),SIMD2(sqrt(levels.x),sqrt(levels.y)))
        var identity = matrix_identity_float4x4
        var worldSun = sun
        var center = SIMD4(pose.x+forward.x*42,profile.x+3,pose.y+forward.y*42,Float(corridorMap.width))
        if lastShadowZ != z || !vehicles.isEmpty || (4810...5359).contains(meters) {
            let outside = MTLRenderPassDescriptor()
            outside.depthAttachment.texture = exteriorMap
            outside.depthAttachment.loadAction = .clear
            outside.depthAttachment.clearDepth = 1
            outside.depthAttachment.storeAction = .store
            guard let light = command.makeRenderCommandEncoder(descriptor:outside) else { return }
            if sun.z > 0 {
                light.setRenderPipelineState(exteriorPipeline)
                light.setDepthStencilState(depth)
                light.setVertexBuffer(route.mesh,offset:0,index:1)
                light.setVertexBytes(&crowd,length:8,index:6)
                light.setVertexBytes(&skyLight,length:16,index:2)
                light.setVertexBytes(&pose,length:16,index:3)
                light.setVertexBytes(&profile,length:16,index:5)
                light.setVertexBytes(&identity,length:64,index:7)
                let bounds = PassBounds.cab(pose,profile,sun:skyLight)
                route.draw(light,z,line:line,shadows:true,bounds:bounds)
                RouteTraffic.draw(vehicles.filter(bounds.includes),light)
            }
            light.endEncoding()
            let terrain = MTLRenderPassDescriptor()
            terrain.depthAttachment.texture = corridorMap
            terrain.depthAttachment.loadAction = .clear
            terrain.depthAttachment.clearDepth = 1
            terrain.depthAttachment.storeAction = .store
            guard let caster = command.makeRenderCommandEncoder(descriptor:terrain) else { return }
            if sun.z > 0 {
                caster.setRenderPipelineState(corridorPipeline)
                caster.setDepthStencilState(depth)
                caster.setVertexBuffer(route.mesh,offset:0,index:1)
                caster.setVertexBytes(&worldSun,length:16,index:2)
                caster.setVertexBytes(&center,length:16,index:3)
                caster.setVertexBytes(&crowd,length:8,index:6)
                caster.setVertexBytes(&identity,length:64,index:7)
                let bounds = PassBounds.corridor(center,worldSun)
                route.draw(caster,z,line:line,shadows:true,bounds:bounds)
                RouteTraffic.draw(vehicles.filter(bounds.includes),caster)
            }
            caster.endEncoding()
            lastShadowZ = vehicles.isEmpty ? z : nil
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
            light.setVertexBytes(&skyLight,length:16,index:2)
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
                sceneryPass.depthAttachment.clearDepth = 0
            }
        } else { wetScene = nil }
        pass.depthAttachment.clearDepth = 0
        guard var encoder = command.makeRenderCommandEncoder(descriptor:sceneryPass) else { return }
        encoder.setFragmentBytes(&worldSun,length:16,index:0)
        encoder.setFragmentTexture(shadowMap,index:1)
        encoder.setDepthStencilState(viewDepth)
        var mapping = projection.transform
        // Extend the Mac frustum down across the desk, keeping the top edge fixed.
        mapping.y *= scaleY
        mapping.w -= scaleY - 1
        encoder.setVertexBytes(&mapping, length: MemoryLayout<SIMD4<Float>>.stride, index: 2)
        let aspect = Float(drawableSize.width / max(1, drawableSize.height)) * mapping.y / mapping.x

        var camera = SIMD4(eye.position(frontMeters: meters), aspect)
        encoder.setFragmentBytes(&camera,length:16,index:2)
        encoder.setFragmentBytes(&pose,length:16,index:4)
        encoder.setFragmentBytes(&profile,length:16,index:5)
        encoder.setFragmentBytes(&center,length:16,index:3)
        encoder.setFragmentTexture(corridorMap,index:8)
        encoder.setRenderPipelineState(sky)
        encoder.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        encoder.setRenderPipelineState(track)
        encoder.setFragmentTexture(route.photos[0],index:4)
        encoder.setFragmentTexture(route.photos[1],index:5)
        encoder.setFragmentTexture(route.photos[2],index:6)
        encoder.setFragmentTexture(route.photos[3],index:7)
        // Slot 8 is reserved for the directional shadow map.
        for i in 4..<route.photos.count {
            encoder.setFragmentTexture(route.photos[i],index:i+5)
        }
        encoder.setVertexBytes(&camera, length: MemoryLayout<SIMD4<Float>>.stride, index: 0)
        encoder.setVertexBuffer(route.mesh,offset:0,index:1)
        encoder.setVertexBytes(&crowd,length:8,index:6)
        encoder.setVertexBytes(&pose,length:16,index:4)
        encoder.setVertexBytes(&profile,length:16,index:5)
        let blocks = SignalAspect.corridorLights(occupied, line: line)
        blocks.withUnsafeBytes { encoder.setVertexBytes($0.baseAddress!,length:$0.count,index:8) }
        encoder.setVertexBytes(&identity,length:64,index:7)
        let cameraBounds = PassBounds.cab(pose,profile)
        for shadows in [true,false] {
            route.draw(encoder,z,line:line,shadows:shadows,bounds:cameraBounds)
        }
        RouteTraffic.drawVisible(vehicles.filter(cameraBounds.includes),encoder,glazing:glazing)
        if let glass, let wetScene {
            encoder.endEncoding()
            guard let composite = command.makeRenderCommandEncoder(descriptor:pass) else { return }
            encoder = composite
            encoder.setDepthStencilState(viewDepth)
            encoder.setVertexBytes(&camera,length:16,index:0)
            encoder.setVertexBytes(&mapping,length:16,index:2)
            encoder.setFragmentBytes(&skyLight,length:16,index:0)
            encoder.setFragmentTexture(shadowMap,index:1)
            encoder.setFragmentTexture(wetScene,index:3)
            var phase = Float((glassClock?(now) ?? now).truncatingRemainder(dividingBy:120))
            encoder.setRenderPipelineState(glass)
            encoder.setFragmentBytes(&phase,length:4,index:1)
            encoder.setFragmentBytes(&camera,length:16,index:2)
            encoder.drawPrimitives(type:.triangle,vertexStart:0,vertexCount:3)
        }
        if let mesh, let cab, let lcd {
            encoder.setFragmentBytes(&skyLight,length:16,index:0)
            encoder.setFragmentTexture(exteriorMap,index:2)
            encoder.setRenderPipelineState(cab)
            encoder.setVertexBuffer(mesh.data,offset:16,index:1)
            encoder.setVertexBytes(&step,length:4,index:3)
            encoder.setFragmentTexture(lcd,index:0)
            encoder.drawIndexedPrimitives(type:.triangle,indexCount:mesh.count,indexType:.uint32,
                                          indexBuffer:mesh.data,indexBufferOffset:mesh.indexOffset)
        }
        encoder.endEncoding()
        if measureFrames {
            let distance = meters, cars = vehicles.count, size = drawableSize, output = Self.timingOutput
            #if os(macOS)
            drawable.addPresentedHandler { frame in
                let row = "present \(frame.presentedTime) \(distance) \(cars) \(size.width) \(size.height)\n"
                output.write(Data(row.utf8))
            }
            #endif
            command.addCompletedHandler { cmd in
                let row = "gpu \(distance) \((cmd.gpuEndTime-cmd.gpuStartTime)*1000) \(cmd.gpuEndTime)\n"
                output.write(Data(row.utf8))
            }
        }
        #if DEBUG && os(macOS)
        if let checkpoint {
            self.checkpoint = nil
            command.commit()
            command.waitUntilCompleted()
            let space = CGColorSpaceCreateDeviceRGB()
            if let image = CIImage(mtlTexture:drawable.texture,options:[.colorSpace:space]) {
                let url = URL(fileURLWithPath:"Local/M458/\(checkpoint).png")
                do {
                    let oriented = image.oriented(.downMirrored)
                    if ProcessInfo.processInfo.environment["M4513_LINE"]?.hasSuffix("_FULL") == true {
                        let scale = min(1, 1600 / oriented.extent.width)
                        let preview = oriented.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
                        try snapshotContext.writeJPEGRepresentation(of: preview,
                            to: url.deletingPathExtension().appendingPathExtension("jpg"), colorSpace: space)
                    } else {
                        try snapshotContext.writePNGRepresentation(of: oriented,
                            to:url,format:.RGBA8,colorSpace:space)
                    }
                } catch { print(error) }
            }
            drawable.present()
            return
        }
        #endif
        command.present(drawable)
        command.commit()
    }
}
