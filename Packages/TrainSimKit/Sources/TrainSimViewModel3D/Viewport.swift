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

/// One planar mapping for the Metal frustum, cab artwork and calibration marks.
/// Ratios are relative to the Mac viewport width, excluding the bezel.
public struct CabAlignment: Sendable {
    public let width, height, ratio, gap, aspect, horizon: Double
    public init(width: Double, height: Double, ratio: Double, gap: Double, aspect: Double, horizon: Double) {
        self.width = max(1,width)
        self.height = max(1,height)
        self.ratio = max(0.1,ratio)
        self.gap = gap
        self.aspect = max(0.1,aspect)
        self.horizon = horizon
    }
    public var frontWidth: Double { width / ratio }
    public var frontHeight: Double { frontWidth / aspect }
    public var bezel: Double { gap * frontWidth }
    public var eyeY: Double { horizon * height }
    public var deskY: Double { eyeY + 0.44 * frontHeight }
    public var roofY: Double { eyeY - 0.56 * frontHeight }
    public func ratioForDesk(at y: Double) -> Double {
        min(2.5,max(0.2,0.44 * width / (aspect * max(1,y-eyeY))))
    }
    public func projection(right: Bool) -> WindowProjection {
        WindowProjection(right:right, widthRatio:Float(ratio), gapRatio:Float(gap),
                         horizon:Float(horizon), mainAspect:Float(aspect), padAspect:Float(width/height))
    }
}
