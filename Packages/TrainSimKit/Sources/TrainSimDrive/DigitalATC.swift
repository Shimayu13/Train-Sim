import Foundation

/// Training approximation. Block boundaries, response times and deceleration
/// are scenario parameters, not measured data from the railway.
public struct DigitalATC: Sendable {
    var station = 1
    public private(set) var allowed = 90.0
    public private(set) var target = 0.0
    public private(set) var reason = "駅通過防止"
    public private(set) var leaderRear: Double?
    public private(set) var notch = 0

    mutating func update(front: Double, seconds: Double, kmh: Double, limit: Double,
                         following: Bool, held: Bool, emergency: Bool) {
        let stops = PracticeRun.keihinStops
        let origin = stops[0].metre
        target = stops[station].metre + 3
        reason = "駅通過防止"
        // A simulated leader occupies 200 m detection sections. The stop
        // authority advances in whole sections, never with the leader's nose.
        if following {
            let rear = origin + 850 + max(0, seconds - 65) * 17
            leaderRear = rear
            let boundary = origin + floor((rear - origin) / 200) * 200 - 15
            if boundary < target {
                target = boundary
                reason = "先行列車"
            }
        }
        if held && station == 1 && seconds < 120 {
            target = min(target, stops[station].metre - 120)
            reason = "進路未開通"
        }
        if emergency { target = front; reason = "非常停止" }
        // Integrate a constant service braking curve backwards with 0.45 s
        // response allowance. The operator remains responsible for berthing.
        let distance = max(0, target - front)
        let rate = 0.72
        let delay = rate * 0.45
        allowed = min(limit, 3.6 * (sqrt(delay * delay + 2 * rate * distance) - delay))
        let excess = kmh - allowed
        if emergency || distance == 0 {
            notch = 8
        } else if kmh > allowed.nextUp || (notch > 0 && excess > -2 && kmh > 0) {
            notch = excess > 2 ? 8 : excess > 0.5 ? 6 : excess > -0.5 ? 5 : 4
        } else {
            notch = 0
        }
    }
}
