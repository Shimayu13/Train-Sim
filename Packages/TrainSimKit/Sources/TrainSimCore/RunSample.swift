/// One host tick. All measurements use SI units.
public struct RunSample: Codable, Equatable, Sendable {
    public enum Notch: Codable, Equatable, Sendable {
        case power(UInt8), neutral, brake(UInt8)

        public var label: String {
            switch self {
            case .power(let step): "P" + String(step)
            case .neutral: "N"
            case .brake(let step): "B" + String(step)
            }
        }
    }

    public let tick: UInt64
    public let notch: Notch
    public let positionMeters: Double
    public let speedMetersPerSecond: Double
    /// Nil when no frame was rendered during this tick.
    public let frameSeconds: Double?

    public init(tick: UInt64, notch: Notch, positionMeters: Double,
                speedMetersPerSecond: Double, frameSeconds: Double? = nil) {
        self.tick = tick
        self.notch = notch
        self.positionMeters = positionMeters
        self.speedMetersPerSecond = speedMetersPerSecond
        self.frameSeconds = frameSeconds
    }
}
