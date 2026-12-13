public enum PairingQR {
    private static let prefix = "TrainSim:M2:1:"
    public static func encode(_ code: String, viewport: Bool = false) -> String { (viewport ? "TrainSim:Pad:1:" : prefix) + code }
    public static func decode(_ text: String, viewport: Bool = false) -> String? {
        let prefix = viewport ? "TrainSim:Pad:1:" : Self.prefix
        guard text.hasPrefix(prefix) else { return nil }
        let key = String(text.dropFirst(prefix.count))
        guard key.count == 16, key.allSatisfy(CabLink.alphabet.contains) else { return nil }
        return key
    }
}

public enum HandleInput {
    // A wider detent makes it easier to stop at neutral. Hysteresis suppresses jitter.
    public static func target(position: Double, previous: Int) -> Int {
        let limit = previous == 0 ? 0.84 : 0.72
        if abs(position) < limit { return 0 }
        if abs(position - Double(previous)) < 0.60 { return previous }
        return Int(min(5,max(-8,position)).rounded())
    }

    // Coalesce intermediate positions while waiting for the host, but never skip N.
    public static func next(confirmed: Int, target: Int) -> Int {
        confirmed * target < 0 ? 0 : target
    }
}
