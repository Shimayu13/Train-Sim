import Foundation

public struct CabLighting: Sendable, Equatable {
    // Six bits on the viewport link. Code zero is the default midday preset.
    public static let hours = [12,5,6,7,8,9,10,11,13,14,15,16,17,18,19,22]
    public static let weather = ["晴れ","曇り","雨","霧"]
    public let code: Int
    public init(_ value: Int = 0) { code = (0..<64).contains(value) ? value : 0 }
    public var hour: Int { Self.hours[code % 16] }
    public var sky: Int { code / 16 }

    // Equinox, JST standard meridian 135 E. East, north, up, weather.
    var sun: SIMD4<Float> {
        let lat = Float(35.354) * .pi / 180
        let angle = (Float(hour-12)*15 + 4.531) * .pi / 180
        return [-sin(angle), -sin(lat)*cos(angle), cos(lat)*cos(angle), Float(sky)]
    }
}
