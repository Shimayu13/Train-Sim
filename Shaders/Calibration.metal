#include <metal_stdlib>
using namespace metal;

vertex float4 testVertex(uint id [[vertex_id]]) {
    constexpr float2 points[] = {{0, 0.65}, {-0.45, -0.55}, {0.45, -0.55}};
    return float4(points[id], 0, 1);
}

fragment float4 testFragment() {
    return float4(0.22, 0.86, 0.79, 1);
}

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
    float2 front = float2(1.35*p.x, 1.35*camera.w*p.y - 0.12*z);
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
