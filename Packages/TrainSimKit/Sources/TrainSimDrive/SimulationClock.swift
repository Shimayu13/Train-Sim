public enum SimulationClock {
    public static let ticksPerSecond = 60
    public static func seconds(at tick: UInt64) -> Double {
        Double(tick) / Double(ticksPerSecond)
    }
}
