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
struct RoutePoint { packed_float3 position; uchar4 tint; };
struct TrackVertex {
    float4 position [[position]];
    float3 color;
    float distance;
    float3 world;
    float2 atlasUV;
    float lateral;
    uint kind [[flat]];
    float3 sight;
    float4 carRay;
};
float3 relativePoint(float3 p,float4 pose,float4 profile) {
    float2 delta=p.xz-pose.xy;
    float x=dot(delta,float2(pose.w,-pose.z)), z=dot(delta,pose.zw);
    float y=p.y-profile.x;
    float2 scale=rsqrt(1.f+profile.yz*profile.yz);
    float vertical=(y-profile.y*z)*scale.x;
    return float3((x+profile.z*vertical)*scale.y,(vertical-profile.z*x)*scale.y,(z+profile.y*y)*scale.x);
}
// Material codes 32..127 encode passenger group and bend weight. UV atlases use bit 7.
// Packed facade UVs share tags with crowd ranks. Passenger triangles
// have a constant pigment, even when their bend weights differ.
bool facadeUV(device const RoutePoint *points,uint id) {
    uint tag=points[id].tint.w;
    if(tag<37u || (tag>40u && tag<45u) || tag>47u) return false;
    uint i=id-id%3u;
    uint a=as_type<uint>(points[i].tint), b=as_type<uint>(points[i+1].tint);
    uint c=as_type<uint>(points[i+2].tint);
    return (a>>24)==tag && (b>>24)==tag && (c>>24)==tag && (a!=b || a!=c);
}
float3 passengerPose(RoutePoint v,float2 crowd,bool facade) {
    float3 p=float3(v.position);
    uint code=v.tint.w;
    if(facade || code<32 || code>=128) return p;
    uint group=code&15u;
    if(float(group)>=crowd.y) return float3(0.0);
    float bend=float((code-32u)>>4)*.2;
    float phase=float(group)*2.39996;
    float t=crowd.x*(.82+.055*float(group))+phase;
    p.xz+=bend*float2(.024*sin(t),.017*cos(t*.73));
    p.y+=bend*bend*.006*sin(t*1.74);
    return p;
}
vertex TrackVertex trackVertex(uint id [[vertex_id]],constant float4 &camera [[buffer(0)]],
                               device const RoutePoint *points [[buffer(1)]],
                               constant float4 &mapping [[buffer(2)]],constant float4 &pose [[buffer(4)]],constant float4 &profile [[buffer(5)]],constant float2 &crowd [[buffer(6)]],constant float4x4 &vehicle [[buffer(7)]],constant uchar *lights [[buffer(8)]]) {
    RoutePoint v=points[id];
    float3x3 basis=float3x3(vehicle[0].xyz,vehicle[1].xyz,vehicle[2].xyz);
    bool mapped=facadeUV(points,id);
    float3 rotated=basis*passengerPose(v,crowd,mapped);
    float3 world=rotated+vehicle[3].xyz;
    // Subtract the camera before adding small vehicle details at km-scale
    // world coordinates. Static track geometry uses the identity transform.
    float3 origin=float3(pose.x,profile.x,pose.y);
    float3 relative=rotated+(vehicle[3].xyz-origin);
    float3 p=relativePoint(relative,float4(0,0,pose.zw),float4(0,profile.yzw))-float3(camera.xy,0);
    float2 front=cabFocal(camera.x)*float2(p.x,camera.w*p.y)-float2(0,.12*p.z);
    uint bits=as_type<uint>(v.tint);
    uint surface=(bits>>31)!=0 ? 4u+((bits>>30)&1u) : uint(v.tint.w);
    if(surface>=32) surface=0;
    // M4.5 lens tag: slot, white relay flag and allowed aspects.
    uint tag=bits>>16;
    bool glow=tag==0x16fcu || tag==0x16fdu;
    if (tag==0x16fau || tag==0x16fcu) {
        uint lamp=lights[min((bits>>8)&255u,127u)];
        bool lit=(bits&lamp)!=0 || (glow && ((bits>>8)&255u)==31u);
        uint rgb=!lit?0x111b22u:(bits&32u)?0xfffceau:
                 lamp==4u?0xff3524u:(bits&64u)?0x27ffabu:0xffbb28u;
        surface=lit?8u:22u;
        v.tint.xyz=uchar3(rgb&255u,(rgb>>8)&255u,rgb>>16);
    } else if (tag==0x16fbu || tag==0x16fdu) {
        uint phase=lights[31];
        uint index=bits&7u;
        bool lit=phase>0 && (index==phase-1 || index==phase%5);
        uint rgb=lit?0xff2310u:0x401315u;
        surface=lit?8u:22u;
        v.tint.xyz=uchar3(rgb&255u,(rgb>>8)&255u,rgb>>16);
    }
    float2 uv=float2(bits&32767u,(bits>>15)&32767u)/32767.;
    if(glow) {
        // Triangle fans store the lens centre first. Keep a minimum apparent
        // light radius at distance without scaling the housing or dark lamps.
        surface=surface==8 ? 35u : 36u;
        uv=float2(id%3u==0 ? 0.f:1.f,tag==0x16fdu ? 1.f:0.f);
        float3 delta=basis*(float3(v.position)-float3(points[id-id%3u].position));
        float gain=smoothstep(55.f,320.f,p.z)*1.7f;
        front+=cabFocal(camera.x)*float2(dot(delta.xz,float2(pose.w,-pose.z)),camera.w*delta.y)*gain;
    }
    // Metres in vehicle space keep the window tint and the brushed finish
    // attached to the coach as it travels along the route.
    if(surface==13 || surface==14 || surface==20) uv=float2(v.position.z,v.position.y);
    // Stock paint codes from m3_stock_finish.py. Keep the fade in cab space.
    if(bits==0xf3e4beu) {
        surface=32;
        uv=float2(v.position.x,v.position.y);
    } else if(bits==0x91c84bu || bits==0x00845du || bits==0x203c91u ||
              bits==0xf4e5bfu || bits==0x0091d0u || bits==0xe76b1du || bits==0x1f8341u)
        surface=33;
    if((bits&0xffffff00u)==0x0d00f100u) surface=42u+(bits&3u);
    if(bits==0x91c84cu) { surface=41; uv=float2(v.position.x,v.position.y); }
    if(mapped) {
        surface=bits>>24;
        float2 pixel=float2(bits&4095u,(bits>>12)&4095u);
        if(surface==37 || surface>=45) {
            // Four pages preserve texel precision with two 12-bit coordinates.
            uint page=surface==37 ? 0u : surface-44u;
            uv=(pixel+.5f+4096.f*float2(page&1u,page>>1))/8192.f;
            surface=37;
        } else uv=pixel/256.f;
    }
    if(surface==23 || surface==24)
        uv=float2(bits&4095u,(bits>>12)&4095u)/256.f;
    // Reuse the free UV channel for track-local metres. Every range starts at
    // a triangle boundary, even where the two halves of a quad are split.
    if(surface==10 || surface==17 || surface==11) {
        uint paintCode=bits&0xffffffu;
        uint corner=id%3u, base=id-corner;
        uv.x=4.f;
        // A4 formation shades. Keep bed coordinates for the running rails.
        uv.y = surface==10 && (paintCode==0x918578u || paintCode==0x776f64u ||
                                paintCode==0x998f84u) ? 1.f : 0.f;
        bool bed=surface==10 && paintCode==0x867970u;
        bool tie=surface==17 && (paintCode==0x9d978eu || paintCode==0xa59e93u ||
            paintCode==0x99938au || paintCode==0xada69au);
        if(bed || tie) {
            uint start=base+(tie ? 1u : 0u);
            float2 a=float3(points[start].position).xz;
            float2 b=float3(points[start+1].position).xz;
            bool first=bed ? abs(distance(a,b)-2.46f)<.01f : distance(a,b)<1.f;
            uv.x=(corner==1u || (corner==2u && first) ? 1.f : -1.f)*(bed ? 1.23f : 1.12f);
        } else if(surface==11 && (paintCode==0x99958bu || paintCode==0x929088u ||
                  paintCode==0x8d8b83u || paintCode==0x76756fu)) {
            float a=points[base].position.y, b=points[base+1].position.y, c=points[base+2].position.y;
            float low=min(a,min(b,c));
            if(max(a,max(b,c))-low>.4f) uv.x=v.position.y-low;
        }
    }
    return {float4((front-mapping.zw*p.z)/mapping.xy,0.10f-.00009f*p.z,p.z),
            float3(v.tint.zyx)/255.0,p.z,world,uv,p.x,surface,relative-float3(0,camera.y,0),
            (surface==14 || surface==20) ? float4(transpose(basis)*(relative-float3(camera.x*pose.w,camera.y,-camera.x*pose.z)),v.position.x) : float4(0)};
}

