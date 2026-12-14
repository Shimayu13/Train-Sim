import TrainSimViewModel3D
import SwiftUI
import ImageIO

// Coordinates are in design points. The glazing stretches independently of the instruments.
public struct CabPaint {
    public let g: GraphicsContext
    public init(g: GraphicsContext) { self.g = g }
    public func color(_ rgb: Int) -> Color {
        Color(red: Double(rgb >> 16)/255, green: Double(rgb >> 8 & 255)/255, blue: Double(rgb & 255)/255)
    }
    public func fill(_ path: Path, _ palette: [Int]) {
        let b = path.boundingRect
        if palette.count == 1 { g.fill(path, with: .color(color(palette[0]))) }
        else {
            g.fill(path, with: .linearGradient(Gradient(colors: palette.map(color)),
                startPoint: CGPoint(x:b.midX,y:b.minY), endPoint: CGPoint(x:b.midX,y:b.maxY)))
        }
    }
    public func box(_ x: Double,_ y: Double,_ w: Double,_ h: Double,_ colors: [Int],_ r: Double = 0) {
        fill(Path(roundedRect: CGRect(x:x,y:y,width:w,height:h), cornerRadius:r),colors)
    }
    public func disc(_ x: Double,_ y: Double,_ r: Double,_ colors: [Int]) {
        fill(Path(ellipseIn:CGRect(x:x-r,y:y-r,width:r*2,height:r*2)),colors)
    }
    public func shape(_ xy: [Double],_ colors: [Int]) {
        var p = Path()
        p.addLines(stride(from:0,to:xy.count,by:2).map { CGPoint(x:xy[$0],y:xy[$0+1]) })
        p.closeSubpath()
        fill(p,colors)
    }
    public func label(_ s: String,_ x: Double,_ y: Double,_ size: Double,_ ink: Int = 0xf2f7ff) {
        g.draw(Text(s).font(.system(size:size,weight:.semibold,design:.monospaced))
            .foregroundColor(color(ink)), at:CGPoint(x:x,y:y))
    }
}

/// Both screens crop the same drawing. The Mac spans 0...1400; the side
/// views extend beyond that interval, including the hidden strip under the bezel.
public enum CabShell {
    public static func consoleHeight(width: Double, availableHeight: Double) -> Double {
        min(availableHeight * 0.43, width * 310 / 1400)
    }

    public static func consoleHeight(width: Double, windshieldHeight: Double) -> Double {
        consoleHeight(width:width, availableHeight:windshieldHeight / 0.57)
    }

    public static let trim = [0x202830,0x717c87,0x38424d,0x161c24]
    public static let rubber = [0x10161e,0x3a4856,0x151e28,0x090e14]
    public static let metal = [0x52616f,0xd1dce1,0x8998a6,0x42515e]
    public static let shade = [0x293542,0x505d6b,0x343f4c]
    public static let ivory = [0xc7d3da,0x8595a4]
    public static let chrome = [0x313d49,0x9caebb,0xdce4e8,0x7b8a98,0x28323c]

    public enum WindowStyle: Sendable { case e231, e233, e235 }

