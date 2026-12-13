public enum Viewport: Sendable {
    case front, extensionLeft, extensionRight
}

/// Provisional practice-cab geometry. X is positive to the driver's right.
/// The camera stays parallel to the track; do not aim it at the centre line.
public struct CabEye: Sendable {
    public let lateralMeters: Float
    public let heightMeters: Float
    public let setbackMeters: Float

    public init(lateralMeters: Float = -0.65, heightMeters: Float = 2.65,
                setbackMeters: Float = 3.2) {
        self.lateralMeters = lateralMeters
        self.heightMeters = heightMeters
        self.setbackMeters = setbackMeters
    }

    public func position(frontMeters: Double) -> SIMD3<Float> {
        [lateralMeters, heightMeters, Float(frontMeters) - setbackMeters]
    }
}

/// Maps local normalized screen coordinates onto the Mac's projection plane.
public struct WindowProjection: Equatable, Sendable {
    public let transform: SIMD4<Float>
    public init() { transform = [1,1,0,0] }
    public init(right: Bool, widthRatio: Float, gapRatio: Float, horizon: Float,
                mainAspect: Float, padAspect: Float) {
        let sy = widthRatio * mainAspect / padAspect
        let dx = (1 + widthRatio + 2*gapRatio) * (right ? 1 : -1)
        transform = [widthRatio,sy,dx,-0.12 - sy*(1-2*horizon)]
    }
}
