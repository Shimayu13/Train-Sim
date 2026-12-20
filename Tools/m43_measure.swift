import Foundation
import TrainSimDrive
for profile in TrainProfile.allCases {
    for formation in Formation.allCases {
        let n = formation.cars(profile).count
        var run = PracticeRun(profile: profile)
        run.select(5)
        while run.speed * 3.6 < 100 && run.tick < 7200 { run.advance(cars: n) }
        let time = Double(run.tick)/60
        let x = run.position
        run.select(-8)
        while run.speed > 0 && run.tick < 12000 { run.advance(cars: n) }
        print(profile, n, String(format:"%.1f s %.1f m",time,run.position-x))
    }
}
