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
    private var joDown = -1
    private var joUp: Int?
    private var schedules = [Int: TrafficSchedule]()
    private var jkUp: Int?
    private var runs = [Run]()

    private var parallel = [PracticeLine:[Run]]()

    init(gpu: MTLDevice, main: [SIMD4<Float>], heights: [SIMD4<Float>], branch: BranchPath, down northRoad: [SIMD3<Float>]) throws {
        // The down line is projected onto up-line chainage in the pack.
        // Sample its own arc length so a carriage stays 20 m long in curves.
        var roadSamples = [SIMD3<Float>]()
        var travelled = 0.0
        for (a,b) in zip(northRoad,northRoad.dropFirst()) {
            let segment = Double(simd_distance(a,b))
            guard segment > 0, segment < 3 else { throw CocoaError(.fileReadCorruptFile) }
            while Double(roadSamples.count+1) <= travelled+segment {
                let t = Float((Double(roadSamples.count+1)-travelled)/segment)
                roadSamples.append(a+(b-a)*t)
            }
            travelled += segment
        }
        guard let url = Bundle.module.url(forResource:"OfunaTraffic",withExtension:"bin")
            else { throw CocoaError(.fileNoSuchFile) }
        // The two apps package the same material pass. Avoid a second heap
        // copy of the entire vehicle library while creating Metal buffers.
        let data = try Data(contentsOf: url, options: .mappedIfSafe)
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
        #if os(macOS) && DEBUG
        if ProcessInfo.processInfo.environment["M3_DRIVE_BENCH"] == "1" {
            print("Traffic pack: \(url.deletingLastPathComponent().lastPathComponent), \(nm) meshes, \(nr) instances")
        }
        #endif
        // Continue both down roads from Totsuka, retaining the original
        // train spacing and offsets in metres across the old end of track.
        guard let down = Bundle.module.url(forResource: "DownRoads", withExtension: "bin"),
              paths.count > 2 else { throw bad }
        let extensionData = try Data(contentsOf: down)
        try extensionData.withUnsafeBytes { (raw: UnsafeRawBufferPointer) in
            var offset = 0
            for index in [0, 2] {
                guard offset+4 <= raw.count else { throw bad }
                let count = Int(raw.loadUnaligned(fromByteOffset: offset, as: UInt32.self))
                offset += 4
                guard count > 11000, offset+count*12 <= raw.count else { throw bad }
                let extra = (0..<count).map { i -> SIMD3<Float> in
                    let at = offset+i*12
                    return SIMD3(raw.loadUnaligned(fromByteOffset: at, as: Float.self),
                                 raw.loadUnaligned(fromByteOffset: at+4, as: Float.self),
                                 raw.loadUnaligned(fromByteOffset: at+8, as: Float.self))
                }
                offset += count*12
                let road = paths[index]
                guard let join = road.indices.min(by: {
                    simd_distance_squared(road[$0], extra[0]) < simd_distance_squared(road[$1], extra[0])
                }), simd_distance(road[join], extra[0]) < 3 else { throw bad }
                paths[index] = Array(road.prefix(join)) + extra
            }
            guard offset == raw.count else { throw bad }
        }
        guard let end = paths[0].last, let first = northRoad.first,
              simd_distance(end,first) < 3 else { throw bad }
        paths[0].append(contentsOf: roadSamples)
        // The original rotation already spans 44.8 km. Adding the entire
        // extension to its period left a 35 km gap after the last train.
        // Scale departure slots only, keeping car spacing and speed intact.
        if let firstRun = runs.first(where: { $0.path == 0 }) {
            let cycle = max(firstRun.period, Double(paths[0].count + 500))
            runs = runs.map { car in
                guard car.path == 0 else { return car }
                let slot = (car.start - firstRun.start) / firstRun.period
                return Run(path: car.path, model: car.model, start: firstRun.start + slot * cycle,
                           speed: car.speed, period: cycle, offset: car.offset)
            }
        }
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
        // The parallel trains use full up-line samples including 50 m of padding.
        if let road = parallel[.tokaido]?.first?.path {
            schedules[road] = TrafficSchedule(stops: [5350,9600,14671,17598,29740,32395,38846,42474,47211,49133].map { Double($0)+40 })
        }
        if let road = parallel[.yokosuka]?.first?.path {
            schedules[road] = TrafficSchedule(stops: [5350,17392,27794,39438,44283,46145].map { Double($0)+40 })
        }
        try addNorthernTraffic(gpu: gpu, branch:branch)
        try addShinagawaYard(gpu: gpu)
        // Match the widened island platform spacing of m4518_route.py.
        joDown = paths.count
        var opposing = [SIMD3<Float>]()
        for i in (25844+50)..<branch.points.count {
            let p = branch.points[i]
            // Match m4521_stations.separation, including the offset Kosugi platforms.
            let distance = [29740,47211].map { abs(i-50-$0+145) }.min()!
            let t = max(0,min(1,Float(430-distance)/240))
            let kosugi = max(0,min(1,Float(450-abs(i-50-32200))/240))
            let shinagawa = max(0,min(1,Float(440-abs(i-50-42315))/240))
            let island: Float = 8.7*t*t*(3-2*t) + 7*kosugi*kosugi*(3-2*kosugi)
            // Track 1 runs outside both Sobu islands. Match m4523_tokyo.turnout.
            let tokyo = max(0,min(1,Float(325-abs(i-50-48988))/160))
            let spread: Float = 20.4*tokyo*tokyo*(3-2*tokyo)
            let gap: Float = 4.3 + island + spread + 12*shinagawa*shinagawa*(3-2*shinagawa)
            opposing.append(SIMD3(p.x+p.w*gap,branch.profiles[i].x,p.y-p.z*gap))
        }
        paths.append(opposing)
        let consist = runs.filter { $0.path == 2 }.prefix(11)
        let cycle = Double(opposing.count+400)
        for slot in 0..<5 {
            for (car,vehicle) in consist.enumerated() {
                runs.append(Run(path:joDown,model:vehicle.model,start:(Double(slot)+0.5)*cycle/5,
                                speed:-23,period:cycle,offset:Double(car)*20))
            }
        }
        layouts = meshes.map { Layout($0.0,$0.1) }
    }

    private mutating func addNorthernTraffic(gpu: MTLDevice, branch: BranchPath) throws {
        let bad = CocoaError(.fileReadCorruptFile)
        guard let url = Bundle.module.url(forResource: "NorthTraffic", withExtension: "bin") else {
            throw CocoaError(.fileNoSuchFile)
        }
        let data = try Data(contentsOf: url)
        guard data.prefix(4) == Data("NT01".utf8) else { throw bad }
        let keihin = Array(runs.filter { $0.path == 3 }.prefix(10))
        let yokosuka = Array(runs.filter { $0.path == 2 }.prefix(11))
        guard keihin.count == 10, yokosuka.count == 11 else { throw bad }
        let jk = keihin.map(\.model)
        let jo = yokosuka.map(\.model)
        // Temporary E235 commuter variant. Omit both double-deck cars
        // and reuse two ordinary intermediate bodies. Never tint JO in place.
        var jy = [Int]()
        var painted = [Int:Int]()
        for slot in [0,1,2,5,6,7,8,9,1,2,10] {
            let source = jo[slot]
            if let index = painted[source] {
                jy.append(index)
                continue
            }
            let (buffer,count) = meshes[source]
            guard let copy = gpu.makeBuffer(bytes: buffer.contents(), length: count*16,
                                            options: .storageModeShared) else { throw bad }
            let words = copy.contents().assumingMemoryBound(to: UInt32.self)
            // Select whole triangles so material IDs never split across a face.
            // Metal uses coach-local coordinates for the four door pairs.
            let cab: UInt32 = slot == 0 ? 1 : (slot == 10 ? 2 : 0)
            for k in stride(from: 3, to: count*4, by: 12) {
                let original = words[k]
                let stripe = original == 0x203c91 || original == 0xf4e5bf
                let finish: UInt32
                switch original {
                case 0xf3e4be:
                    finish = 0x91c84c // dotted front panel
                case 0x203c91, 0xf4e5bf, 0x0daeb1b4, 0x0da3a29f, 0x0d9b9c9b, 0xdbdcdb:
                    let x = (Float(bitPattern: words[k-3]) + Float(bitPattern: words[k+1])
                             + Float(bitPattern: words[k+5])) / 3
                    let z = (Float(bitPattern: words[k-1]) + Float(bitPattern: words[k+3])
                             + Float(bitPattern: words[k+7])) / 3
                    if stripe && ((cab == 1 && z > 9.32) || (cab == 2 && z < -9.32)) {
                        finish = 0x91c84b
                    } else if abs(x) > 1.35 || stripe {
                        finish = 0x0d00f100 | cab
                    } else { continue }
                default: continue
                }
                words[k] = finish
                words[k+4] = finish
                words[k+8] = finish
            }
            painted[source] = meshes.count
            jy.append(meshes.count)
            meshes.append((copy,count))
        }
        // NT01 stores each pair in increasing chainage, northbound first.
        // Reverse the rigid consist with its travel direction so cab lights
        // and the velocity used by passing audio follow the leading vehicle.
        guard let approachURL = Bundle.module.url(forResource:"KeihinApproach",withExtension:"bin") else { throw bad }
        let approaches = try Data(contentsOf:approachURL)
        guard approaches.count == 2*700*12 else { throw bad }
        var cursor = 4
        for (cars, speed, spacing) in [(jk,18.0,3200.0),(jy,16.0,2550.0),(jo,23.0,4300.0)] {
            for direction in [1.0,-1.0] {
                guard cursor+4 <= data.count else { throw bad }
                let count = data.withUnsafeBytes { Int($0.loadUnaligned(fromByteOffset: cursor, as: UInt32.self)) }
                cursor += 4
                guard count > 1000, count*12 <= data.count-cursor else { throw bad }
                var points = data.withUnsafeBytes { raw -> [SIMD3<Float>] in
                    let p = raw.bindMemory(to: Float.self)
                    return stride(from: cursor/4, to: cursor/4+count*3, by: 3).map {
                        SIMD3(p[$0],p[$0+1],p[$0+2])
                    }
                }
                guard points.allSatisfy({ $0.x.isFinite && $0.y.isFinite && $0.z.isFinite }) else { throw bad }
                cursor += count*12
                let road = paths.count
                if cars == jk {
                    if direction > 0 { jkUp = road }
                    let base = direction > 0 ? 0 : 2100
                    let lead = approaches.withUnsafeBytes { raw -> [SIMD3<Float>] in
                        let p = raw.bindMemory(to:Float.self)
                        return stride(from:base,to:base+2100,by:3).map { SIMD3(p[$0],p[$0+1],p[$0+2]) }
                    }
                    guard simd_distance(lead[699], points[0]) < 2 else { throw bad }
                    points.insert(contentsOf:lead, at:0)
                    let centres: [Double] = direction > 0
                        ? [-240,1400,3617,6915,10145,14082,17207,19246,21713,22544,23907,25359,26622,27682,28494]
                        : [-240,1402,3613,6917,10143,14081,17205,19246,21714,22543,23894,25356,26622,27722,28481]
                    schedules[road] = TrafficSchedule(stops:centres.map { $0 + 700 + direction*90 })
                } else if cars == jy {
                    let centres: [Double] = direction > 0
                        ? [1109,1951,3308,4762,6026,7077,7891]
                        : [1109,1945,3299,4757,6022,7129,7885]
                    schedules[road] = TrafficSchedule(stops:centres.map { $0 + direction*100 })
                } else if direction < 0 {
                    // Continue the existing Yokosuka down path instead of
                    // spawning a second train cut off at the station throat.
                    guard let tail = paths[2].last, simd_distance(tail,points[0]) < 3 else { throw bad }
                    let seam = Double(paths[2].count)
                    paths[2].append(contentsOf:points)
                    schedules[2] = TrafficSchedule(stops:[5350,9600,14671,17598].map { seam + Double($0) - 17745 - 210 })
                    runs = runs.map { car in
                        guard car.path == 2 else { return car }
                        let period = Double(paths[2].count+500)
                        return Run(path:2,model:car.model,start:car.start/car.period*period,
                                   speed:car.speed,period:period,offset:car.offset)
                    }
                    continue
                } else {
                    let end = (17300..<18200).min { i,j in
                        let q = SIMD2(points[0].x,points[0].z)
                        return simd_distance_squared(SIMD2(branch.points[i].x,branch.points[i].y),q) < simd_distance_squared(SIMD2(branch.points[j].x,branch.points[j].y),q)
                    }!
                    let lead = (end-750..<end).map { SIMD3(branch.points[$0].x,branch.profiles[$0].x,branch.points[$0].y) }
                    points.insert(contentsOf:lead,at:0)
                    schedules[road] = TrafficSchedule(stops:[Double(17598+50-end+750-10)])
                }
                if cars == jo && direction > 0 { joUp = road }
                paths.append(points)
                let cycle = Double(points.count+500)
                let trains = max(1,Int((cycle/spacing).rounded()))
                for slot in 0..<trains {
                    let start = (Double(slot)+(direction > 0 ? 0.18 : 0.66))*cycle/Double(trains)
                    for (car,model) in cars.enumerated() {
                        runs.append(Run(path: road, model: model, start: start, speed: speed*direction,
                                        period: cycle, offset: -direction*Double(car)*20))
                    }
                }
            }
        }
        guard cursor == data.count else { throw bad }
        try addYard(gpu: gpu, resource: "OiYard", tag: "OY01",
                    consist: jy, offsets: jy.indices.map { Double($0 * 20) })
    }

    // Geometry and parked formations share one-metre path samples.
    private mutating func addShinagawaYard(gpu: MTLDevice) throws {
        let cars = Array(runs.filter { $0.path == 0 }.prefix(10))
        guard cars.count == 10 else { throw CocoaError(.fileReadCorruptFile) }
        try addYard(gpu: gpu, resource: "ShinagawaYard", tag: "SY01",
                    consist: cars.map(\.model), offsets: cars.map(\.offset))
    }

    private mutating func addYard(gpu: MTLDevice, resource: String, tag: String,
                                  consist: [Int], offsets: [Double]) throws {
        guard let url = Bundle.module.url(forResource: resource, withExtension: "bin")
            else { throw CocoaError(.fileNoSuchFile) }
        let data = try Data(contentsOf: url)
        let bad = CocoaError(.fileReadCorruptFile)
        guard data.count >= 8, data.prefix(4) == Data(tag.utf8) else { throw bad }
        let count = data.withUnsafeBytes { Int($0.loadUnaligned(fromByteOffset: 4, as: UInt32.self)) }
        let samples = consist.count * 20 + 1
        guard count > 0, consist.count >= 2, offsets.count == consist.count,
              data.count == 8 + count * samples * 12 else { throw bad }
        var models = consist
        for cab in [0,consist.count-1] {
            let (source,n) = meshes[models[cab]]
            guard let copy = gpu.makeBuffer(bytes: source.contents(), length: n*16,
                                            options: .storageModeShared) else { throw bad }
            let words = copy.contents().assumingMemoryBound(to: UInt32.self)
            for i in stride(from: 3, to: n*4, by: 4) where words[i] >> 24 == 8 {
                words[i] = 0x45494c
            }
            models[cab] = meshes.count
            meshes.append((copy,n))
        }
        for track in 0..<count {
            let index = paths.count
            let points = data.withUnsafeBytes { raw -> [SIMD3<Float>] in
                let p = raw.bindMemory(to: Float.self)
                let start = 2 + track * samples * 3
                return stride(from: start, to: start+samples*3, by: 3).map {
                    SIMD3(p[$0],p[$0+1],p[$0+2])
                }
            }
            guard points.allSatisfy({ $0.x.isFinite && $0.y.isFinite && $0.z.isFinite }) else { throw bad }
            paths.append(points)
            for i in models.indices {
                runs.append(Run(path:index, model:models[i], start:10, speed:0,
                                period:Double(samples), offset:offsets[i]))
            }
        }
    }

    func visible(at time: Double, eye: SIMD2<Float>, line: PracticeLine, meters: Double) -> [Instance] {
        func instance(_ r: Run) -> Instance? {
            let independent = line == .yokosuka && meters >= 25844
            if independent != (r.path == joDown) { return nil }
            if line == .keihin && r.path == jkUp { return nil }
            if line == .yokosuka && r.path == joUp { return nil }
            let path = paths[r.path]
            let motion = schedules[r.path]?.motion(time:time,start:r.start,period:r.period,speed:r.speed)
            let d = (motion?.position ?? (r.start + time*r.speed)) + r.offset
            let period = r.period
            let s = Float(d - floor(d/period)*period)
            let last = Float(path.count-1)
            guard s>=0, s<=last else { return nil }
            func sample(_ t: Float) -> SIMD3<Float> {
                let u = min(last,max(0,t))
                let i = min(path.count-2,Int(u))
                return path[i]+(path[i+1]-path[i])*(u-Float(i))
            }
            let half: Float = (path.count>1000 || r.speed == 0) ? 6.8 : 1.35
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
                            velocity:SIMD2(front.x,front.z)*(r.reversedBody ? -1 : 1)*Float(abs(motion?.velocity ?? r.speed)),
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
