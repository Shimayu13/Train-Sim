import Foundation
import TrainSimCore

/// Training model. Bit i protects [mast i, mast i+1). Relays share the parent bit.
public struct BlockProtection: Sendable {
    public typealias Aspect = SignalAspect
    public struct Telegram: Sendable {
        public let site: Double
        public let target: Double
        public let speed: Double
    }
    public private(set) var received: Telegram?
    public private(set) var count = 0
    private var previous = -1.0
    private var memory: [Int:Double] = [:]
    private var sectionSpeed = 120.0
    private var lineChange = false
    private let stationHold: Bool
    public private(set) var special = false
    public private(set) var displayState: UInt32 = 0
    private mutating func receive(_ site: Double, _ target: Double, _ speed: Double) {
        if site >= (received?.site ?? -1) { received = Telegram(site: site, target: target, speed: speed) }
        count += 1
    }
    // m3_wayside measured sites, converted via m3_driving.arc on the branch.
    let tokyo: Bool
    let shinagawa: Bool
    let kawasaki: Bool
    let extended: Bool
    let sites: [Double]
    let shift: Int
    let line: PracticeLine
    let stop: Double
    private let leaderStart: Double
    let following: Bool
    public private(set) var occupied: UInt32 = 0
    public private(set) var next = "大船出発"
    public private(set) var aspect = Aspect.clear
    public private(set) var limit = 120
    public private(set) var pattern = 120.0
    public private(set) var braking = false
    public private(set) var warning = false
    public private(set) var requiresReset = false
    public internal(set) var atc = DigitalATC()
    public var status: String { requiresReset ? "復帰待" : braking ? "制動" : warning ? "接近" : "正常" }

    init(line: PracticeLine, stop: Double, following: Bool, stationHold: Bool = false, extended: Bool = false, origin: Double = 0, kawasaki: Bool = false) {
        let tokyo = line == .tokaido && kawasaki && origin >= 39420
        self.tokyo = tokyo
        let shinagawa = line == .yokosuka ? origin >= 38790 : kawasaki && !tokyo && origin >= 27780
        let kawasaki = line == .yokosuka ? origin >= 17570 && !shinagawa : kawasaki
        self.shinagawa = shinagawa
        self.kawasaki = kawasaki
        self.extended = extended
        self.stationHold = stationHold
        self.line = line
        self.stop = stop
        self.following = following
        shift = extended || line == .tokaido ? 0 : 16
        sites = line == .keihin ? PracticeRun.keihinStops.map(\.metre) : extended ? (YokohamaSignals.section(line, kawasaki: kawasaki, shinagawa: shinagawa, tokyo: tokyo)).map(\.metres) : line == .tokaido ? [39,340,1030,1575,2760,3790,4510,4975,5157,5375]
            : [96.31,616.37,1033.95,1583.09,2761.83,3790.71,4510.54,4974.37,5375.32]
        let start = sites.firstIndex { $0 >= origin } ?? 0
        leaderStart = sites[min(start+4, sites.count-2)] + 400
        previous = origin-1
        update(front: origin, length: 0, seconds: 0, kmh: 0)
    }

    mutating func resetBrake() -> Bool {
        guard requiresReset, aspect != .stop, pattern > 0 else { return false }
        requiresReset = false
        braking = false
        return true
    }

    func blocks(front: Double, length: Double) -> UInt32 {
        var bits: UInt32 = 0
        for i in sites.indices {
            let end = i+1 < sites.count ? sites[i+1] : sites[i]+600
            if front >= sites[i] && front-length < end { bits |= 1 << (shift+i) }
        }
        return bits
    }

    mutating func update(front: Double, length: Double, seconds: Double, kmh: Double, specialActive: Bool = false) {
        // 120 km/h converted through m/s rounds to 120.00000000000001.
        // Allow just one representable step in both speed checks.
        if line == .keihin {
            limit = line.practiceLimitKPH
            special = specialActive
            atc.update(front: front, seconds: seconds, kmh: kmh, limit: Double(limit),
                       following: following, held: stationHold, emergency: special)
            pattern = atc.allowed
            next = atc.reason
            warning = kmh > 0 && kmh >= pattern - 5
            braking = atc.notch > 0
            return
        }
        // A virtual 300 m train waits ahead, then travels north.
        let leader: UInt32 = stationHold ? 1 << (shift+sites.count-1) : following ? blocks(front: leaderStart+max(0,seconds-240)*24, length: 300) : 0
        occupied = leader | blocks(front: front, length: length)
        special = specialActive
        let phase = special ? UInt32(Int(seconds*5)%5+1) : 0
        displayState = occupied | (phase << 28) | (extended ? (tokyo ? 0x82000000 : shinagawa ? 0x84000000 : kawasaki ? 0x88000000 : 0x80000000) : 0)
        limit = line == .tokaido && front >= stop ? 110 : line.practiceLimitKPH
        pattern = Double(limit)
        func approach(_ distance: Double, _ target: Double) -> Double {
            sqrt(pow(target/3.6,2) + 2*0.65*max(0,distance))*3.6
        }
        if line == .tokaido && previous < stop-600 && front >= stop-600 {
            lineChange = true
            receive(stop-600,stop,110)
        }
        if lineChange && front < stop {
            pattern = min(pattern, approach(stop-front,110))
        }
        let index = sites.firstIndex { $0 > front } ?? sites.count
        next = index == sites.count ? "区間外" : index == sites.count-1 ? "戸塚出発"
            : index == 0 ? "大船出発" : index <= 5 ? "第\(6-index)閉塞" : "第\(index-5)場内"
        if extended && index < sites.count {
            next = (YokohamaSignals.section(line, kawasaki: kawasaki, shinagawa: shinagawa, tokyo: tokyo))[index].name
        }
        func indication(_ i: Int) -> Aspect {
            extended ? Aspect.extended(i, line: line, occupied: leader, kawasaki: kawasaki, shinagawa: shinagawa, tokyo: tokyo) : Aspect.at(shift+i, occupied: leader)
        }
        aspect = indication(index)
        // Only crossing a beacon changes the stored telegram. A short-range
        // update loop allows a stopped train to receive a less restrictive aspect.
        var closeStop = false
        for i in sites.indices {
            let target = sites[i]
            guard previous < target else { continue }
            let distance = target-front
            guard distance <= 900 else { continue }
            let current = indication(i)
            for offset in [900.0,600,180,30] {
                let beacon = target-offset
                if beacon >= 0 && previous < beacon && beacon <= front {
                    memory[i] = current.speed
                    receive(beacon,target,current.speed)
                }
            }
            if distance > 0 && distance <= 30 && memory[i] != current.speed {
                memory[i] = current.speed
                receive(front,target,current.speed)
            }
            if distance <= 0 {
                sectionSpeed = current.speed
                memory[i] = nil
            } else if let speed = memory[i], speed < 120 {
                if speed == 0 && distance <= 20 { closeStop = true }
                pattern = min(pattern, approach(distance - (speed == 0 ? 10 : 0),speed))
            }
        }
        previous = front
        pattern = min(pattern,sectionSpeed)
        warning = kmh > 0 && kmh >= pattern-5
        if closeStop && kmh == 0 && (braking || pattern == 0) { requiresReset = true }
        if requiresReset || kmh > pattern.nextUp || pattern == 0 { braking = true }
        else if !closeStop && kmh <= max(0,pattern-4) { braking = false }
    }
}
