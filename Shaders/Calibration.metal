#include <metal_stdlib>
using namespace metal;

vertex float4 testVertex(uint id [[vertex_id]]) {
    constexpr float2 points[] = {{0, 0.65}, {-0.45, -0.55}, {0.45, -0.55}};
    return float4(points[id], 0, 1);
}

fragment float4 testFragment() {
    return float4(0.22, 0.86, 0.79, 1);
}

// Keep the outer LCD in frame when looking from the aisle.
float cabFocal(float lateral) { return mix(.76f,.90f,saturate(-lateral/.45f)); }

// World coordinates: x right, y up, z along the practice track.
struct TrackBox { float4 center; float4 size; float4 tint; };
struct TrackVertex {
    float4 position [[position]];
    float3 color;
    float distance;
};

vertex TrackVertex trackVertex(uint id [[vertex_id]], uint instance [[instance_id]],
                               constant float4 &camera [[buffer(0)]],
                               device const TrackBox *boxes [[buffer(1)]],
                               constant float4 &mapping [[buffer(2)]]) {
    constexpr float3 corners[] = {
        {-1,-1,-1},{1,-1,-1},{1,1,-1},{-1,1,-1},
        {-1,-1,1},{1,-1,1},{1,1,1},{-1,1,1}
    };
    constexpr uint indices[] = {
        0,1,2,0,2,3, 4,5,6,4,6,7, 0,4,7,0,7,3,
        1,5,6,1,6,2, 3,2,6,3,6,7, 0,1,5,0,5,4
    };
    constexpr float light[] = {0.85,0.72,0.65,0.94,1.1,0.50};
    TrackBox box = boxes[instance];
    float3 p = box.center.xyz + 0.5 * box.size.xyz * corners[indices[id]];
    p -= camera.xyz;
    float z = p.z;
    float2 front = cabFocal(camera.x)*float2(p.x,camera.w*p.y) - float2(0,.12*z);
    return {float4((front - mapping.zw*z)/mapping.xy, 1.0002*z-0.10, z),
            box.tint.xyz * light[id/6], z};
}

fragment float4 trackFragment(TrackVertex in [[stage_in]]) {
    float fog = smoothstep(22.0, 360.0, in.distance);
    return float4(mix(in.color, float3(0.83,0.89,0.90), fog), 1);
}

struct SkyVertex { float4 position [[position]]; float2 uv; };
vertex SkyVertex skyVertex(uint id [[vertex_id]], constant float4 &mapping [[buffer(2)]]) {
    constexpr float2 points[] = {{-1,-1},{3,-1},{-1,3}};
    return {float4(points[id], 0.99999, 1), points[id]*mapping.xy + mapping.zw};
}
fragment float4 skyFragment(SkyVertex in [[stage_in]]) {
    float2 uv = in.uv;
    float3 sky = mix(float3(0.83,0.89,0.90),float3(0.27,0.56,0.81),
                     smoothstep(0.14,1.18,uv.y));
    float sun = length((uv-float2(-0.52,0.63))*float2(2,1));
    sky += float3(0.29,0.21,0.12)*exp(-sun*3.8);
    return float4(sky,1);
}

// Tools/export_cab.py: 24-byte vertices in Blender world coordinates.
struct CabPoint { packed_float3 xyz; char4 normal; uchar4 surface; half2 uv; };
struct CabPixel {
    float4 position [[position]];
    float3 rgb;
    float2 uv;
    float3 world;
    uint kind [[flat]];
};
vertex CabPixel cabVertex(uint id [[vertex_id]], constant float4 &camera [[buffer(0)]],
                         device const CabPoint *points [[buffer(1)]],
                         constant float4 &mapping [[buffer(2)]],
                         constant float &step [[buffer(3)]]) {
    CabPoint v = points[id];
    float3 p = float3(v.xyz);
    float3 n = normalize(float3(v.normal.xyz)/127.0);
    uint kind = v.surface.w;
    if (kind == 4) {
        float a = step * .055;
        float2x2 turn(float2(cos(a),sin(a)),float2(-sin(a),cos(a)));
        float2 pivot = float2(.713,1.15);
        p.yz = pivot + turn*(p.yz-pivot);
        n.yz = turn*n.yz;
    }
    float3 ray = p-float3(camera.x,0,1.60);
    float2 front = cabFocal(camera.x)*float2(ray.x,camera.w*ray.z)-float2(0,.12*ray.y);
    float diffuse = saturate(dot(n,normalize(float3(-.45,.55,.85))));
    float spec = pow(saturate(dot(n,normalize(float3(-.45,.55,.85)-normalize(ray)))),32.0);
    float3 rgb = float3(v.surface.xyz)/255.0;
    rgb = rgb*(.76+.36*diffuse+.13*n.z)+.15*spec;
    if (kind==5) rgb=float3(1,.99,.94);
    return {float4((front-mapping.zw*ray.y)/mapping.xy,.45*(ray.y-.035),ray.y),
            rgb,float2(v.uv),p,kind};
}
fragment float4 cabFragment(CabPixel in [[stage_in]],texture2d<float> lcd [[texture(0)]]) {
    if (in.kind>=1 && in.kind<=3) {
        constexpr sampler s(filter::linear,address::clamp_to_edge);
        float2 uv=clamp(in.uv,0.002,0.998);
        uv.x=(uv.x+float(in.kind-1))/3.0;
        return float4(lcd.sample(s,uv).rgb,1);
    }
    // Soft attenuation near the side walls, header and hood.
    float3 p = in.world;
    float wall = smoothstep(1.12,1.36,abs(p.x));
    float header = smoothstep(1.20,1.52,p.y);
    float roof = smoothstep(1.98,2.22,p.z);
    float shade = 1-.16*(wall*header+roof*wall+roof*header);
    float ledge = smoothstep(.68,.95,p.y)*(1-smoothstep(.12,.28,p.x));
    shade -= ledge*.22*(1-smoothstep(1.16,1.26,p.z));
    float strip = exp(-pow(abs(abs(p.x)-.94)*3.8,2.0))*roof;
    float3 light = float3(.99,1,1.02)*shade + float3(.38,.35,.31)*strip;
    return float4(in.rgb*light,1);
}
