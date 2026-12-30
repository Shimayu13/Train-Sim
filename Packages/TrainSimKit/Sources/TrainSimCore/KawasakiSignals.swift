public extension YokohamaSignals {
    // Provisional training blocks. Indices 16...26 map to Metal slots 80...90.
    static let toKawasaki: [(metres: Double, lamps: Int, name: String)] = tokaido + [
        (18400,4,"8閉塞"), (19500,4,"7閉塞"), (20600,4,"6閉塞"), (21700,4,"5閉塞"),
        (22800,4,"4閉塞"), (23900,4,"3閉塞"), (25000,4,"2閉塞"), (26100,4,"1閉塞"),
        (26900,4,"川崎1場内"), (27400,4,"川崎2場内"), (27820,4,"川崎1出発")
    ]
}

public extension YokohamaSignals {
    // The Kawasaki departure is shared by both protection sections (slot 90).
    static let shinagawa: [(metres: Double, lamps: Int, name: String)] = [
        toKawasaki[26],
        (28700,4,"9閉塞"), (29800,4,"8閉塞"), (30900,4,"7閉塞"),
        (32000,4,"6閉塞"), (33100,4,"5閉塞"), (34200,4,"4閉塞"),
        (35300,4,"3閉塞"), (36400,4,"2閉塞"), (37500,4,"1閉塞"),
        (38300,4,"品川1場内"), (39000,4,"品川2場内"), (39465,4,"品川1出発")
    ]
}

public extension YokohamaSignals {
    // Shared Shinagawa departure, followed by training signals in slots 103...112.
    static let tokyo: [(metres: Double, lamps: Int, name: String)] = [
        shinagawa[12], (40300,4,"4閉塞"), (41200,4,"3閉塞"), (42100,4,"2閉塞"),
        (43000,4,"1閉塞"), (43750,4,"新橋1場内"), (44315,4,"新橋1出発"),
        (44950,4,"1閉塞"), (45500,4,"東京1場内"), (45850,4,"東京2場内"), (46180,4,"東京1出発")
    ]

    static let joNorth: [(metres: Double, lamps: Int, name: String)] = [
        (17624,3,"横浜出発"),
        (18700,4,"1閉塞"),
        (19800,4,"2閉塞"),
        (20900,4,"3閉塞"),
        (22000,4,"4閉塞"),
        (23100,4,"5閉塞"),
        (24200,4,"6閉塞"),
        (25300,4,"7閉塞"),
        (26400,4,"8閉塞"),
        (27500,4,"9閉塞"),
        (28600,4,"10閉塞"),
        (29350,4,"新川崎場内"),
        (29770,4,"新川崎出発"),
        (30700,4,"13閉塞"),
        (31800,4,"武蔵小杉場内"),
        (32425,4,"武蔵小杉出発"),
        (33300,4,"16閉塞"),
        (34400,4,"17閉塞"),
        (35500,4,"18閉塞"),
        (36600,4,"19閉塞"),
        (37700,4,"20閉塞"),
        (38400,4,"西大井場内"),
        (38876,4,"西大井出発"),
    ]
    static let joCity: [(metres: Double, lamps: Int, name: String)] = [
        (38876,4,"西大井出発"),
        (39900,4,"1閉塞"),
        (41000,4,"2閉塞"),
        (42000,4,"品川場内"),
        (42504,4,"品川出発"),
        (43500,4,"5閉塞"),
        (44600,4,"6閉塞"),
        (45700,4,"7閉塞"),
        (46700,4,"新橋場内"),
        (47241,4,"新橋出発"),
        (48100,4,"10閉塞"),
        (48700,4,"東京場内"),
        (49163,4,"東京出発"),
    ]
    static func section(_ line: PracticeLine, kawasaki: Bool, shinagawa: Bool, tokyo: Bool)
        -> [(metres: Double, lamps: Int, name: String)] {
        if line == .yokosuka { return shinagawa ? joCity : kawasaki ? joNorth : yokosuka }
        if tokyo { return self.tokyo }
        if shinagawa { return self.shinagawa }
        return kawasaki ? toKawasaki : tokaido
    }
}
