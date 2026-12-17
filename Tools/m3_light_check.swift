// Compile with CabLighting.swift and pass the built Mac default.metallib.
import Foundation
import Metal

@main struct LightCheck {
    static func main() throws {
        let gpu = MTLCreateSystemDefaultDevice()!
        let library = try gpu.makeLibrary(URL:URL(fileURLWithPath:CommandLine.arguments[1]))
        for name in ["corridor","exterior","sun","sky","track","cab","glass"] {
            let descriptor = MTLRenderPipelineDescriptor()
            descriptor.vertexFunction = library.makeFunction(name:name+"Vertex")!
            descriptor.depthAttachmentPixelFormat = .depth32Float
            if ["sky","track","cab","glass"].contains(name) {
                descriptor.fragmentFunction = library.makeFunction(name:name+"Fragment")!
                descriptor.colorAttachments[0].pixelFormat = .bgra8Unorm
            }
            _ = try gpu.makeRenderPipelineState(descriptor:descriptor)
        }
        for i in 0..<64 {
            let lighting = CabLighting(i)
            let s = lighting.sun
            precondition(abs(s.x*s.x+s.y*s.y+s.z*s.z-1)<0.00001)
            precondition(Int(s.w)==i/16)
            switch lighting.hour {
            case 7: precondition(s.x>0 && s.z>0)
            case 12: precondition(s.y<0 && s.z>0.8)
            case 17: precondition(s.x<0 && s.z>0)
            case 22: precondition(s.z<0)
            default: break
            }
            if i<16 { print(lighting.hour, asin(s.z)*180/Float.pi) }
        }
        print("Verified 7 Metal pipelines and 64 presets on",gpu.name)
    }
}
