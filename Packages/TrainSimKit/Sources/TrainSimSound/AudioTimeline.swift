public enum AudioTimeline {
    public static func sampleIndex(seconds: Double, sampleRate: Double) -> Double {
        (seconds * sampleRate).rounded()
    }
}