struct Daylight {
    float day, direct, haze;
    float3 ambient, tint, horizon;
};
Daylight daylight(float4 sun) {
    float day = smoothstep(-.22,.25,sun.z);
    float warm = 1-smoothstep(.04,.50,sun.z);
    float cover = sun.w==0 ? 0 : (sun.w==1 ? .78 : .96);
    float haze = sun.w==3 ? 7 : (sun.w==2 ? 2.5 : 1);
    float direct = smoothstep(0.,.14,sun.z)*(1-cover);
    float3 tint = mix(float3(1,.97,.88),float3(1,.48,.19),warm);
    float3 ambient = mix(float3(.012,.023,.062),float3(.74,.84,1),day);
    ambient *= mix(float3(1),float3(.87,.94,1.02),direct);
    ambient *= mix(1.0, .69, cover)*(sun.w==2 ? .62 : 1);
    float3 horizon = mix(float3(.055,.08,.16),float3(.81,.88,.95),day);
    horizon = mix(horizon,float3(.98,.55,.29),warm*direct*.79);
    horizon=mix(horizon,float3(.73,.855,.95),direct*(1.f-warm)*.78f);
    if(sun.w==2) horizon*=.64;
    return {day,direct,haze,ambient,tint,horizon};
}
// World position is east, up, north. Snap the light projection to whole
// texels so a moving camera does not move the shadow grid over the sleepers.
float3 corridorSpace(float3 p,float4 center,float3 L) {
    float3 u=normalize(cross(float3(0,1,0),L));
    float3 v=cross(L,u);
    float2 origin=float2(dot(center.xyz,u),dot(center.xyz,v));
    float texel=192.f/center.w;
    float2 xy=float2(dot(p,u),dot(p,v))-round(origin/texel)*texel;
    return float3(xy/96.f,.5f-dot(p-center.xyz,L)/640.f);
}
vertex float4 corridorVertex(uint id [[vertex_id]],device const RoutePoint *points [[buffer(1)]],
        constant float4 &sun [[buffer(2)]],constant float4 &center [[buffer(3)]],
        constant float2 &crowd [[buffer(6)]],constant float4x4 &vehicle [[buffer(7)]]) {
    float3 p=(vehicle*float4(passengerPose(points[id],crowd,facadeUV(points,id)),1)).xyz;
    return float4(corridorSpace(p,center,sun.xzy),1);
}
float corridorLight(float3 p,float3 n,float3 L,float4 center,depth2d<float> map) {
    float slope=1.f-saturate(dot(n,L));
    float3 q=corridorSpace(p+n*(.025f+.11f*slope),center,L);
    float fade=smoothstep(.77f,.98f,max(abs(q.x),abs(q.y)));
    if(fade>=1.f || q.z<=0 || q.z>=1) return 1;
    constexpr sampler pc(coord::normalized,address::clamp_to_edge,filter::linear,compare_func::less_equal);
    float2 uv=q.xy*float2(.5,-.5)+.5;
    float value=0;
    for(int i=-1;i<=1;i+=2) for(int j=-1;j<=1;j+=2)
        value+=map.sample_compare(pc,uv+float2(i,j)*.55f/center.w,q.z-.00008f);
    return mix(.25f*value,1.f,fade);
}
// Intersect the view with several interior planes in coach coordinates.
// This keeps the opposite windows, seats and near handles at different depths.
float3 coachInterior(float2 uv,float3 view,float day,float aa) {
    float2 slope=view.zy/max(.16f,abs(view.x));
    float2 far=uv+2.67f*slope;
    float2 near=uv+.62f*slope;
    float3 wall=float3(.28,.32,.31);
    float3 interior=wall;
    float bay=abs(fract(far.x/4.6f+.5f)-.5f)*4.6f;
    float opening=min(min(far.y-1.89f,2.86f-far.y),min(1.46f-bay,bay-.035f));
    interior=mix(wall,float3(.40,.56,.60)*day,smoothstep(-aa,aa,opening));
    if(far.y<1.99f) interior=float3(.10,.18,.235);
    if(far.y>3.08f) interior=float3(.22,.25,.255);
    if(abs(far.x)>9.65f) interior=wall*.48f;
    float pole=abs(fract(near.x/1.53f+.5f)-.5f)*1.53f;
    interior=mix(interior,float3(.53,.56,.55),1.f-smoothstep(.009f,.015f+aa,pole));
    float dx=abs(fract(near.x/.305f+.5f)-.5f)*.305f;
    float ring=abs(length(float2(dx,near.y-2.78f))-.049f);
    float strap=max(dx-.009f,max(2.83f-near.y,near.y-3.08f));
    float handle=1.f-smoothstep(.004f,.009f+aa,min(ring,strap));
    interior+=float3(.34,.35,.31)*handle*saturate(.012f/aa);
    return interior;
}