    /// Project the two physical walls independently. The front edge of
    /// each side window is farther from the driver than the sliding sash.
    public static func glazing(_ context: GraphicsContext, style: WindowStyle, plan: CabPlan) {
        let p = CabPaint(g:context)
        let post = plan.sealX
        let left = plan.project(x:-post,height:0,depth:plan.windscreen).x
        let right = plan.project(x:post,height:0,depth:plan.windscreen).x
        let head = plan.project(x:0,height:0.275,depth:plan.windscreen).y
        p.box(left-1,-2000,right-left+2,2000+head,shade)
        p.box(left-1,head-92,right-left+2,92,[0x49535f,0x83909b,0x4f5e6d])
        p.box(left-1,head-11,right-left+2,11,metal)
        let blindWidth = min(1040,right-left-22)
        fitting(.blind,context,CGRect(x:left+8,y:head-96,width:blindWidth,height:96))
        for x in [left+36,left+blindWidth-30] {
            let end = style == .e233 ? x+(x == left+36 ? 19 : -19) : x
            p.shape([x,head-10,x+9,head-10,end+9,314,end,314],[0x191c21,0x696874])
            p.box(end-4,310,18,7,trim)
            p.disc(x+12,head-67,4,chrome)
        }
        if style != .e231 {
            let axis = (left+right)/2
            let unit = (right-left)/2.6
            var roof = context
            roof.translateBy(x:axis,y:head-90)
            roof.scaleBy(x:unit,y:unit)
            let r = CabPaint(g:roof)
            for sign in [-1.0,1.0] {
                r.shape([sign*0.4,-0.36,sign*0.2,-0.36,sign*0.2,0,sign*0.4,-0.06],metal)
                for j in 0..<9 {
                    r.box(sign*0.094-0.074,-0.034-Double(j)*0.034,0.148,0.013,trim,0.006)
                }
            }
            r.box(-0.2,0,0.4,0.066,metal,0.006)
            r.box(-0.19,0.066,0.38,0.019,trim)
        }
        let blade = left + 67
        p.shape([blade,226,blade+6,226,blade+19,482,blade+13,482],[0x444952,0x11161a])
        p.shape([blade+10,392,blade+19,390,blade+93,500,blade+84,500],[0x191f27])
        p.box(blade+7,351,12,52,trim,3)

        for direction in [-1.0,1.0] {
            let wall = direction * plan.wall
            let front = plan.project(x:wall,height:0,depth:plan.windscreen).x
            let upper = direction < 0 ? left : right
            let sill = plan.project(x:direction*(post-0.12),height:0,depth:plan.windscreen).x
            let inner = style == .e233 ? sill : upper
            let lean = upper-inner
            let outside = direction*6500
            let radius = style == .e235 ? 0.082 : (style == .e233 ? 0.05 : 0.02)
            func point(_ depth:Double,_ h:Double) -> CGPoint {
                let v = plan.project(x:wall,height:h,depth:depth)
                return CGPoint(x:v.x,y:v.y)
            }
            // Construct nested rounded openings on the wall BEFORE projecting.
            func opening(_ inset:Double) -> Path {
                let z0 = plan.sideRear-inset, z1 = plan.sideFront+inset
                let hi = 0.216+inset, lo = -0.247-inset, r = radius+inset
                var path = Path()
                let arcs = [(z1-r,hi-r),(z0+r,hi-r),(z0+r,lo+r),(z1-r,lo+r)]
                for (i,c) in arcs.enumerated() {
                    for j in 0...12 {
                        let a = (Double(i)+Double(j)/12)*Double.pi/2
                        let q = point(c.0+r*cos(a),c.1+r*sin(a))
                        if i == 0 && j == 0 { path.move(to:q) } else { path.addLine(to:q) }
                    }
                }
                path.closeSubpath()
                return path
            }
            var surround = Path(CGRect(x:min(front,outside),y:-3000,width:abs(front-outside),height:7000))
            surround.addPath(opening(0.043))
            context.fill(surround,with:.linearGradient(Gradient(colors:[0x485461,0x99a9b8,0x536472].map(p.color)),
                startPoint:CGPoint(x:front,y:0),endPoint:CGPoint(x:front,y:600)),style:FillStyle(eoFill:true))
            for (outer,inside,ink) in [(0.044,0.035,0xb7c6ce),(0.036,0.008,0x121b25),(0.009,0.0,0x374858)] {
                var ring = opening(outer)
                ring.addPath(opening(inside))
                context.fill(ring,with:.color(p.color(ink)),style:FillStyle(eoFill:true))
            }
            var glass = context
            glass.clip(to:opening(0))
            glass.fill(opening(0),with:.color(p.color(0x486c86).opacity(0.08)))
            let a = point(plan.mullion-0.012,0).x
            let b = point(plan.mullion+0.012,0).x
            CabPaint(g:glass).box(min(a,b),-1500,abs(b-a),3500,rubber,0)
            func edge(_ h:Double,_ thickness:Double,_ colors:[Int]) {
                let corners = [point(plan.sideRear,h),point(plan.windscreen,h),
                               point(plan.windscreen,h-thickness),point(plan.sideRear,h-thickness)]
                var strip = Path()
                strip.addLines(corners)
                strip.closeSubpath()
                p.fill(strip,colors)
            }
            // The bake uses a 1 m eye-to-wall distance. Only the horizontal
            // projection scales with lateral eye movement; pitch stays fixed.
            let part: Part = switch style {
            case .e231: .window231
            case .e233: .window233
            case .e235: .window235
            }
            let horizontal = 945 * abs(wall-plan.eyeX)
            let vertical = 250 * 1.35 * plan.aspect
            var frame = context
            frame.translateBy(x:700,y:280)
            frame.scaleBy(x:direction,y:1)
            fitting(part,frame,CGRect(x:horizontal*0.65,y:-vertical*0.8,
                                      width:2*horizontal,height:1.6*vertical))
            edge(0.31,0.04,metal)
            edge(-0.29,0.025,rubber)
            edge(-0.315,0.055,metal)
            p.shape([front+direction,-1200,inner+lean,-1200,inner+lean,head,inner,500,front+direction,500],
                    [0x55636f,0x8592a1,0xc3cfd7,0x697887])
            // The pillar occupies the side wall only, outside the front seal.
            let rearEdge = point(plan.pillarRear,0).x
            var sidePost = context
            sidePost.translateBy(x:front,y:0)
            sidePost.scaleBy(x:direction,y:1)
            fitting(.post,sidePost,CGRect(x:0,y:0,width:abs(rearEdge-front),height:500))
            p.shape([inner+lean,head,front,head,front,500,inner,500],metal)
            let lip = direction * 8
            p.shape([inner+lean,head,inner+lean+lip,head,inner+lip,500,inner,500],rubber)
        }
    }

