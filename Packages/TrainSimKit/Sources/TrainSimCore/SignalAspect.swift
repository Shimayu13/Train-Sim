/// The bit values are shared with the lamp masks in rail_equipment.py.
public enum SignalAspect: String, Sendable {
    case clear = "進行", reduced = "減速", caution = "注意", restricted = "警戒", stop = "停止"
    public var bit: UInt8 {
        switch self {
        case .clear: 1
        case .caution: 2
        case .stop: 4
        case .reduced: 8
        case .restricted: 16
        }
    }
    public var speed: Double {
        switch self {
        case .clear: 120
        case .reduced: 65
        case .caution: 45
        case .restricted: 25
        case .stop: 0
        }
    }
    static let heads = [[4,3,4,3,4,4,5,5,5,4], [4,4,4,3,4,4,5,4,4]]
    public static func at(_ slot: Int, occupied: UInt32) -> Self {
        let base = slot < 16 ? 0 : 16
        let lamps = heads[base/16]
        return compute(slot-base, occupied: occupied >> base, lamps: lamps)
    }

    public static func extended(_ index: Int, line: PracticeLine, occupied: UInt32, kawasaki: Bool = false, shinagawa: Bool = false, tokyo: Bool = false) -> Self {
        let sites = YokohamaSignals.section(line, kawasaki: kawasaki, shinagawa: shinagawa, tokyo: tokyo)
        return compute(index, occupied: occupied, lamps: sites.map(\.lamps))
    }

    private static func compute(_ index: Int, occupied: UInt32, lamps: [Int]) -> Self {
        var next = Self.clear
        for i in lamps.indices.reversed() {
            if occupied & (1 << i) != 0 { next = .stop }
            else {
                switch next {
                case .stop: next = lamps[i] == 5 ? .restricted : .caution
                case .restricted: next = .caution
                case .caution: next = lamps[i] >= 4 ? .reduced : .clear
                default: next = .clear
                }
            }
            if i == index { return next }
        }
        return .clear
    }

    // Slots 0–31 belong to the original corridor. Freight is a visual clear route.
    public static func corridorLights(_ state: UInt32, line: PracticeLine) -> [UInt8] {
        let kawasaki = state & 0x08000000 != 0
        let shinagawa = !kawasaki && state & 0x84000000 == 0x84000000
        let tokyo = state & 0x8e000000 == 0x82000000
        let beyond = state & 0x80000000 != 0
        let old = lights(beyond ? 0 : state)
        var result = [UInt8](repeating: 1, count: 128)
        for i in 0..<32 { result[i] = old[i] }
        for route in PracticeLine.ofunaLines {
            let base = route == .tokaido ? 32 : 48
            let sites = YokohamaSignals.section(route, kawasaki: kawasaki, shinagawa: shinagawa, tokyo: tokyo)
            if beyond && route == line {
                for i in sites.indices {
                    let slot: Int
                    if route == .yokosuka && shinagawa { slot = i == 0 ? 70 : 112+i }
                    else if route == .yokosuka && kawasaki { slot = i == 0 ? 68 : i == 20 ? 71 : 48+i }
                    else if route == .tokaido && tokyo { slot = 102+i }
                    else if route == .tokaido && shinagawa { slot = 90+i }
                    else if route == .tokaido && i >= 16 { slot = 64+i }
                    else { slot = base+i }
                    result[slot] = extended(i, line: route, occupied: state & 0x07ffffff, kawasaki: kawasaki, shinagawa: shinagawa, tokyo: tokyo).bit
                }
            } else if !beyond {
                result[base] = old[route == .tokaido ? 9 : 24]
            }
        }
        return result
    }

    public static func lights(_ state: UInt32) -> SIMD32<UInt8> {
        var result = SIMD32<UInt8>.zero
        for base in [0,16] {
            for i in heads[base/16].indices {
                result[base+i] = at(base+i, occupied: state).bit
            }
        }
        // Five phases, two adjacent red lights. Zero means inactive.
        result[31] = UInt8(state >> 28)
        return result
    }
}