fragment float4 trackFragment(TrackVertex in [[stage_in]], texture2d<float> east [[texture(4)]], texture2d<float> west [[texture(5)]], texture2d<float> balconyTile [[texture(6)]], texture2d<float> concrete [[texture(7)]],
        texture2d<float> houses [[texture(9)]], texture2d<float> city [[texture(10)]],
        texture2d<float> soil [[texture(11)]], texture2d<float> leaves [[texture(12)]],
        texture2d<float> spray [[texture(13)]], texture2d<float> plateau [[texture(14)]],
        depth2d<float> corridor [[texture(8)]], constant float4 &center [[buffer(3)]], constant float4 &sun [[buffer(0)]]) {
    Daylight d=daylight(sun);
    // Below the Shinagawa portal, tunnel lighting replaces the sky horizon.
    if (center.z > 30900.f && center.y < -7.f) {
        float underground=smoothstep(7.f,12.f,-center.y);
        d.horizon=mix(d.horizon,float3(.037f,.043f,.05f),underground);
        d.ambient=mix(d.ambient,float3(.49f,.50f,.52f),underground);
        d.direct*=1.f-underground;
    }
    // Keep the distant terrain visible beyond the foreground haze.
    bool ridge = in.kind == 30 && distance(in.color,float3(82,106,80)/255.f)<.003f;
    bool backdrop = ridge || in.kind==1 || in.kind==2 || in.kind==6 || in.kind==27;
    float fog = smoothstep(8.f,360.f,in.distance*d.haze);
    if(backdrop) {
        float radial=length(in.sight);
        fog=max(smoothstep(42.f,1030.f,radial*d.haze),smoothstep(620.f,910.f,in.distance));
    }
    // Use a longer clear-air transition; retain visibility falloff in rain and fog.
    if(!backdrop && sun.w==0)
        fog=mix(fog,smoothstep(28.f,468.f,in.distance),d.direct);
    if(in.kind==36) discard_fragment();
    if(in.kind==35) {
        float r=in.atlasUV.x;
        float boost=1.f-d.day+.55f*in.atlasUV.y+(sun.w==2?.35f:0.f);
        float core=1.f-smoothstep(.27f,.53f,r);
        float halo=(.28f+.24f*boost)*exp(-3.f*r*r)*(1.f-smoothstep(.7f,1.f,r));
        float visibility=1.f-smoothstep(130.f,660.f,in.distance*sqrt(d.haze));
        float a=saturate(core+halo)*visibility;
        if(a<.012f) discard_fragment();
        return float4(saturate(in.color*1.3f+.13f*core),a);
    }
    float3 face=cross(dfdx(in.sight),dfdy(in.sight));
    face*=rsqrt(max(dot(face,face),1.e-20f));
    if(dot(face,in.sight)>0) face=-face;
    float3 L=sun.xzy;
    if(in.kind==20) {
        // Diffuse ceiling light stays on under bridges and after sunset.
        bool duplex=(uint(round(in.color.b*255.f))&2u)!=0 && abs(in.atlasUV.x)<5.48f;
        float y=in.atlasUV.y;
        float top=duplex ? (y<2.11f ? 2.05f : 3.91f) : 3.32f;
        float below=max(.12f,top-y);
        float lateral=abs(in.carRay.w)-(duplex ? .58f : .68f);
        float falloff=1.f/(1.f+.46f*(below*below+lateral*lateral));
        float ceiling=.52f+.13f*d.day+(.38f+.24f*face.y)*falloff;
        float3 cabin=in.color*float3(1.f,.985f,.944f)*ceiling;
        if(distance(in.color,float3(255,250,222)/255.f)<.012f)
            cabin=float3(1.f,.985f,.9f);
        return float4(mix(cabin,d.horizon,fog),1);
    }
    float direct=d.direct;
    if(direct>.001f) direct*=corridorLight(in.world,face,L,center,corridor);
    float3 paint=in.color;
    float3 highlight=0;
    float3 emission=0;
    if(in.kind==32 || in.kind==33 || (in.kind>=41 && in.kind<=44)) {
        float3 lime=float3(145,200,75)/255.f;
        if(in.kind>=42) {
            float z=in.kind==44 ? -in.atlasUV.x : in.atlasUV.x;
            float y=in.atlasUV.y;
            float dx=in.kind==42 ? abs(abs(abs(z)-4.94f)-2.47f) :
                min(min(abs(z+7.38f),abs(z+2.44f)),min(abs(z-2.50f),abs(z-6.10f)));
            float aa=clamp(fwidth(z),.002f,.24f);
            float door=(1.f-smoothstep(.65f-aa,.65f+aa,dx))*smoothstep(1.11f,1.14f,y);
            float fade=1.f-smoothstep(3.10f,3.54f,y);
            float dotRadius=length(fract(float2(z,y)*26.f)-.5f);
            float pattern=1.f-smoothstep(.72f*fade-.06f,.72f*fade+.06f,dotRadius);
            float ink=mix(pattern,fade,smoothstep(.006f,.025f,aa));
            paint=mix(float3(.67,.68,.69),lime,door*ink);
        } else if(in.kind==32 || in.kind==41) {
            float2 uv=in.atlasUV;
            float2 grid=float2(uv.x+uv.y,uv.y-uv.x)*14.73f;
            float aa=max(.001f,fwidth(grid.x));
            float coverage=1.f-smoothstep(1.43f,1.84f,uv.y);
            float r=length(fract(grid)-.5f);
            float dots=1.f-smoothstep(.7071f*coverage-.5f*aa,.7071f*coverage+.5f*aa,r);
            dots=mix(dots,coverage,smoothstep(.18f,.65f,aa));
            paint=in.kind==41 ? mix(float3(.095,.11,.12),lime,dots)
                              : mix(paint,float3(32,60,145)/255.f,dots);
        }
        float3 ray=normalize(in.sight);
        float gloss=.035f+.19f*pow(1.f-saturate(dot(-ray,face)),5.f);
        paint*=1.f-gloss;
        highlight=gloss*d.horizon+d.tint*direct*.23f*pow(saturate(dot(reflect(ray,face),L)),74.f);
    } else if(in.kind==8) {
        return float4(mix(paint*1.35,d.horizon,fog*.85),1);
    } else if(in.kind==9) {
        emission=paint*.36;
    } else if(in.kind==13 || in.kind==14) {
        float3 ray=normalize(in.sight);
        float3 r=reflect(ray,face);
        float edge=pow(1.f-saturate(dot(-ray,face)),5.f);
        float3 sky=mix(d.horizon,d.ambient*.70f,smoothstep(.015f,.68f,r.y));
        float3 ground=d.day*float3(.205,.175,.155);
        // Approximate nearby shade in the reflected direction from the
        // corridor shadow map. Keep the actual sky separate from diffuse light.
        float openSky=1.f;
        if(d.direct>.001f && in.distance<94.f) {
            float nearby=corridorLight(in.world+3.5f*r,face,L,center,corridor);
            openSky-=.43f*d.direct*(1.f-nearby)*(1.f-smoothstep(60.f,94.f,in.distance));
        }
        float horizon=in.kind==14 ? .045f : .21f;
        float3 env=mix(ground,sky*openSky,smoothstep(-horizon,horizon,r.y));
        float spec=saturate(dot(r,L));
        float h=in.atlasUV.y;
        if(in.kind==14) {
            float f=.135f+.62f*edge;
            float visor=smoothstep(2.80f,3.31f,h);
            float aa=clamp(fwidth(h),.003f,.07f);
            float3 view=normalize(in.carRay.xyz);
            float3 inside=float3(0);
            float transmission=0;
            if(distance(in.color,float3(50,74,78)/255.f)<.004f) {
                // Both panes are drawn back to front after the opaque seats.
                // Fade to the distant proxy before the seat mesh drops out.
                float proxy=smoothstep(95.f,135.f,length(in.sight));
                float opacity=.23f+.49f*edge+.08f*visor;
                float3 pane=paint*(.32f+.2f*d.day)+env*(.29f+.44f*edge)
                          +d.tint*direct*pow(spec,190.f)*.78f;
                if(proxy<=0.f) return float4(mix(pane,d.horizon,fog),opacity);
                if(h<1.84f || h>2.93f) {
                    float row=abs(fract((in.atlasUV.x+.56f*view.z/max(.16f,abs(view.x)))/.97f)-.5f);
                    float level=h<1.84f ? 1.44f : 3.36f;
                    float seat=smoothstep(.0f,.055f,min(.39f-row,level-h-.55f*view.y));
                    inside=mix(float3(.31,.39,.38),float3(.12,.18,.24),seat);
                } else {
                    inside=coachInterior(in.atlasUV,view,d.day,aa);
                }
                float3 distant=inside*(.49f+.28f*d.day)+env*f;
                float alpha=mix(opacity,1.f,proxy);
                float3 glassColor=mix(pane*opacity,distant,proxy)/alpha;
                return float4(mix(glassColor,d.horizon,fog),alpha);
            } else if(abs(in.atlasUV.x)>9.3f && in.color.r<.15f) {
                float x=in.carRay.w+1.1f*view.x;
                float y=h+view.y;
                float opening=smoothstep(.01f,.07f,min(.32f-abs(x+.34f),min(y-2.14f,2.91f-y)));
                inside=mix(float3(.09,.12,.14),float3(.26,.34,.35),opening);
                transmission=.48f*(1.f-smoothstep(2.91f,3.1f,h));
            }
            paint*=1.f-transmission;
            highlight=inside*transmission*(1.f-f)*(.55f+.45f*d.day);
            paint*=float3(.74,.87,.90)*(1.f-f)*(1.f-.57f*visor);
            highlight+=env*f*(1.f-.37f*visor)+d.tint*direct*pow(spec,190.f)*.78f;
        } else {
            float brush=1.f-smoothstep(.006f,.032f,fwidth(h));
            float grain=sin(167.f*h+sin(in.atlasUV.x*1.3f))*.019f*brush;
            float panel=sin(3.2f*in.atlasUV.x+.16f*sin(9.f*h));
            float sheen=(.24f+.26f*edge+.022f*panel)*smoothstep(.8f,1.5f,h);
            paint*=1.f-sheen+grain;
            highlight=env*sheen+d.tint*direct*(.28f*pow(spec,28.f)+.34f*pow(spec,115.f));
        }
    } else if(in.kind==29 || in.kind==30) {
        constexpr sampler tiled(filter::linear,mip_filter::linear,address::repeat);
        float2 uv=in.world.xz+float2(.32f,.61f)*in.world.y;
        float grit=concrete.sample(tiled,uv/2.35f).g;
        float fade=1.f-smoothstep(45.f,150.f,in.distance);
        paint*=1.f+(grit-.5f)*fade*(in.kind==29 ? .49f : .19f);
    } else if(in.kind==31) {
        float3 ray=normalize(in.sight);
        float3 r=reflect(ray,face);
        float edge=pow(1.f-saturate(dot(-ray,face)),4.f);
        float3 sky=mix(d.horizon,d.ambient,smoothstep(.0f,.6f,r.y));
        paint=mix(paint,sky,(.16f+.37f*edge)*smoothstep(-.25f,.4f,r.y));
        highlight=d.tint*direct*.38f*pow(saturate(dot(r,L)),94.f);
    } else if(in.kind==28) {
        constexpr sampler branches(filter::linear,mip_filter::linear,address::clamp_to_edge);
        float4 sampleColor=spray.sample(branches,float2(in.color.r,1.f-in.color.g));
        if(sampleColor.a<.43f) discard_fragment();
        paint=sampleColor.rgb;
        // Broad diffuse response independent of each leaf card orientation.
        float2 canopyUV=in.world.xz+in.world.y*float2(.57f,.28f);
        constexpr sampler crown(filter::linear,mip_filter::linear,address::repeat);
        float2 tilt=leaves.sample(crown,canopyUV*.39f).rg-.5f;
        face=normalize(float3(tilt.x,.46f,tilt.y));
    } else if(in.kind==6 || in.kind==25) {
        constexpr sampler tiled(filter::linear,mip_filter::linear,address::repeat);
        float2 uv=in.world.xz+in.world.y*float2(.44,.82);
        float3 leaf=leaves.sample(tiled,uv/2.5f).rgb;
        paint*=.37f+leaf*1.04f;
        face=normalize(face+float3(0,.35,0));
    } else if(in.kind==37) {
        constexpr sampler photo(filter::linear,mip_filter::linear,address::clamp_to_edge);
        // Four replicated edge texels protect bilinear taps through mip 2.
        float2 uv=in.atlasUV;
        float footprint=max(length(dfdx(uv)),length(dfdy(uv)))*float(plateau.get_width());
        float lod=clamp(log2(max(1.f,footprint)),0.f,2.f);
        paint=plateau.sample(photo,uv,level(lod)).rgb;
    } else if(in.kind==23 || in.kind==24 || (in.kind>=38 && in.kind<=40)) {
        constexpr sampler tiled(filter::linear,mip_filter::linear,address::repeat);
        float2 uv=float2(in.atlasUV.x,1.f-in.atlasUV.y);
        paint=(in.kind==23 ? houses.sample(tiled,uv) : city.sample(tiled,uv)).rgb;
        float glass=smoothstep(.018f,.075f,paint.b-paint.r);
        if(in.kind>=38) {
            // Whole numbers of bays per repeat preserve the packed UV seams.
            bool curtain=in.kind==38, ribbon=in.kind==39;
            float2 grid=uv*float2(curtain ? 8.f : 4.f,4.f);
            float2 edge=abs(fract(grid)-.5f);
            float2 aa=clamp(fwidth(grid)*.5f,.002f,.48f);
            float2 opening=curtain ? float2(.462,.424) :
                           ribbon ? float2(.483,.296) : float2(.314,.29);
            float2 pane=1.f-smoothstep(opening-aa,opening+aa,edge);
            float2 blur=smoothstep(.22f,.7f,aa);
            pane=mix(pane,opening*2.f,blur);
            glass=pane.x*pane.y;
            float3 wall=curtain ? float3(.28,.32,.35) :
                        ribbon ? float3(.82,.79,.72) : float3(.59,.425,.335);
            float joint=1.f-smoothstep(.465f-aa.y,.465f+aa.y,edge.y);
            wall*=.76f+.24f*joint;
            float3 window=curtain ? float3(.18,.32,.405) : float3(.19,.24,.275);
            paint=mix(wall,window,glass)*(.86f+.24f*paint.g);
        }
        // A constant tint per wall plane, with diffuse grime underneath sills.
        if(in.world.z>5290.f) {
            float2 plane=normalize(face.xz+float2(.00001f));
            float tone=.5f+.5f*sin(dot(plane,in.world.xz)*.63f);
            float3 finish=mix(float3(.73,.78,.82),float3(1.03,.95,.84),tone);
            float wash=concrete.sample(tiled,in.world.xz*.21f+in.world.y*.034f).g;
            paint*=mix(finish*(.89f+.22f*wash),float3(1),glass);
            // Break up repeated bays with variations in blinds and glass.
            // The seed stays in world space across 16-tile UV packing seams.
            float2 bay=floor(float2(dot(plane.yx*float2(1,-1),in.world.xz)/2.9f,in.world.y/3.15f));
            float seed=fract(sin(dot(bay,float2(14.17f,6.53f)))*1234.5f);
            float close=1.f-smoothstep(55.f,165.f,in.distance);
            float blind=smoothstep(.73f,.83f,seed);
            paint=mix(paint,paint*mix(.69f,1.16f,seed)+float3(.12f,.105f,.08f)*blind,glass*close);
            float aging=concrete.sample(tiled,in.world.xy*.025f+in.world.z*.029f).r;
            float north=smoothstep(12500.f,12800.f,in.world.z);
            paint*=mix(1.f,.84f+.28f*aging,(1.f-glass)*close*(1.f-.8f*north));
            // Cleaner sunlit cladding and sky fill, preserving photographic LOD2.
            float3 cladding=paint*float3(1.08,1.09,1.10)+float3(.058,.056,.051);
            float3 glazing=paint*.96f+float3(.024,.041,.06);
            paint=mix(paint,mix(cladding,glazing,glass),north);
        }
        float fresnel=pow(1.f-saturate(dot(-normalize(in.sight),face)),4.f);
        float3 reflected=reflect(normalize(in.sight),face);
        float skyWeight=smoothstep(-.12f,.42f,reflected.y);
        float3 reflection=mix(d.horizon*.43f,d.horizon,skyWeight);
        paint=mix(paint,reflection,glass*(.11f+.35f*fresnel));
        highlight=d.tint*direct*glass*.32f*pow(saturate(dot(reflected,L)),76.f);
        float2 room=floor(in.atlasUV*float2(8,4));
        float light=fract(sin(dot(room,float2(8.21,72.4)))*641.3);
        emission=glass*smoothstep(.65f,.7f,light)*float3(.77,.62,.38);
    } else if(in.kind==26) {
        constexpr sampler tiled(filter::linear,mip_filter::linear,address::repeat);
        float ripples=soil.sample(tiled,in.world.xz*float2(.16,.84)).g-.42f;
        float3 r=reflect(normalize(in.sight),normalize(face+float3(.08,0,.32)*ripples));
        paint=mix(paint,d.horizon,.18f+.35f*pow(1.f-saturate(r.y),4.f));
        highlight=d.tint*direct*pow(saturate(dot(r,L)),90.f)*.42f;
    } else if(in.kind==27) {
        constexpr sampler tiled(filter::linear,mip_filter::linear,address::repeat);
        float2 roof=in.world.xz;
        float wear=concrete.sample(tiled,roof/4.f).g;
        float band=roof.x*3.34225f;
        float edge=abs(fract(band)-.5f);
        float extent=max(.001f,fwidth(band));
        float seam=(1.f-smoothstep(.02f,.07f+extent,edge))*(1.f-smoothstep(.12f,.5f,extent));
        paint*=(.58f+.53f*wear)*(1.f-.38f*seam);
        float3 r=reflect(normalize(in.sight),face);
        highlight=d.tint*direct*.075f*pow(saturate(dot(r,L)),16.f);
    } else if(in.kind==7) {
        constexpr sampler tiled(filter::linear,mip_filter::linear,address::mirrored_repeat);
        float3 normal=cross(dfdx(in.world),dfdy(in.world));
        float span=abs(normal.x)>abs(normal.z) ? in.world.z : in.world.x;
        paint=balconyTile.sample(tiled,float2(span/27.,1.-(in.world.y+.42)/19.)).rgb;
    } else if(in.kind==12) {
        float2 grid=in.color.rg*float2(5.,30.);
        float2 q=fract(grid)-.5;
        float fade=1.-smoothstep(.35,1.25,max(length(dfdx(grid)),length(dfdy(grid))));
        float stud=1.-smoothstep(.15,.23,length(q));
        float seam=1.-smoothstep(.005,.032,abs(fract(in.color.g*6.+.5)-.5));
        paint=float3(.97,.74,.22)*(1.+fade*(stud*(.15-q.y*2.5)-.37*seam));
    } else if(in.kind==11) {
        constexpr sampler tiled(filter::linear,mip_filter::linear,address::repeat);
        float3 normal=abs(cross(dfdx(in.world),dfdy(in.world)));
        float2 uv=normal.y>max(normal.x,normal.z) ? in.world.xz :
                  float2(normal.x>normal.z ? in.world.z : in.world.x,in.world.y);
        float grit=concrete.sample(tiled,uv/3.8).g;
        paint*=mix(.55f+.94f*grit,.81f+.42f*grit,smoothstep(12500.f,12800.f,in.world.z));
    } else if(in.kind==10 || (in.kind>=15 && in.kind<=18)) {
        constexpr sampler tiled(filter::linear,mip_filter::linear,address::repeat);
        float2 uv=in.world.xz+float2(.4,.7)*in.world.y;
        float grit=concrete.sample(tiled,uv/1.25).g;
        if(in.kind==15) {
            float3 ray=normalize(in.sight);
            float3 r=reflect(ray,face);
            float grazing=pow(1.f-saturate(dot(-ray,face)),4.f);
            float3 sky=mix(d.horizon,d.ambient,smoothstep(0.f,.6f,r.y));
            paint*=.64f+.12f*grit;
            highlight=sky*(.13f+.28f*grazing)
                     +d.tint*direct*pow(saturate(dot(r,L)),84.f)*1.25f;
        } else if(in.kind==10) {
            if(in.atlasUV.y>.5f) {
                // Break up longitudinal colour bands without adding another atlas.
                float2 q=in.world.xz;
                float broad=soil.sample(tiled,float2(.043f*q.x+.026f*q.y,
                                                    .043f*q.y-.026f*q.x)).g;
                float fines=concrete.sample(tiled,q*.32f).g;
                float patch=smoothstep(.26f,.66f,broad*.67f+fines*.33f);
                float3 gravel=mix(float3(.46,.416,.378),float3(.68,.634,.571),patch);
                paint=mix(gravel,paint,.12f);
            }
            float2 p=in.world.xz*21.f;
            float fade=1.f-smoothstep(.32f,1.45f,max(length(dfdx(p)),length(dfdy(p))));
            paint*=.55f+.54f*grit;
            if(fade>0) {
                // Two nearest seeds give a dark joint and a sloping facet per stone.
                float first=10, second=10, tone=0;
                float2 slope=0;
                for(int i=-1;i<=1;i++) for(int j=-1;j<=1;j++) {
                    float2 cell=floor(p)+float2(i,j);
                    float3 h=fract(cell.xyx*float3(.1031,.103,.0973));
                    h+=dot(h,h.yzx+33.33);
                    h=fract((h.xxy+h.yzz)*h.zyx);
                    float2 delta=fract(p)-float2(i,j)-.14f-.72f*h.xy;
                    float dist=dot(delta,delta);
                    if(dist<first) {
                        second=first; first=dist; tone=h.z; slope=delta;
                    } else second=min(second,dist);
                }
                float joint=smoothstep(0.f,.15f,second-first);
                paint*=mix(1.f,(.58f+.52f*joint)*(.69f+.66f*tone),fade);
                face=normalize(face+fade*float3(slope.x,0,slope.y)*.86f);
            }
        } else {
            paint*=1.f+(grit-.5f)*(in.kind==16 ? .83f : .51f);
        }
    } else if(in.kind>=19 && in.kind<=22) {
        // Keep distant cables matte. Give porcelain and dark lenses a sky reflection.
        float3 ray=normalize(in.sight);
        float3 r=reflect(ray,face);
        float grazing=pow(1.f-saturate(dot(-ray,face)),4.f);
        float sheen=in.kind==21 ? .015f : in.kind==19 ? .09f : .16f;
        float3 sky=mix(d.horizon,d.ambient,smoothstep(.0f,.65f,r.y));
        highlight=sheen*(.18f+grazing)*sky*smoothstep(-.2f,.4f,r.y);
        highlight+=d.tint*direct*sheen*pow(saturate(dot(r,L)),in.kind==19 ? 24.f : 72.f);
    } else if(in.kind>=4) {
        constexpr sampler photo(filter::linear,mip_filter::linear,address::clamp_to_edge);
        paint=(in.kind==4 ? east.sample(photo,in.atlasUV) : west.sample(photo,in.atlasUV)).rgb;
    } else if(in.kind==1) {
        float3 normal=cross(dfdx(in.world),dfdy(in.world));
        float span=abs(normal.x)>abs(normal.z) ? in.world.z : in.world.x;
        float2 grid=float2(span*.34,(in.world.y+.42)*.323);
        float2 facade=fract(grid);
        float2 room=floor(grid);
        float variation=fract(sin(dot(room,float2(8.21,72.4)))*641.3);
        bool balcony=in.world.y>3.0 && paint.r>paint.b;
        if(facade.x>.13 && facade.x<.87 && facade.y>.24 && facade.y<.86) {
            paint=mix(float3(.12,.16,.19),d.horizon,.09+variation*.32);
            if(variation>.68) emission=float3(.85,.71,.43);
            if(abs(facade.x-.5)<.018) { paint=float3(.51); emission=0; }
        }
        if(balcony && facade.y<.38) {
            paint=facade.y<.08 ? float3(.33,.30,.28) : float3(.69,.66,.60);
            emission=0;
        }
        // Recessed panes, horizontal sill and thin floor joint.
        float band=1.-smoothstep(35.,155.,in.distance);
        if(facade.y>.19 && facade.y<.24 && facade.x>.09 && facade.x<.91)
            paint=mix(paint,float3(.76,.74,.7),band*.8);
        paint*=1.-band*(.26*(1.-smoothstep(.0,.028,facade.y))+
                          .24*(1.-smoothstep(.0,.065,abs(facade.y-.86))));
        paint*=.68+.32*smoothstep(0.,.25,1.-facade.y);
        paint*=.64+.36*smoothstep(0.,4.,in.world.y);
    } else if(in.kind==3) {
        emission=float3(1,.98,.87);
    } else if(in.kind==2) {
        constexpr sampler tiled(filter::linear,mip_filter::linear,address::repeat);
        float2 uv=in.world.xz;
        float3 nearSoil=soil.sample(tiled,uv/8.f).rgb;
        float3 cover=soil.sample(tiled,float2(uv.x+uv.y,uv.y-uv.x)/43.f).rgb;
        paint=nearSoil*(.61f+.86f*cover.g);
        if(in.world.z>5290.f) {
            float2 slopeUV=uv+float2(.42f,.74f)*in.world.y;
            float3 scrub=leaves.sample(tiled,slopeUV/4.7f).rgb;
            float patch=soil.sample(tiled,slopeUV/18.f).g;
            float slope=1.f-smoothstep(.62f,.98f,abs(face.y));
            float density=smoothstep(.23f,.62f,patch+.16f*slope);
            float3 dry=paint*float3(1.09f,.92f,.81f);
            float3 green=paint*float3(.62f,.82f,.69f)*(.66f+.86f*scrub.g);
            paint=mix(dry,green,density);
            // The central viaduct sits over paved lots rather than meadow.
            if(distance(in.color,float3(119,122,114)/255.f)<.003f){
                float3 paving=concrete.sample(tiled,uv/11.f).rgb;
                float gravel=soil.sample(tiled,uv/2.7f).r;
                paint=float3(.32f,.32f,.31f)+paving*.25f+gravel*.09f;
            }
        }
    }
    // Weathering is fixed to the world, with filtered detail fading at distance.
    if(in.distance<115.f && (in.kind==10 || in.kind==11 || in.kind==16 ||
                              in.kind==17 || in.kind==18 || in.kind==19)) {
        constexpr sampler wear(filter::linear,mip_filter::linear,address::repeat);
        float fade=1.f-smoothstep(36.f,115.f,in.distance);
        float2 xz=in.world.xz;
        float dRail=abs(in.atlasUV.x);
        if(in.kind==10 || in.kind==17) {
            float oxide=1.f-smoothstep(.065f,.39f,abs(dRail-.567f));
            float grease=smoothstep(.29f,.62f,soil.sample(wear,xz/6.2f).g);
            float oil=grease*(1.f-smoothstep(.065f,.45f,dRail));
            float contact=1.f-smoothstep(.11f,.18f,abs(dRail-.567f));
            paint*=mix(float3(1),float3(.84,.68,.55),oxide*fade);
            paint*=1.f-fade*(.43f*oil+.22f*contact);
        } else {
            float2 p=xz+float2(.37f,.69f)*in.world.y;
            if(in.kind==11) p=xz*float2(.87f,1.13f)+in.world.y*float2(.051f,.084f);
            float patch=smoothstep(.33f,.65f,concrete.sample(wear,p/1.81f).g);
            float3 stain=in.kind==16 ? float3(.70,.54,.49) : in.kind==18 ?
                float3(.69,.63,.56) : in.kind==19 ? float3(.93,.83,.74) : float3(.83,.80,.76);
            paint*=mix(float3(1),stain,patch*fade);
            if(in.kind==11) paint*=1.f-.43f*fade*(1.f-smoothstep(.04f,.69f,dRail));
        }
    }
    float beam=(1-smoothstep(2.,5.+in.distance*.13,abs(in.lateral-.5)))
               *(1-smoothstep(22.,92.,in.distance))*(1-smoothstep(2.,5.,in.world.y));
    float warm=1.f-smoothstep(.05f,.5f,sun.z);
    float skyWeight=.53f+.32f*face.y;
    float3 fill=d.ambient*skyWeight*(1.f-.47f*d.direct);
    fill+=d.day*float3(.16,.125,.095)*(1.f-skyWeight);
    float3 key=d.tint*direct*(1.21f+.24f*warm)*saturate(dot(face,L));
    float3 lit=highlight+paint*sqrt(max(fill+key,float3(0)));
    // Pivot midtones without grading lamps, indicators or nocturnal emissions.
    if(in.kind!=3 && in.kind!=9 && in.kind!=22) {
        float3 x=saturate(lit);
        float3 contrast=x*(1.f-x)*(2.f*x-1.f);
        lit+=.34f*d.direct*contrast;
    }
    // Soft shoulder for pale concrete and reflected sun.
    float3 over=max(lit-.8f,float3(0));
    lit=min(lit,float3(.8f))+over/(1.f+5.f*over);
    lit+=(1-d.day)*(emission+paint*beam*float3(.64,.62,.55));
    return float4(mix(lit,d.horizon,fog),1);
}

