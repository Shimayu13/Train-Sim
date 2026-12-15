import MetalKit

/// Metre-sampled paths in the same east/up/north coordinates as OfunaPack.
struct RouteTraffic {
    struct Run {
        let path, model: Int
        let start, speed, period, offset: Double
    }
    struct Instance {
        let mesh: MTLBuffer
        let count: Int
        var transform: simd_float4x4
    }
    private var paths = [[SIMD3<Float>]]()
    private var meshes = [(MTLBuffer, Int)]()
    private var runs = [Run]()

    init(gpu: MTLDevice) throws {
        guard let url = Bundle.module.url(forResource:"OfunaTraffic",withExtension:"bin")
            else { throw CocoaError(.fileNoSuchFile) }
        let data = try Data(contentsOf:url)
        let bad = CocoaError(.fileReadCorruptFile)
        var cursor = 4
        func word() throws -> UInt32 {
            guard cursor+4 <= data.count else { throw bad }
            defer { cursor += 4 }
            return data.withUnsafeBytes { $0.loadUnaligned(fromByteOffset:cursor,as:UInt32.self).littleEndian }
        }
        func scalar() throws -> Float {
            let x = Float(bitPattern:try word())
            guard x.isFinite else { throw bad }
            return x
        }
        guard data.prefix(4) == Data("M3V1".utf8) else { throw bad }
        let np = Int(try word()), nm = Int(try word()), nr = Int(try word())
        for _ in 0..<np {
            let n = Int(try word())
            guard n >= 2, n*12 <= data.count-cursor else { throw bad }
            var path = [SIMD3<Float>]()
            for _ in 0..<n { path.append(try SIMD3(scalar(),scalar(),scalar())) }
            paths.append(path)
        }
        for _ in 0..<nm {
            let n = Int(try word())
            guard n>0, n%3==0, n*16 <= data.count-cursor,
                  let mesh = data.withUnsafeBytes({gpu.makeBuffer(bytes:$0.baseAddress!+cursor,length:n*16)})
                else { throw bad }
            meshes.append((mesh,n))
            cursor += n*16
        }
        for _ in 0..<nr {
            let r = try Run(path:Int(word()), model:Int(word()), start:Double(scalar()),
                            speed:Double(scalar()),period:Double(scalar()),offset:Double(scalar()))
            guard paths.indices.contains(r.path), meshes.indices.contains(r.model),
                  r.period >= Double(paths[r.path].count), r.speed != 0 else { throw bad }
            runs.append(r)
        }
        guard cursor==data.count else { throw bad }
    }

    func visible(at time: Double, eye: SIMD2<Float>) -> [Instance] {
        runs.compactMap { r -> Instance? in
            let path = paths[r.path]
            let d = r.start + time*r.speed + r.offset
            let s = Float(d - floor(d/r.period)*r.period)
            let last = Float(path.count-1)
            guard s>=0, s<=last else { return nil }
            func sample(_ t: Float) -> SIMD3<Float> {
                let u = min(last,max(0,t))
                let i = min(path.count-2,Int(u))
                return path[i]+(path[i+1]-path[i])*(u-Float(i))
            }
            let half: Float = path.count>1000 ? 6.8 : 1.35
            let a = sample(s-half), b = sample(s+half)
            let center = s<half || s>last-half ? sample(s) : (a+b)*0.5
            guard simd_distance_squared(SIMD2(center.x,center.z),eye)<520*520 else { return nil }
            let front = simd_normalize(r.speed>0 ? b-a : a-b)
            let right = simd_normalize(simd_cross(SIMD3<Float>(0,1,0),front))
            let up = simd_cross(front,right)
            let matrix = simd_float4x4(columns:(SIMD4(right,0),SIMD4(up,0),SIMD4(front,0),SIMD4(center,1)))
            let (mesh,count) = meshes[r.model]
            return Instance(mesh:mesh,count:count,transform:matrix)
        }
    }

    static func draw(_ instances: [Instance], _ encoder: MTLRenderCommandEncoder) {
        for instance in instances {
            var transform = instance.transform
            encoder.setVertexBuffer(instance.mesh,offset:0,index:1)
            encoder.setVertexBytes(&transform,length:64,index:7)
            encoder.drawPrimitives(type:.triangle,vertexStart:0,vertexCount:instance.count)
        }
    }
}
