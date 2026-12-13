#include <metal_stdlib>
using namespace metal;

vertex float4 testVertex(uint id [[vertex_id]]) {
    constexpr float2 points[] = {{0, 0.65}, {-0.45, -0.55}, {0.45, -0.55}};
    return float4(points[id], 0, 1);
}

fragment float4 testFragment() {
    return float4(0.22, 0.86, 0.79, 1);
}