struct SkyVertex { float4 position [[position]]; float2 uv; };
vertex SkyVertex skyVertex(uint id [[vertex_id]], constant float4 &mapping [[buffer(2)]]) {
    constexpr float2 points[] = {{-1,-1},{3,-1},{-1,3}};
    return {float4(points[id], .00001f, 1), points[id]*mapping.xy + mapping.zw};
}
fragment float4 skyFragment(SkyVertex in [[stage_in]], constant float4 &sun [[buffer(0)]],
        constant float4 &camera [[buffer(2)]],constant float4 &pose [[buffer(4)]],
        constant float4 &profile [[buffer(5)]]) {
    Daylight d=daylight(sun);
    float2 slope=float2(in.uv.x,(in.uv.y+.12)/camera.w)/cabFocal(camera.x);
    float3 ray=normalize(float3(slope,1));
    float3 toSun=relativePoint(sun.xzy,float4(0,0,pose.zw),float4(0,profile.yz,0));
    float cosSun=saturate(dot(ray,toSun));
    float elevation=saturate(dot(ray,relativePoint(float3(0,1,0),float4(0,0,pose.zw),float4(0,profile.yz,0))));
    float3 top=mix(float3(.012,.022,.065),sun.w==0 ? float3(.105,.395,.765) : d.horizon*.76,d.day);
    float3 sky=mix(d.horizon,top,1.f-exp(-(sun.w==0 ? 4.85f : 3.6f)*elevation));
    float angle=length(ray-toSun);
    float edge=max(.0003f,fwidth(angle));
    float disc=1.f-smoothstep(.00465f-edge,.00465f+edge,angle);
    float halo=.085f*exp(-angle*4.f)+.40f*exp(-angle*16.f);
    sky+=d.direct*d.tint*(.15f*pow(cosSun,9.f)+halo+disc*3.f);
    return float4(sky,1);
}