    private enum Part: String, CaseIterable, Sendable {
        case window231 = "Window231", window233 = "Window233", window235 = "Window235"
        case controls = "Controls", grip = "Grip", post = "Post", blind = "Blind"
    }
    private static let parts: [Part:CGImage] = Dictionary(uniqueKeysWithValues:Part.allCases.map { part in
        (part,load(part.rawValue))
    }).compactMapValues { $0 }

    public static func interior(style:WindowStyle,driver:Bool) -> CGImage? {
        let prefix = switch style {
        case .e231: "E231"
        case .e233: "E233"
        case .e235: "E235"
        }
        return load(prefix + (driver ? "-Driver" : "Interior"))
    }

    private static func load(_ name:String) -> CGImage? {
        guard let url = Bundle.module.url(forResource:name,withExtension:"png"),
              let source = CGImageSourceCreateWithURL(url as CFURL,nil) else { return nil }
        return CGImageSourceCreateImageAtIndex(source,0,nil)
    }

    private static func fitting(_ part:Part,_ g:GraphicsContext,_ rect:CGRect) {
        if let image = parts[part] {
            g.draw(Image(decorative:image,scale:2),in:rect)
        }
    }

    public static func controller(_ p:CabPaint,step:Int,label:String) {
        // Same pitch, distance and principal point as Tools/fittings.py.
        func project(_ x:Double,_ forward:Double,_ height:Double) -> CGPoint {
            let pitch = 27.0 * Double.pi / 180
            let scale = 1350 / (1350 + forward*cos(pitch) - height*sin(pitch))
            return CGPoint(x:700+(x-700)*scale,y:250-(forward*sin(pitch)+height*cos(pitch))*scale)
        }
        let mark = project(353,(1-Double(step)*4.35)*2.2,7.2)
        p.box(mark.x-13,mark.y-1.6,26,3.2,[0xffffff],1)
        let pivot = project(309,-29,6)
        let angle = (12-Double(step)*4.2)*Double.pi/180
        let grip = project(309,-29+54*sin(angle),6+54*cos(angle))
        p.shape([pivot.x-9,pivot.y,pivot.x+9,pivot.y,grip.x+8,grip.y,grip.x-8,grip.y],
                [0x30363a,0xeae1cd,0x626568])
        fitting(.grip,p.g,CGRect(x:grip.x-48,y:grip.y-13,width:96,height:30))
        p.label(label,223,257,17)
    }

    /// Project both crops about the same hinge at the rear edge of the worktop.
    public static func rake(style:WindowStyle,sx:Double,sy:Double) -> ProjectionTransform {
        let depth = style == .e235 ? 0.085 : 0.055
        var t = ProjectionTransform()
        t.m31 = depth*700*sx
        t.m21 = -depth*700*sx/(214*sy)
        t.m22 = 208.0/214
        t.m23 = -depth/(214*sy)
        t.m33 = 1+depth
        return t
    }

    private struct Dashboard: Sendable {
        let face: CGImage
        let bezel: CGImage
        init?(_ name: String) {
            guard let image = CabShell.load(name),
                  let frame = image.cropping(to:CGRect(x:568*2,y:12*2,width:282*2,height:196*2))
            else { return nil }
            face = image
            bezel = frame
        }
    }
    private static let dashboards: [WindowStyle:Dashboard] =
        [.e231:Dashboard("E231"),.e233:Dashboard("E233"),.e235:Dashboard("E235")].compactMapValues { $0 }

