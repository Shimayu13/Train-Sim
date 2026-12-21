import MetalKit
import TrainSimCore

/// Metre-sampled paths in the same east/up/north coordinates as OfunaPack.
struct RouteTraffic {
    struct Run {
        let path, model: Int
        let start, speed, period, offset: Double
        var reversedBody = false
    }
    // Furnished meshes end with material 20 (low bit marks close details),
    // then the two banks of passenger glazing. Other vehicles have no suffix.
    struct Layout {
        let shell, seats, panes, right: Int
        init(_ mesh: MTLBuffer, _ count: Int) {
            let words = mesh.contents().assumingMemoryBound(to: UInt32.self)
            var end = count
            while end >= 3 && words[4*end-1] == 0x0e324a4e && Float(bitPattern: words[4*end-4]) > 0 { end -= 3 }
            right = end
            while end >= 3 && words[4*end-1] == 0x0e324a4e { end -= 3 }
            panes = end
            while end >= 3 && (words[4*end-1] & 0xff000001) == 0x14000001 { end -= 3 }
            seats = end
            while end >= 3 && words[4*end-1] >> 24 == 20 { end -= 3 }
            shell = end
        }
    }
    private var layouts = [Layout]()
    struct Instance {
        let mesh: MTLBuffer
        let count: Int
        let layout: Layout
        let distance: Float
        let velocity: SIMD2<Float>
        let isTrain: Bool
        let fromRight: Bool
        var transform: simd_float4x4
    }
    private var paths = [[SIMD3<Float>]]()
    private var meshes = [(MTLBuffer, Int)]()
    private var runs = [Run]()

    private var parallel = [PracticeLine:[Run]]()

    init(gpu: MTLDevice, main: [SIMD4<Float>], heights: [SIMD4<Float>], branch: BranchPath) throws {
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
        // M3V1 paths 0 and 2 begin with a 10-car E233 and an 11-car E235.
        // Use those meshes only on the unoccupied up road.
        func parallelTrain(_ source:Int, _ count:Int, _ points:[SIMD4<Float>],
                           _ profile:[SIMD4<Float>], _ speed:Double) throws -> [Run] {
            let cars = runs.filter { $0.path == source }.prefix(count)
            guard cars.count == count, cars.allSatisfy({ $0.speed < 0 && $0.start == cars.first?.start })
                else { throw bad }
            let index = paths.count
            paths.append(zip(points,profile).map { SIMD3($0.0.x,$0.1.x,$0.0.y) })
            // Car 1 remains at the Ofuna end even when travelling north.
            let length = cars.last!.offset
            return try cars.reversed().map { car in
                var model = car.model
                // Imported cabs carry baked lamps. Only the up direction
                // needs private buffers with the opposite lighting.
                if car.offset == 0 || car.offset == length {
                    let (original, count) = meshes[model]
                    guard let copy = gpu.makeBuffer(bytes: original.contents(), length: count * 16,
                                                    options: .storageModeShared) else { throw bad }
                    let words = copy.contents().assumingMemoryBound(to: UInt32.self)
                    for i in stride(from: 3, to: count * 4, by: 4) {
                        switch words[i] {
                        case 0x08fff8dc: words[i] = 0x08ff2010
                        case 0x08ff2010: words[i] = 0x08fff8dc
                        default: break
                        }
                    }
                    model = meshes.count
                    meshes.append((copy, count))
                }
                return Run(path:index, model:model, start:50, speed:speed,
                    period:Double(points.count+500), offset:car.offset-length, reversedBody:true)
            }
        }
        parallel[.tokaido] = try parallelTrain(2,11,branch.points,branch.profiles,20)
        parallel[.yokosuka] = try parallelTrain(0,10,main,heights,23)
        layouts = meshes.map { Layout($0.0,$0.1) }
    }

    func visible(at time: Double, eye: SIMD2<Float>, line: PracticeLine) -> [Instance] {
        func instance(_ r: Run) -> Instance? {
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
            let front = simd_normalize((r.speed > 0) != r.reversedBody ? b-a : a-b)
            let right = simd_normalize(simd_cross(SIMD3<Float>(0,1,0),front))
            let up = simd_cross(front,right)
            let matrix = simd_float4x4(columns:(SIMD4(right,0),SIMD4(up,0),SIMD4(front,0),SIMD4(center,1)))
            let (mesh,count) = meshes[r.model]
            let delta = eye - SIMD2(center.x,center.z)
            return Instance(mesh:mesh,count:count,layout:layouts[r.model],distance:simd_length(delta),
                            velocity:SIMD2(front.x,front.z)*(r.reversedBody ? -1 : 1)*Float(abs(r.speed)),
                            isTrain:path.count > 1000, fromRight:simd_dot(delta,SIMD2(right.x,right.z)) > 0,transform:matrix)
        }
        return runs.compactMap(instance) + (parallel[line] ?? []).compactMap(instance)
    }

    static func draw(_ instances: [Instance], _ encoder: MTLRenderCommandEncoder) {
        for instance in instances {
            var transform = instance.transform
            encoder.setVertexBuffer(instance.mesh,offset:0,index:1)
            encoder.setVertexBytes(&transform,length:64,index:7)
            encoder.drawPrimitives(type:.triangle,vertexStart:0,vertexCount:instance.layout.shell)
        }
    }

    static func drawVisible(_ instances: [Instance], _ encoder: MTLRenderCommandEncoder,
                            glazing: MTLRenderPipelineState) {
        for car in instances {
            var matrix = car.transform
            encoder.setVertexBuffer(car.mesh,offset:0,index:1)
            encoder.setVertexBytes(&matrix,length:64,index:7)
            let end = car.distance < 50 ? car.layout.panes :
                      (car.distance < 150 ? car.layout.seats : car.layout.shell)
            encoder.drawPrimitives(type:.triangle,vertexStart:0,vertexCount:end)
        }
        encoder.setRenderPipelineState(glazing)
        for car in instances.sorted(by: { $0.distance > $1.distance }) where car.layout.panes < car.count {
            var matrix = car.transform
            encoder.setVertexBuffer(car.mesh,offset:0,index:1)
            encoder.setVertexBytes(&matrix,length:64,index:7)
            let left = car.layout.panes..<car.layout.right
            let right = car.layout.right..<car.count
            func drawPane(_ range: Range<Int>) {
                if !range.isEmpty {
                    encoder.drawPrimitives(type:.triangle,vertexStart:range.lowerBound,vertexCount:range.count)
                }
            }
            drawPane(car.fromRight ? left : right)
            drawPane(car.fromRight ? right : left)
        }
    }
}
