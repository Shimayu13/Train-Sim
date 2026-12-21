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
        var next = Self.clear
        for i in lamps.indices.reversed() {
            if occupied & (1 << (base+i)) != 0 { next = .stop }
            else {
                switch next {
                case .stop: next = lamps[i] == 5 ? .restricted : .caution
                case .restricted: next = .caution
                case .caution: next = lamps[i] >= 4 ? .reduced : .clear
                default: next = .clear
                }
            }
            if base+i == slot { return next }
        }
        return .clear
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