// Tools/export_cab.py: 24-byte vertices in Blender world coordinates.
struct CabPoint { packed_float3 xyz; char4 normal; uchar4 surface; half2 uv; };
struct CabPixel {
    float4 position [[position]];
    float3 rgb;
    float2 uv;
    float3 world;
    float3 normal;
    float3 view;
    float ao;
    uint kind [[flat]];
};
float3 cabPosition(CabPoint v,float step,thread float3 &n) {
    float3 p = float3(v.xyz);

    uint kind = v.surface.w;
    if (kind == 4) {
        float a = step * .055;
        float2x2 turn(float2(cos(a),sin(a)),float2(-sin(a),cos(a)));
        float2 pivot = float2(.713,1.15);
        p.yz = pivot + turn*(p.yz-pivot);
        n.yz = turn*n.yz;
    }
    return p;
}
float3 lightSpace(float3 world,float3 sun) {
    float3 u=normalize(cross(sun,float3(0,0,1)));
    float3 v=cross(u,sun);
    float3 p=world-float3(0,.55,1.14);
    return float3(dot(p,u)/2.25,dot(p,v)/2.25,.5-dot(p,sun)/4.5);
}
// Convert track XYZ (right, up, forward) to the cab's right, forward, up axes.
// The caster map spans 256 m in depth but only the cab footprint in XY.
float3 exteriorSpace(float3 p,float3 sun) {
    float3 q=lightSpace(p,sun);
    q.z=.98+(q.z-.5)*(4.5/256.0);
    return q;
}
vertex float4 exteriorVertex(uint id [[vertex_id]],device const RoutePoint *points [[buffer(1)]],
                            constant float4 &sun [[buffer(2)]],constant float4 &pose [[buffer(3)]],constant float4 &profile [[buffer(5)]],constant float2 &crowd [[buffer(6)]],constant float4x4 &vehicle [[buffer(7)]]) {
    float3 p=relativePoint((vehicle*float4(passengerPose(points[id],crowd,facadeUV(points,id)),1)).xyz,pose,profile);
    return float4(exteriorSpace(float3(p.x,p.z,p.y-1.05),sun.xyz),1);
}
float exteriorVisibility(float3 p,float3 sun,depth2d<float> map) {
    constexpr sampler s(coord::normalized,address::clamp_to_edge,filter::linear,compare_func::less_equal);
    float3 q=exteriorSpace(p,sun);
    float2 uv=q.xy*float2(.5,-.5)+.5;
    float sum=0;
    for(int i=-1;i<=1;i++) for(int j=-1;j<=1;j++)
        sum+=map.sample_compare(s,uv+float2(i,j)*.0035,q.z);
    return sum/9;
}
vertex float4 sunVertex(uint id [[vertex_id]],device const CabPoint *points [[buffer(1)]],
                        constant float4 &sun [[buffer(2)]],constant float &step [[buffer(3)]]) {
    float3 n=0;
    return float4(lightSpace(cabPosition(points[id],step,n),sun.xyz),1);
}
float visibility(float3 world,float3 normal,float3 sun,depth2d<float> map) {
    constexpr sampler shadow(coord::normalized,address::clamp_to_edge,filter::linear,compare_func::less_equal);
    float3 q=lightSpace(world+normal*.0028,sun);
    float2 uv=q.xy*float2(.5,-.5)+.5;
    float sum=0;
    for(int i=-1;i<=1;i++) for(int j=-1;j<=1;j++)
        sum+=map.sample_compare(shadow,uv+float2(i,j)/float(map.get_width()),q.z-.00034);
    return sum/9;
}
vertex CabPixel cabVertex(uint id [[vertex_id]], constant float4 &camera [[buffer(0)]],
                         device const CabPoint *points [[buffer(1)]],
                         constant float4 &mapping [[buffer(2)]],
                         constant float &step [[buffer(3)]]) {
    CabPoint v = points[id];
    uint kind = v.surface.w;
    float3 n=normalize(float3(v.normal.xyz)/127.0);
    float3 p=cabPosition(v,step,n);
    float3 ray = p-float3(camera.x,0,1.60);
    float2 front = cabFocal(camera.x)*float2(ray.x,camera.w*ray.z)-float2(0,.12*ray.y);
    return {float4((front-mapping.zw*ray.y)/mapping.xy,.55f*ray.y+.01575f,ray.y),
            float3(v.surface.xyz)/255.0,float2(v.uv),p,n,-ray,float(v.normal.w)/127,kind};
}
fragment float4 cabFragment(CabPixel in [[stage_in]],texture2d<float> lcd [[texture(0)]],
                            depth2d<float> map [[texture(1)]],depth2d<float> outside [[texture(2)]],constant float4 &sun [[buffer(0)]]) {
    Daylight d=daylight(sun);
    float3 p=in.world, n=normalize(in.normal), view=normalize(in.view);
    if(dot(n,view)<0) n=-n;
    float3 reflected=reflect(-view,n);
    float window=smoothstep(.52,.98,reflected.y)*(1-smoothstep(.14,.49,abs(reflected.z)));
    float lamp=(1-d.day)*.41+.32+.04*sun.w;
    if(in.kind==5) return float4(1,.99,.94,1);
    if(in.kind>=1 && in.kind<=3) {
        constexpr sampler s(filter::linear,address::clamp_to_edge);
        float2 uv=clamp(in.uv,0.002,0.998);
        uv.x=(uv.x+float(in.kind-1))/3.0;
        return float4(lcd.sample(s,uv).rgb*(.83+.17*d.day)+window*d.ambient*.055,1);
    }
    float rough=in.kind==0 ? clamp(in.uv.x,.18,.94) : .47;
    float metal=in.kind==0 ? saturate(in.uv.y) : .1;
    float3 base=pow(in.rgb,float3(2.2));
    float3 f0=mix(float3(.035),base,metal);
    float3 fresnel=f0+(1-f0)*pow(1-saturate(dot(n,view)),5.0);
    float3 strip=float3(copysign(.94,p.x),.48,2.15)-p;
    float soft=saturate(dot(n,normalize(strip))*.65+.35)/(1+.48*dot(strip,strip));
    float3 indoor=float3(1,.94,.83)*lamp*(.15+.80*soft);
    // Broad light from the windscreen and both side windows.
    float3 side=float3(copysign(1.34,p.x),.72,1.58)-p;
    float3 front=float3(0,1.5,1.49)-p;
    float wash=saturate(.48+.52*dot(n,normalize(side)))/(1+dot(side,side)*2);
    wash+=saturate(.5+.5*dot(n,normalize(front)))/(1+dot(front,front));
    float sunlit=d.direct>.001 ? exteriorVisibility(p,sun.xyz,outside) : 1;
    float towards=saturate(.5+.43*p.x*sun.x);
    float3 bounce=d.ambient*(.35+.19*n.z+.88*wash);
    bounce*=1-.18*d.direct*(1-sunlit);
    bounce+=d.tint*d.direct*sunlit*(.14+.48*towards)*(.28+wash);
    float hood=smoothstep(.63,.92,p.y)*(1-smoothstep(.10,.26,p.x));
    bounce*=1-.33*hood*(1-smoothstep(1.16,1.28,p.z));
    float ao=.19+.81*in.ao;
    float3 light=base*(bounce+indoor)*ao;
    float nl=saturate(dot(n,sun.xyz));
    if(nl>0 && d.direct>.001) {
        float lit=visibility(p,n,sun.xyz,map)*d.direct*sunlit;
        float gloss=pow(saturate(dot(reflected,sun.xyz)),clamp(2/pow(rough,4.0),4.0,320.0));
        light+=d.tint*lit*(base*nl*3.6+gloss*fresnel*3.5);
    }
    float highlight=pow(saturate(dot(reflected,normalize(strip))),16.0/rough);
    light+=fresnel*ao*(d.ambient*(.11+window*.72)+lamp*(.05+highlight*.9))*(1-rough);
    // Long specular reflection of the two ceiling luminaires.
    float3 ceiling=p+reflected*((2.15-p.z)/max(.01,reflected.z));
    float rim=1-smoothstep(.018,.065+rough*.46,abs(abs(ceiling.x)-.94));
    rim*=smoothstep(.03,.25,reflected.z)*(1-smoothstep(.89,1.28,abs(ceiling.y-.38)));
    light+=float3(1,.97,.89)*fresnel*rim*lamp*(1.1-rough);
    // Fine moulded texture anchored to the cab, independent of viewport size.
    float3 cell=fract(floor(p*690)*float3(.1031,.11369,.13787));
    cell+=dot(cell,cell.yzx+19.19);
    light*=1+.095*rough*(fract((cell.x+cell.y)*cell.z)-.5);
    // Gentle shoulder keeps sunlit paint from clipping.
    light=light*(1+light*.21)/(1+light*.92);
    return float4(pow(max(light,float3(0)),float3(1.0/2.2)),1);
}

