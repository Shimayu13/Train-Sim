import SwiftUI
import CoreImage.CIFilterBuiltins
import simd

public struct PhotoAlignment: Sendable, Equatable {
    public let ratio, horizon, gap: Double
    public let right: Bool
    public init?(ratio: Double, horizon: Double, gap: Double, right: Bool) {
        guard (0.2...2.5).contains(ratio), (0.05...0.95).contains(horizon),
              (-0.015...0.35).contains(gap) else { return nil }
        self.ratio = ratio
        self.horizon = horizon
        self.gap = max(0,gap)
        self.right = right
    }

    // Ordered TL, TR, BL, BR. Mapping each QR centre through the inverse
    // Mac homography also removes rotation and perspective from the camera.
    public static func solve(_ points: [CGPoint]) -> Self? {
        guard points.count == 8 else { return nil }
        let v = points.map { SIMD3<Double>($0.x,$0.y,1) }
        let basis = simd_double3x3(columns:(v[0],v[1],v[2]))
        guard abs(basis.determinant) > 1e-8 else { return nil }
        let weights = basis.inverse * v[3]
        let quad = simd_double3x3(columns:(v[0] * -weights.x,v[1] * weights.y,v[2] * weights.z))
        guard abs(quad.determinant) > 1e-8 else { return nil }
        let inverse = quad.inverse
        let pad = v.suffix(4).map { p -> SIMD2<Double> in
            let t = inverse * p
            let z = t.x + t.y + t.z
            return SIMD2(0.12 + 0.76*t.y/z, 0.18 + 0.64*t.z/z)
        }
        let top = pad[1]-pad[0], bottom = pad[3]-pad[2]
        let left = pad[2]-pad[0], right = pad[3]-pad[1]
        let dx = (top.x+bottom.x)/2, dy = (left.y+right.y)/2
        guard dx > 0, dy > 0, abs(top.x-bottom.x) < dx*0.09, abs(left.y-right.y) < dy*0.09,
              max(abs(top.y),abs(bottom.y)) < dy*0.09, max(abs(left.x),abs(right.x)) < dx*0.09 else { return nil }
        let center = (pad[0]+pad[1]+pad[2]+pad[3])/4
        let width = dx/0.76
        return Self(ratio:width,horizon:0.5+(0.56-center.y)*0.64/dy,
                    gap:abs(center.x-0.5)-(1+width)/2,right:center.x > 0.5)
    }

    // Signed width encodes placement. Six bytes fit into three 16-bit fields.
    var bytes: [UInt8] {
        [right ? ratio : -ratio,horizon,gap].flatMap { n in
            withUnsafeBytes(of:Int16((n*10000).rounded()).littleEndian) { Array($0) }
        }
    }
    init?(bytes:[UInt8]) {
        guard bytes.count == 6 else { return nil }
        func value(_ i:Int) -> Double {
            Double(Int16(bitPattern:UInt16(bytes[i]) | UInt16(bytes[i+1]) << 8))/10000
        }
        self.init(ratio:abs(value(0)),horizon:value(2),gap:value(4),right:value(0)>0)
    }
}

public struct AlignmentTargets: View {
    let pad: Bool
    public init(pad: Bool) { self.pad = pad }
    private static let images: [CGImage?] = {
        let context = CIContext()
        return (0..<8).map { i in
            let qr = CIFilter.qrCodeGenerator()
            qr.message = Data("TSALIGN\(i)".utf8)
            qr.correctionLevel = "M"
            guard let image = qr.outputImage else { return nil }
            return context.createCGImage(image,from:image.extent)
        }
    }()
    public var body: some View {
        GeometryReader { geo in
            let s = geo.size
            let d = min(s.width*0.16,s.height*0.25)
            ZStack {
                Color(white:0.16)
                Text(pad ? "iPad  /  位置合わせ" : "両画面の8個の印をiPhoneで撮影")
                    .foregroundStyle(.white).font(.headline)
                ForEach(0..<4,id:\.self) { i in
                    if let image = Self.images[i+(pad ? 4 : 0)] {
                        Image(decorative:image,scale:1).interpolation(.none).resizable()
                            .frame(width:d,height:d).padding(d*0.2).background(.white)
                            .position(x:s.width*(i%2 == 0 ? 0.12 : 0.88),y:s.height*(i<2 ? 0.18 : 0.82))
                    }
                }
            }
        }
    }
}

import Vision

extension PhotoAlignment {
    public static func detect(_ image: CGImage) -> Self? {
        let request = VNDetectBarcodesRequest()
        request.symbologies = [.qr]
        do { try VNImageRequestHandler(cgImage:image).perform([request]) } catch { return nil }
        var points: [Int:CGPoint] = [:]
        for item in request.results ?? [] {
            guard let text = item.payloadStringValue, text.hasPrefix("TSALIGN"),
                  let index = Int(text.dropFirst(7)), (0...7).contains(index) else { continue }
            // Diagonals intersect at the projective centre, independent of camera rotation.
            let a = item.topLeft, b = item.topRight
            let dx = item.bottomRight.x-a.x, dy = item.bottomRight.y-a.y
            let ex = item.bottomLeft.x-b.x, ey = item.bottomLeft.y-b.y
            let det = dx*ey-dy*ex
            guard abs(det) > 1e-9 else { continue }
            let f = ((b.x-a.x)*ey-(b.y-a.y)*ex)/det
            points[index] = CGPoint(x:a.x+f*dx,y:a.y+f*dy)
        }
        return solve((0..<8).compactMap { points[$0] })
    }
}