    public static func bezel(_ p: CabPaint, style: WindowStyle) {
        if let image = dashboards[style]?.bezel {
            p.g.draw(Image(decorative:image,scale:2),in:CGRect(x:0,y:0,width:282,height:196))
        }
    }

    // Blender bake extends 200 points beyond the Mac into the adjacent view.
    public static func housing(_ p: CabPaint, style: WindowStyle) {
        if style == .e233 {
            p.shape([166,3,180,3,180,214,110,214],[0x53606a,0x13171b,0x454d53])
            p.shape([1540,3,1550,3,1604,214,1540,214],[0x53606a,0x13171b,0x454d53])
        }
        if let face = dashboards[style]?.face {
            p.g.draw(Image(decorative:face,scale:2),in:CGRect(x:0,y:0,width:1600,height:214))
        } else {
            p.box(150,0,1408,214,trim,8)
        }
        if style != .e231 {
            let start = style == .e233 ? 166.0 : 149.0
            p.box(start,203,1558-start,11,[0x505660,0x1a1f25,0x090c11],3)
            for x in [start,1542.0] {
                p.box(x,5,16,205,[0x565d66,0x191c22,0x30343b],4)
            }
        }
    }

    public static func deck(_ p: CabPaint, style: WindowStyle) {
        var front = p.g
        var foot = Path()
        foot.addLines([CGPoint(x:0,y:207),CGPoint(x:1076,y:207),CGPoint(x:1600,y:231),
                       CGPoint(x:1600,y:244),CGPoint(x:0,y:244)])
        foot.closeSubpath()
        front.clip(to:foot)
        worktop(CabPaint(g:front),style:style)
        var knobs = p.g
        knobs.clip(to:Path(CGRect(x:0,y:160,width:1600,height:80)))
        fitting(.controls,knobs,CGRect(x:0,y:160,width:1600,height:80))
    }

    private static let standardDesk = load("Desk")
    private static let suburbanDesk = load("Desk235")

    /// Draw the same perspective bake behind the sloping panel and under the controls.
    public static func worktop(_ p: CabPaint, style: WindowStyle) {
        let image = style != .e231 ? suburbanDesk ?? standardDesk : standardDesk
        if let image {
            p.g.draw(Image(decorative:image,scale:2),in:CGRect(x:-400,y:-80,width:3400,height:700))
        }
    }
}

/// The visor and housing turn together at the left edge of the right display.
public struct CabFascia: View {
    let sx, sy: Double
    let style: CabShell.WindowStyle
    let instruments: (CabPaint) -> Void
    let status: (CabPaint) -> Void
    private let hinge = 1076.0

    public init(sx:Double, sy:Double, style:CabShell.WindowStyle,
                instruments:@escaping (CabPaint)->Void = { _ in },
                status:@escaping (CabPaint)->Void = { _ in }) {
        self.sx = sx
        self.sy = sy
        self.style = style
        self.instruments = instruments
        self.status = status
    }

    private var turn: ProjectionTransform {
        var t = ProjectionTransform()
        let angle = 22.0 * Double.pi / 180
        t.m11 = cos(angle)
        t.m13 = -sin(angle)/(2650*sx)
        t.m12 = 0.014*sy/sx
        return t
    }

    public var body: some View {
        ZStack(alignment:.topLeading) {
            Canvas { c,_ in
                c.scaleBy(x:sx,y:sy)
                let p = CabPaint(g:c)
                CabShell.housing(p,style:style)
                instruments(p)
            }
            .frame(width:(hinge+1)*sx,height:214*sy).clipped()
            Canvas { c,_ in
                c.scaleBy(x:sx,y:sy)
                c.translateBy(x:-hinge,y:0)
                c.clip(to:Path(CGRect(x:hinge,y:0,width:524,height:214)))
                CabShell.housing(CabPaint(g:c),style:style)
                c.translateBy(x:1083,y:12)
                CabShell.bezel(CabPaint(g:c),style:style)
                c.translateBy(x:18,y:14)
                status(CabPaint(g:c))
            }
            .frame(width:(1600-hinge)*sx,height:214*sy)
            .projectionEffect(turn)
            .offset(x:hinge*sx)
        }
        .frame(width:1600*sx,height:310*sy,alignment:.topLeading)
        .projectionEffect(CabShell.rake(style:style,sx:sx,sy:sy))
    }
}
