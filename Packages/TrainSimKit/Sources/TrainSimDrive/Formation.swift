public enum Formation: CaseIterable, Sendable {
    case auxiliary, main, combined

    public struct Car: Sendable {
        public let number: String
        public let motor: Bool
        public let doubleDeck: Bool
    }

    public static var commuterCars: [Car] {
        (1...10).map { Car(number: String($0), motor: [2,3,5,6,8,9].contains($0), doubleDeck: false) }
    }

    public func cars(_ profile: TrainProfile) -> [Car] {
        let motors: Set<Int>
        switch profile {
        case .e2331000: return Self.commuterCars
        case .e233: motors = [2,3,6,7,8,9]
        case .e231: motors = [2,3,8,9] // 国府津タイプ
        case .e235: motors = [2,3,6,7,9,10]
        }
        let base = (1...(profile == .e235 ? 11 : 10)).map {
            Car(number: String($0), motor: motors.contains($0), doubleDeck: $0 == 4 || $0 == 5)
        }
        let extra = (1...(profile == .e235 ? 4 : 5)).map {
            Car(number: profile == .e235 ? "増\($0)" : String(10+$0),
                motor: $0 == 2 || $0 == 3, doubleDeck: false)
        }
        switch self {
        case .main: return base
        case .auxiliary: return extra
        case .combined: return profile == .e235 ? extra + base : base + extra
        }
    }

    public enum Indication { case off, power, brake }

    public static func indication(_ car: Car, step: Int, acceleration: Double, speed: Double) -> Indication {
        guard car.motor, speed > 0 else { return .off }
        if step > 0 && acceleration > 0 { return .power }
        if step < 0 && acceleration < 0 { return .brake }
        return .off
    }
}
