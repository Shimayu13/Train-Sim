/// Evaluate the leading car once in path coordinates. Every car uses the
/// same clock and adds its rigid offset only after acceleration and dwell.
public struct TrafficSchedule: Sendable {
    public let stops: [Double]
    public init(stops: [Double]) { self.stops = stops.sorted() }

    public func motion(time: Double, start: Double, period: Double, speed: Double)
        -> (position: Double, velocity: Double) {
        let v = abs(speed)
        guard v > 0 else { return (start,0) }
        let ramp = v / 0.8
        let half = v * ramp / 2
        let dwell = 20.0
        let cycle = period/v + Double(stops.count)*(dwell+ramp)
        let phase = time + (speed > 0 ? start : -start)/period*cycle
        var t = phase - (phase/cycle).rounded(.down)*cycle
        func result(_ x: Double, _ u: Double) -> (Double,Double) {
            speed > 0 ? (x,u) : (period-x,-u)
        }
        for i in stops.indices {
            let x = speed > 0 ? stops[i] : period-stops[stops.count-1-i]
            let local = t - (x-half)/v
            if local < 0 { break }
            if local < ramp {
                let left = ramp-local
                return result(x-0.4*left*left,0.8*left)
            }
            let depart = local-ramp-dwell
            if depart < 0 { return result(x,0) }
            if depart < ramp { return result(x+0.4*depart*depart,0.8*depart) }
            t -= dwell+ramp
        }
        return result(t*v,v)
    }
}
