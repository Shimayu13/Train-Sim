public struct TileID: Hashable, Codable, Sendable {
    public let east: Int
    public let north: Int

    public init(east: Int, north: Int) {
        self.east = east
        self.north = north
    }
}
