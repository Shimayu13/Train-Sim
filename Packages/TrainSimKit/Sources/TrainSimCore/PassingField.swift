import Foundation

/// Acoustic power for one car. Sum cars independently on each side of the cab.
public enum PassingField {
    public static func power(along:Float, lateral:Float, height:Float, relativeSpeed:Float) -> Float {
        let separation = max(3.5, hypot(lateral,height))
        let reach = abs(along)
        guard separation < 45, reach < 60 else { return 0 }
        // Distance to a 20 m body, plus the nearer of its two bogies.
        let gap = max(0,reach-10)
        let body = 1 / (1 + gap*gap/38)
        let axle = reach-6.8
        let bogie = 1 / (1 + axle*axle/5)
        let fade = min(1,(60-reach)/18)*min(1,(45-separation)/15)
        let speed = min(1.10,0.09 + abs(relativeSpeed)/60)
        let level = speed*fade*(4/separation)*(0.66*body+0.35*bogie)
        return level*level
    }
}