// Rain is fixed to physical pane coordinates. The same host clock determines
// both the blade position and the last time each point was swept.
vertex SkyVertex glassVertex(uint id [[vertex_id]],constant float4 &mapping [[buffer(2)]]) {
    constexpr float2 points[]={{-1,-1},{3,-1},{-1,3}};
    return {float4(points[id],.51,1),points[id]*mapping.xy+mapping.zw};
}
float3 dropHash(float2 id) {
    float3 v=fract(id.xyx*float3(.1031,.1030,.0973));
    v+=dot(v,v.yxz+33.33);
    return fract((v.xxy+v.yzz)*v.zyx);
}
float segmentDistance(float2 p,float2 a,float2 b) {
    float2 axis=b-a;
    return length(p-a-axis*saturate(dot(p-a,axis)/dot(axis,axis)));
}
// A sliding bead collects a smaller pinned bead on contact. Keep the
// combined volume (r^3) and use the surface slope for refraction.
float3 bead(float2 q,float radius,float aa) {
    float2 u=q/max(radius,.001);
    float coverage=1-smoothstep(radius-aa,radius+aa,length(q));
    return float3(clamp(u,-1.,1.),coverage);
}
float3 drops(float2 p,float grid,float time,float since) {
    float2 cell=p*grid;
    float3 rnd=dropHash(floor(cell));
    float age=fract(time*(.25+floor(rnd.z*3)*.25)+rnd.x);
    float2 q=fract(cell)-float2(.19+.62*rnd.x,.31+.15*rnd.y);
    float aa=clamp(.48*max(length(dfdx(cell)),length(dfdy(cell))),.012,.18);
    float grow=smoothstep(.0,.14,age);
    float r=(.027+.065*rnd.z)*grow;
    float small=.68*r*step(.46,rnd.y);
    float dx=(rnd.x-.5)*.052;
    float fall=.36*smoothstep(.17,.97,age);
    float separation=length(float2(dx,.25-fall));
    float join=small>0 ? 1-smoothstep(.55,1.12,separation/max(r+small,.001)) : 0;
    if(fall>.25 && small>0) join=1;
    float volume=r*r*r+join*small*small*small;
    float merged=pow(volume,1./3.);
    float2 moving=q-float2(dx*join*.25,.25-fall-.095*join*smoothstep(.64,1.,age));
    moving.y*=1-.19*join;
    float3 result=bead(moving,merged,aa);
    if(small>0 && join<1) {
        float3 pinned=bead(q-float2(dx,0),small*(1-join),aa);
        pinned.z*=1-join;
        result=mix(result,pinned,pinned.z/max(.001,result.z+pinned.z));
        result.z=max(result.z,pinned.z);
    }
    result.z*=smoothstep(.0,.08,age)*(1-smoothstep(.91,1.,age))*smoothstep(.04,.26,since-.88*rnd.y);
    return result;
}
fragment float4 glassFragment(SkyVertex in [[stage_in]],constant float4 &sun [[buffer(0)]],
                              constant float &time [[buffer(1)]],constant float4 &camera [[buffer(2)]],
                              texture2d<float> scenery [[texture(3)]]) {
    float2 slope=float2(in.uv.x,(in.uv.y+.12)/camera.w)/cabFocal(camera.x);
    float2 p=float2(camera.x,1.6)+1.52*slope;
    float since=3;
    float day=daylight(sun).day;
    if(abs(p.x)>1.35) {
        float depth=(copysign(1.35,slope.x)-camera.x)/slope.x;
        p=float2(depth,1.6+depth*slope.y);
    } else {
        float2 pivot=float2(-.65,1.06);
        float phase=fract(time*.5);
        float angle=-1.02*cos(phase*6.2831853);
        float2 hub=pivot+.56*float2(sin(angle),cos(angle));
        float arm=segmentDistance(p,pivot,hub);
        float blade=segmentDistance(p,hub-float2(0,.232),hub+float2(0,.232));
        if(min(arm,blade)<.010 || distance(p,hub)<.022) {
            float edge=smoothstep(.004,.010,min(arm,blade));
            return float4(float3(.045,.055,.064)+.14*edge,1);
        }
        float theta=asin(clamp((p.x-pivot.x)/.56,-1.,1.));
        if(abs(theta)<1.02 && abs(p.y-pivot.y-.56*cos(theta))<.232) {
            float hit=acos(-theta/1.02)/6.2831853;
            since=2*min(fract(phase-hit),fract(phase+hit));
        }
    }
    float3 a=drops(p,22,time,since);
    float3 b=drops(p+4.32,46,time,since);
    float3 drop=a.z>b.z ? a : b;
    constexpr sampler lens(filter::linear,address::clamp_to_edge);
    float2 size=float2(scenery.get_width(),scenery.get_height());
    float2 uv=in.position.xy/size;
    float3 base=scenery.sample(lens,uv).rgb;
    if(drop.z<.001) return float4(base,1);
    float2 normal=drop.xy;
    float bend=(a.z>b.z ? .012 : .006)*(1+.48*dot(normal,normal));
    float2 offset=normal*float2(-1,1)*bend*size.y/size;
    float3 refracted=scenery.sample(lens,uv+offset).rgb;
    float glint=1-smoothstep(.06,.48,length(normal-float2(-.28,.43)));
    float rim=smoothstep(.5,1.,length(normal));
    float3 water=refracted*(.97-.45*rim)+float3(.82,.94,1)*(.49*glint+.15*saturate(-normal.y))*(.33+.67*day);
    return float4(mix(base,water,drop.z),1);
}
