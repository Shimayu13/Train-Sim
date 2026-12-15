"""Blender 4.4 background conversion, PLATEAU LOD1 + GSI RailCL."""
import sys,json,struct,ctypes as ct, math
from pathlib import Path
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from m3_rail import read
folder=Path('Local/M3')
out=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/Ofuna.m3pack')
dll=ct.CDLL(str(next(Path(bpy.utils.resource_path("LOCAL")).rglob('libextern_draco.dylib'))))
P,U,S=ct.c_void_p,ct.c_uint32,ct.c_size_t
for k,ret,args in [('Create',P,[]),('Release',None,[P]),('Decode',ct.c_bool,[P,P,S]),('GetVertexCount',U,[P]),('GetIndexCount',U,[P]),('ReadIndices',ct.c_bool,[P,S]),('CopyIndices',None,[P,P]),('ReadAttribute',ct.c_bool,[P,U,S,ct.c_char_p]),('CopyAttribute',None,[P,U,P])]:
    func=getattr(dll,'decoder'+k);func.restype=ret;func.argtypes=args
def decode(path):
    b=path.read_bytes()
    a,h,l,_=struct.unpack_from('<4I',b,12)
    table=json.loads(b[28+a+h:28+a+h+l])
    lod=np.frombuffer(b,np.uint8,len(table['gml_id']),28+a+h+l+table['_lod']['byteOffset'])
    i=28+sum(struct.unpack_from('<4I',b,12))
    size=struct.unpack_from('<I',b,i+12)[0]
    g=json.loads(b[i+20:i+20+size])
    center=np.array(g['extensions']['CESIUM_RTC']['center'])
    for mesh in g['meshes']:
        for prim in mesh['primitives']:
            dr=prim['extensions']['KHR_draco_mesh_compression']
            view=g['bufferViews'][dr['bufferView']]
            start=i+28+size+view.get('byteOffset',0)
            data=b[start:start+view['byteLength']]
            d=dll.decoderCreate()
            assert dll.decoderDecode(d,data,len(data))
            def attr(key,typ,kind,shape,dtype):
                a=np.empty((dll.decoderGetVertexCount(d),shape),dtype)
                idx=dr['attributes'][key]
                assert dll.decoderReadAttribute(d,idx,typ,kind)
                dll.decoderCopyAttribute(d,idx,a.ctypes.data)
                return a
            pos=attr('POSITION',5126,b'VEC3',3,np.float32)
            uv=None
            if 'TEXCOORD_0' in dr['attributes']:
                uv=attr('TEXCOORD_0',5126,b'VEC2',2,np.float32)
                imageView=g['bufferViews'][g['images'][0]['bufferView']]
                offset=i+28+size+imageView.get('byteOffset',0)
                source=path.with_suffix('.webp')
                source.write_bytes(b[offset:offset+imageView['byteLength']])
                image=bpy.data.images.load(str(source.resolve()))
                print(path,image.size[:],uv.min(),uv.max())
                image.scale(image.size[0]//2,image.size[1]//2)
                image.filepath_raw=str(out.with_name(path.stem+'.png').resolve())
                image.file_format='PNG'
                image.save()
            kind=g['accessors'][prim['attributes']['_BATCHID']]['componentType']
            ids=attr('_BATCHID',kind,b'SCALAR',1,{5121:np.uint8,5123:np.uint16,5125:np.uint32}[kind]).ravel()
            indices=np.empty(dll.decoderGetIndexCount(d),np.uint32)
            assert dll.decoderReadIndices(d,5125)
            dll.decoderCopyIndices(d,indices.ctypes.data)
            dll.decoderRelease(d)
            yield center+pos[:,[0,2,1]]*[1,-1,1],ids,indices.reshape(-1,3),uv,lod
lat,lon=np.radians([35.354,139.531])
c,s=np.cos(lat),np.sin(lat)
u,v=np.cos(lon),np.sin(lon)
e2=.00669437999014
N=6378137/math.sqrt(1-e2*s*s)
origin=np.array([N*c*u,N*c*v,N*(1-e2)*s])
axes=np.array([[-v,u,0],[-s*u,-s*v,c],[c*u,c*v,s]])
def route():
    tiles=[list(read(folder/name,y)) for name,y in [('rail.pbf',25879),('25878.pbf',25878),('25877.pbf',25877)]]
    points=[]
    for t,k in [(0,2),(1,8),(1,3),(1,0),(2,14)]:
        for x,y in reversed(tiles[t][k]):
            if not points or y>points[-1][1]:points.append((x,y))
    # Northbound RailCL fragments, ordered by tile and feature index.
    for y,keys in [(25876,[1]),(25875,[4,3]),(25874,[2,0]),(25873,[1,0]),
                   (25872,[0]),(25871,[1,0]),(25870,[2,0]),(25869,[11,10,3,2]),(25868,[1])]:
        x=58168 if y>=25875 else 58169
        name=f'{y}.pbf' if x==58168 else f'{x}-{y}.pbf'
        pieces=list(read(folder/'north'/name,y,x))
        for k in keys:
            for a,b in sorted(pieces[k],key=lambda v:v[1]):
                if b>points[-1][1]+.5:points.append((a,b))
    pts=np.array(points)
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
    d-=np.interp(0,pts[:,1],d)
    print("LENGTH",d[-1])
    d-=145  # estimated north end of platform, relative to the M3 map origin
    # Continue the last tangent only in the scenery beyond the playable km.
    assert d[-1]>5700
    if d[0]>-330:
        pts=np.vstack([pts[0]+(pts[1]-pts[0])*(-331-d[0])/(d[1]-d[0]),pts])
        d=np.r_[-331,d]


    curve=np.stack([np.interp(np.arange(-330,5731),d,z) for z in pts.T],axis=1)
    return np.stack([np.convolve(z,np.hanning(61)/30,'valid') for z in curve.T],axis=1)
# Station coordinates relative to the western RailCL reference. Blend the
# departure road back toward the through pair, preserving arc-length sampling.
def ease(distance,start,end):
    t=np.clip((distance-start)/(end-start),0,1)
    return t*t*(3-2*t)
reference=route()
stations=np.arange(-300,5701)
# Suppress kinks at tile and railway-group boundaries north of Kasama.
kernel=np.hanning(171)
filtered=np.column_stack([np.convolve(np.pad(a,85,mode='edge'),kernel/kernel.sum(),'valid') for a in reference.T])
reference+=(filtered-reference)*(ease(stations,900,1150)*(1-ease(stations,5500,5610)))[:,None]
direction=np.gradient(reference,axis=0)
direction/=np.linalg.norm(direction,axis=1)[:,None]
t=ease(stations,0,365)
shift=15.6-11.5*t*t*(3-2*t)
path=reference+shift[:,None]*direction[:,::-1]*[1,-1]
length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
length-=length[300]
corridor=np.column_stack([np.interp(stations,length,a) for a in path.T])
assert np.allclose(np.linalg.norm(np.diff(corridor[250:5801],axis=0),axis=1),1,atol=.002)

from m3_alignment import alignment, active, ends, freight, roads, sample, up
offsets,lift,profile=alignment(corridor[250:])
def lateral(x,s):
    return sample(offsets[x],s)
def elevation(x,s):
    return sample(lift,s) if x==up else 0

def river(s):
    return -42-41*(1-ease(s,288,550))-44*ease(s,1920,2440)

line=corridor[250:]
# Engine coordinates (east, up, north). Split the caster prefix from low geometry.
casters=bytearray()
ground=bytearray()
vertex=struct.Struct('<fffI')
def shade(rgb,k):
    return sum(min(255,int(((rgb>>i)&255)*k))<<i for i in (0,8,16))
def emit(dst,points,color,kind=0):
    for x,y,z in points:dst.extend(vertex.pack(x,y,z,color|(kind<<24)))
count=0
photos={}
for f in sorted((folder/'north').glob('*.b3dm'))+sorted(folder.glob('14115-*.b3dm'))+sorted((folder/'lod2').glob('*.b3dm')):
    for pos,ids,faces,uv,lod in decode(f):
        xyz=(pos-origin)@axes.T
        # Flatten terrain for M3, retaining the individual LOD1 heights.
        delta=xyz[:,0]-np.interp(xyz[:,1],corridor[:,1],corridor[:,0])
        keep=(abs(delta)<285)&(xyz[:,1]>-140)&(xyz[:,1]<5800)
        keep &= (lod[ids]==(2 if uv is not None else 1))
        batches=np.unique(ids[keep])
        # A station roof can span the entire corridor without a vertex inside it.
        lo=np.full(len(lod),np.inf)
        hi=np.full(len(lod),-np.inf)
        np.minimum.at(lo,ids,delta)
        np.maximum.at(hi,ids,delta)
        north=xyz[:,1]
        distance=np.interp(north,corridor[:,1],stations)
        edge=np.full(len(lod),-np.inf)
        np.maximum.at(edge,ids,52-20*ease(distance,84,414))
        bad=np.flatnonzero((hi>-27)&(lo<edge))
        on_water=(distance>288)&(distance<2440)&(abs(delta-river(distance))<16)
        # Test whole building footprints against the oblique river in track coordinates.
        if north.max()>4500:
            idx=np.rint(distance+50).astype(int).clip(1,len(line)-2)
            axis=(line[idx+1]-line[idx-1])*.5
            local=xyz[:,:2]-line[idx]
            across=local[:,0]*axis[:,1]-local[:,1]*axis[:,0]
            bank_distance=idx-50+(local*axis).sum(axis=1)-5064-.39*across
            near=np.full(len(lod),np.inf)
            far=np.full(len(lod),-np.inf)
            np.minimum.at(near,ids,bank_distance)
            np.maximum.at(far,ids,bank_distance)
            on_water |= (abs(across)<130)&(near[ids]<23)&(far[ids]>-23)
        bad=np.union1d(bad,ids[on_water])
        for j in np.intersect1d(batches,bad):
            print('EXCLUDED',f.stem,j,round(lo[j]),round(hi[j]))
        used=np.isin(ids,np.setdiff1d(batches,bad))
        if not used.any(): continue
        count+=len(np.unique(ids[used]))
        base=np.full(int(ids.max())+1,np.inf)
        np.minimum.at(base,ids,xyz[:,2])
        xyz[:,2]-=base[ids]+.42
        selected=faces[used[faces[:,0]]]
        if uv is not None:
            photos[f.stem]=len(np.unique(ids[used]))
            print('PHOTO',f.stem,photos[f.stem],xyz[used].min(axis=0),xyz[used].max(axis=0))
            # Two 15-bit glTF coordinates, atlas bit and photo flag.
            assert f.stem in ('14204-data47','14204-data48')
            q=np.rint(np.clip(uv,0,1)*32767).astype(np.uint32)
            packed=q[:,0] | (q[:,1]<<15) | (0xc0000000 if f.stem.endswith('48') else 0x80000000)
            for j in selected.ravel():
                x,y,z=xyz[j]
                casters.extend(vertex.pack(x,z,y,packed[j]))
            continue
        height=np.zeros(len(lod))
        np.maximum.at(height,ids,xyz[:,2])
        blocks=np.unique(ids[used & (distance>175)&(distance<500)&(delta>30)&(delta<145)&(height[ids]>21)])
        print('BALCONIES',f.stem,blocks)
        tris=xyz[selected]
        normals=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
        normals/=np.maximum(.00001,np.linalg.norm(normals,axis=1))[:,None]
        for tri,n,building in zip(tris,normals,ids[selected[:,0]]):
            roof=abs(n[2])>.7
            palette=[0xd9d3c8,0xc5c6c2,0xdadad6,0xb4a491,0xa6aeb3]
            rgb=0x697684 if roof else palette[int(building)%5]
            emit(casters,tri[:,[0,2,1]],shade(rgb,.82+.17*n[0]+.10*n[1]),0 if roof else (7 if building in blocks else 1))
tangent=np.gradient(line,axis=0)
tangent/=np.linalg.norm(tangent,axis=1)[:,None]
assert np.isfinite(tangent).all()
def point(x,y,d):
    k=d+50
    i=int(k)
    f=k-i
    a,b=line[i]; e,n=tangent[i]
    return a+f*e+x*n,y+sample(profile[:,0],d),b+f*n-x*e
def quad(dst,a,b,c,d,col,kind=0):
    emit(dst,(a,b,c,a,c,d),col,kind)
def beam(x,y,s,w,h,end,col,ex=None,ey=None,kind=0):
    dst=casters if y>1.9 else ground
    def rect(cx,cy,z):
        return [point(cx+dx*w/2,cy+dy*h/2,z) for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    a=rect(x,y,s);b=rect(x if ex is None else ex,y if ey is None else ey,end)
    for i,k in enumerate([.55,.83,1,.70]):
        j=(i+1)%4
        quad(dst,a[i],a[j],b[j],b[i],shade(col,k),kind)
    if end-s<2:
        quad(dst,*a,shade(col,.86),kind)
        quad(dst,*b,shade(col,.86),kind)
# Oblique Kashio crossing beneath the south end of the two islands (photo 10).
def bank(x,d,h):
    return point(x,h,5064+.39*x+d)
for z in range(-300,6100,100):
    if 4600<=z<5400: continue
    quad(ground,(-900,-.45,z),(1200,-.45,z),(1200,-.45,z+100),(-900,-.45,z+100),0x797f60,2)
for x in range(-120,120,4):
    quad(ground,bank(x,-14,-4),bank(x+4,-14,-4),bank(x+4,14,-4),bank(x,14,-4),0x284542)
    for sign in (-1,1):
        def rim(a):
            return (bank(a,sign*21,0)[0],-.45,5000+sign*400)
        quad(ground,rim(x),rim(x+4),bank(x+4,sign*21,-.45),bank(x,sign*21,-.45),0x797f60,2)
        quad(ground,bank(x,sign*21,-.45),bank(x+4,sign*21,-.45),
             bank(x+4,sign*14,-4),bank(x,sign*14,-4),0x60754a)
for x,border in [(-120,-900),(120,1200)]:
    for sign in (-1,1):
        a=(bank(x,sign*21,0)[0],-.45,5000+sign*400)
        b=bank(x,sign*21,-.45)
        quad(ground,a,b,(border,-.45,b[2]),(border,-.45,a[2]),0x797f60,2)
    a,b=bank(x,-21,-.45),bank(x,21,-.45)
    quad(ground,a,b,(border,-.45,b[2]),(border,-.45,a[2]),0x797f60,2)
for x in (-19.25,-12,0,4.4,16.4):
    width=8.55 if x==-19.25 else 4.15
    z=5064+.39*x
    beam(x,-.88,z-24,width,1.14,z+24,0x77828b)
    for sign in (-1,1):
        beam(x+sign*(width/2-.1),-.22,z-24,.2,1.35,z+24,0x5596ba)
        beam(x,-2.1,z+sign*20,width,3.2,z+sign*20+1,0x878784)

def along(x,y,s,w,h,end,col,dx=0,**kwargs):
    def z(t):
        return elevation(x,t)+(dx*sample(profile[:,2],t) if x==0 else 0)
    ey=kwargs.pop('ey',y)
    beam(lateral(x,s)+dx,y+z(s),s,w,h,end,col,ex=lateral(x,end)+dx,ey=ey+z(end),**kwargs)

def outer(t):
    return lateral(freight[0],t)

def branch(t):
    # Single-track Negishi connection leaves the pair on the river side.
    return outer(t)+(-21-outer(t))*ease(t,240,480) - 3*ease(t,240,480)*(1-ease(t,480,800)) + 75*max(0,(t-860)/380)**2

def boundary(t):
    return min(outer(t),branch(t))

for s in range(-40,5680,4):
    # Continuous weathered ballast across the formation below individual beds.
    def shoulder(t):
        return boundary(t)-2.5,lateral(active(t)[-1],t)+2.5
    l,r=shoulder(s)
    l2,r2=shoulder(s+4)
    quad(ground,point(l,-.32,s),point(r,-.32,s),point(r2,-.32,s+4),
         point(l2,-.32,s+4),0x796958 if s<680 else 0x817766,2)
    # Close the raised formation to the surrounding flat terrain.
    for edge,edge2,dx in [(l,l2,-1.6),(r,r2,1.6)]:
        toe=list(point(edge+dx,0,s))
        toe2=list(point(edge2+dx,0,s+4))
        toe[1]=toe2[1]=-.46
        quad(ground,point(edge,-.32,s),point(edge2,-.32,s+4),toe2,toe,0x667247,2)
    if 1760<=s<=1960 and s%32==0:
        # Straddle the two Tokaido roads and clear the lower overhead portals.
        for cx in (-4,9):
            beam(cx,3.95,s,1.1,8.7,s+1.25,0x99998f)
        beam(2.5,8.49,s,15,.58,s+1.25,0x77828b)
    for x in active(s):
        if x==up and 1272<=s<2460:
            along(x,-.77,s,4.15,.92,s+4,0x818789)
            for side in (-1,1):
                along(x,.09,s,.16,1.48,s+4,0x657e8b,2*side)
            h=elevation(x,s)
            if s%24==0 and h>1.4 and not 1760<s<1960:
                beam(lateral(x,s),(h-1.6)/2,s,1.7,h-.8,s+1.5,0x92928b)
        along(x,-.295,s,3.48,.29,s+4,0x917564,kind=2)
        for side in (-.567,.567):
            along(x,-.085,s,.112,.122,s+4,0x80593b,side)
            along(x,-.013,s,.067,.035,s+4,0xe2e2db,side)
    for y,w,h,color in [(.26,.13,1.41,0x9b9e9b),(1,.18,.08,0xdddcd7)]:
        beam(boundary(s)-3.1,y,s,w,h,s+4,color,ex=boundary(s+4)-3.1)
        along(active(s)[-1],y,s,w,h,s+4,color,3.1)
for s in np.arange(-38,5678,.625):
    for road in active(s):
        x=lateral(road,s)
        def sleeper(dx,t):
            bank=sample(profile[:,2],t) if road==0 else 0
            return point(lateral(road,t)+dx,elevation(road,t)-.143+dx*bank,t)
        quad(ground,sleeper(-1.12,s),sleeper(1.12,s),sleeper(1.12,s+.22),sleeper(-1.12,s+.22),0x98887c)
    for r in [-.567,.567]:
        along(0,-.13,s,.26,.026,s+.21,0x52473d,r)
def portal(left,right,s):
    for h in [7.2,7.88]:beam((left+right)/2,h,s,right-left,.12,s+.16,0x657073)
    for x,x2 in zip(np.linspace(left,right,37),np.linspace(left,right,37)[1:]):
        a,b=(7.2,7.88) if round((x-left)*36/(right-left))%2 else (7.88,7.2)
        for z in (s,s+.12):
            quad(casters,point(x,a-.05,z),point(x2,b-.05,z),
                 point(x2,b+.05,z),point(x,a+.05,z),0x717a7c)
def suspension(x,s):
    along(x,6.7,s,.08,1,s+.1,0x444645)
    for j in range(4):along(x,6.96+.055*j,s-.02,.17,.03,s+.13,0xe1ddd1)

for s in range(-30,5650,40):
    left,right=(outer(s) if s>=490 else boundary(s))-2.7,lateral(active(s)[-1],s)+2.7
    for x in [left,right]:
        beam(x,3.65,s,.24,8.2,s+.24,0x777e7d)
        beam(x,.05,s-.09,.44,1,s+.34,0xb0afaa)
    # Split overhead portals beside the upper deck on the approaches.
    if 1270<=s<2460 and elevation(up,s)<9.4:
        cx=lateral(up,s)
        for x in (cx-2.35,cx+2.35):
            beam(x,3.65,s,.16,8.2,s+.16,0x777e7d)
        for l,r in ((left,cx-2.35),(cx+2.35,right)):
            beam((l+r)/2,7.4,s,r-l,.4,s+.16,0x657073)
    else:
        portal(left,right,s)
    if 1270<=s<2460:
        along(up,3.25,s,.16,6.5,s+.18,0x828987,-1.9)
        along(up,6.38,s,2.2,.14,s+.18,0x777e7d,-.95)
    for x in active(s):
        if x==up and 1270<=s<2460:
            along(x,6.32,s,.09,.6,s+.1,0x444645)
        else:
            suspension(x,s)
        for j in range(8):
            z=s+5*j
            if x not in active(z): break
            finish=min(z+5,ends.get(x,6000))
            wire=lambda t:6.3-.32*math.sin(t*math.pi/8)
            along(x,5.36,z,.025,.025,finish,0x353839)
            along(x,wire(j),z,.026,.026,finish,0x343739,ey=wire(j+1))
            along(x,(wire(j)+5.36)/2,z,.018,wire(j)-5.36,z+.022,0x484842)

# PLATEAU data58 batches 387, 373, 17, 440. Open-sided roof replacements.
for i,end in enumerate([8,4,60,12]):
    x=(roads[2*i]+roads[2*i+1])/2
    for s in range(-40,end,4):
        beam(x,.34,s,7.9,1.5,s+4,0xaca9a3)
        for side in (-1,1):
            beam(x+side*3.49,1.10,s,.34,.04,s+4,0xffbc28)
            beam(x+side*3.86,1.1,s,.09,.035,s+4,0xf1f1ee)
        if s<end-12:
            beam(x,4.78,s,8.1,.16,s+4,0xc1c6c1)
            beam(x,4.52,s,8,.23,s+.17,0x677476)
            for side in (-1,1):
                beam(x+side*4,4.76,s,.105,.23,s+4,0x528776)
                if s%8==0:
                    beam(x+side*1.3,2.83,s,.28,3.5,s+.28,0xe3ded4)
                    beam(x+side*2.6,4.64,s+.5,.1,.08,s+3.7,0xffffeb,kind=3)
# Estimated switchwork, fixed route. Extra timbers only in the gap between roads.
def link(path,start,end,parent):
    for z in range(start,end,2):
        a,b=path(z),path(z+2)
        if abs(a-parent(z))>2:
            beam(a,-.30,z,3.4,.28,z+2,0x917564,ex=b,kind=2)
        for side in (-.567,.567):
            beam(a+side,-.085,z,.1,.12,z+2,0x89563d,ex=b+side)
            beam(a+side,-.013,z,.065,.035,z+2,0xd9d7cd,ex=b+side)
        if abs(a-parent(z))>1:
            for j in range(3):
                t=z+j*2/3
                x=path(t)
                quad(ground,point(x-1.12,-.14,t),point(x+1.12,-.14,t),
                     point(x+1.12,-.14,t+.22),point(x-1.12,-.14,t+.22),0xa9a59b)
        beam(a,5.36,z,.025,.025,z+2,0x373736,ex=b)

assert branch(240)==outer(240)
link(branch,240,480,outer)
def switch(path,stock,start,end):
    gap=lambda t:path(t)-stock(t)
    frog=min(range(start,end+1),key=lambda t:abs(abs(gap(t))-1.134))
    sign=1 if gap(frog)>0 else -1
    for z in range(frog-4,frog+4):
        for x,dx in [(stock,-.44*sign),(path,.44*sign)]:
            beam(x(z)+dx,-.054,z,.055,.102,z+1,0x998679,ex=x(z+1)+dx)
    blade=min(range(start,end+1),key=lambda t:abs(abs(gap(t))-.14))
    # Tapered point blade against the stock rail.
    toward=1 if frog>blade else -1
    tip=blade-toward*5
    for j in range(10):
        a=tip+j*toward
        b=a+toward
        side=sign*.567
        beam(stock(a)+side-sign*.009*j,-.023,a,.012+.005*j,.054,b,
             0xb7b5ae,ex=stock(b)+side-sign*.009*(j+1))
    x=stock(blade)-sign*1.46
    beam(x,.012,blade,.56,.31,blade+.78,0x535956)
    beam(x,.18,blade,.59,.04,blade+.78,0xada99a)
    beam(stock(blade)-sign*.64,-.092,blade+.3,1.7,.06,blade+.4,0x403f3d)
switch(lambda t:lateral(roads[0],t),lambda t:0,16,236)
switch(lambda t:lateral(roads[3],t),lambda t:4.4,84,452)
switch(branch,outer,240,480)
# Totsuka approach, fixed diagonal connection between the up lines.
def crossover(t):
    return lateral(up,t)*(1-ease(t,4656,4808))
link(crossover,4656,4808,lambda t:lateral(up,t) if t<4732 else 0)
switch(crossover,lambda t:lateral(up,t),4656,4732)
switch(crossover,lambda t:0,4732,4808)
for i,a in [(7,320),(6,520)]:
    switch(lambda t:lateral(roads[i],t),lambda t:lateral(roads[i-1],t),a,a+160)

# Cable ducts and louvred relay boxes, outside the nearest rail.
for z in range(80,4952,8):
    beam(boundary(z)-2.1,-.11,z,.42,.22,z+8,0xbab5a7,ex=boundary(z+8)-2.1)
for z in range(90,4940,160):
    x=lateral(active(z)[-1],z)+2.2
    beam(x,-.19,z,1,.52,z+1,0x83827a)
    beam(x,.76,z+.1,.84,1.42,z+.9,0xcaccc2)
    beam(x,1.5,z+.04,.95,.08,z+.96,0x808983)
    for j in range(5):
        beam(x,1.06+j*.06,z+.08,.52,.023,z+.11,0x535955)
beam(10,9,164,80,1.18,171,0xbcc9c6)
for z in (164,170.9):
    beam(10,10.78,z,80,.09,z+.09,0xa9b8b7)
    for x in range(-30,51,2):
        beam(x,10.18,z,.07,1.2,z+.07,0x879493)
for x in (-29,49):
    beam(x,4,165,1.18,9,170,0xaaa9a1)
# Totsuka paired islands, central bridge concourse and entrance stairs.
for x in (-6,10.4):
    for z in range(5032,5368,4):
        beam(x,.33,z,8.7,1.52,z+4,0x96918a)
        for sign in (-1,1):
            beam(x+sign*4.23,1.11,z,.22,.04,z+4,0xe6e2db)
            beam(x+sign*3.77,1.11,z,.36,.045,z+4,0xf6bf42)
        if 5036<=z<5344:
            beam(x,5.04,z,9,.18,z+4,0xaeb6b7)
            beam(x,4.83,z,8.9,.24,z+.17,0x677173)
            for sign in (-1,1):
                beam(x+sign*4.4,4.96,z,.17,.3,z+4,0x487a71)
                beam(x+sign*2.9,4.82,z+.45,.16,.08,z+3.6,0xfffbe1,kind=3)
            if z%8==0:
                beam(x,2.94,z,.42,3.8,z+.4,0xe7e6db)
                beam(x,3.34,z-.03,.45,.37,z+.45,0x35856e)
                beam(x,4.18,z-.1,2.8,.54,z+.06,0xf5f6ee)
                beam(x,4.04,z-.12,2.8,.1,z-.1,0x29965a)
    for z in [5120,5256]:
        for j in range(27):
            beam(x,1.1+j*.105,z+j*.36,3.5,.23+j*.21,z+j*.36+.36,0xb8b7b4)
beam(4,10,5190,68,5.2,5248,0xb2aaa1)
beam(4,12.8,5189,69,.46,5249,0xd0d2ce)
for x in range(-28,37,3):
    beam(x,10.1,5189.85,2.68,2.15,5190,0x415768)
for x in (-6,10.4,31):
    for z in range(5192,5248,12):beam(x,3.6,z,1.1,7.8,z+1.2,0x92928d)

# Kashio river, retaining walls and bank-side road.
for z in range(288,2440,4):
    a,b=river(z),river(z+4)
    beam(a,-.411,z,27,.05,z+4,0x324e51,ex=b)
    for side in (-14,14):
        beam(a+side,.12,z,.78,1.13,z+4,0x777872,ex=b+side)
        beam(a+side,.74,z,.85,.12,z+4,0xc6c5bd,ex=b+side)
    beam(a-19,-.36,z,9,.15,z+4,0x616366,ex=b-19)
    beam(a-19,-.27,z,.14,.02,z+2,0xf3ebcd,ex=(a+b)/2-19)
# Curved steel ribs of the pedestrian crossing.
for z in (164,170.9):
    for i in range(39):
        x=-29+2*i
        def arch(u):return 10.6+4.7*(1-((u-10)/39)**2)
        y,h=arch(x),arch(x+2)
        quad(casters,point(x,y,z),point(x+2,h,z),point(x+2,h+.2,z),point(x,y+.2,z),0xb8c5c8)
        beam(x,(y+10)/2,z,.1,y-10,z+.1,0xb1bdbd)
# Kasama bridge, elevated road and subsequent overpasses (approximate chainages).
for side in (-1,1):
    for i in range(32):
        def ramp(j,dx,dy):
            t=j*math.pi/32
            return point(10+side*(40+(9+dx)*math.sin(t)),9.5-j*.11+dy,158.5+(9+dx)*math.cos(t))
        quad(casters,ramp(i,-2,0),ramp(i,2,0),ramp(i+1,2,0),ramp(i+1,-2,0),0x818993)
        for dx in (-2,2):
            quad(casters,ramp(i,dx,-.55),ramp(i,dx,.65),ramp(i+1,dx,.65),ramp(i+1,dx,-.55),0xadbbbf)
    for i in range(30):
        z=149.5-2*i
        beam(10+side*40,5.98-i*.2,z,4,.42,z-2,0xa3aeb4,ey=5.78-i*.2)
for z,width,height in [(800,15,17),(1040,38,19),(1260,4,9),(2730,4,9),(3150,14,9),(4020,10,9)]:
    beam(-9,height,z,110,1.35,z+width,0x737f88)
    for t in (z,z+width-.3):
        beam(-9,height+1.1,t,110,1,.32+t,0xaab3b8)
        beam(-9,height-.35,t-.05,110,.9,t+.35,0x467495)
    for x in (-58,-31,32):
        beam(x,height/2-.55,z+1,2,height,z+width-1,0x999b9a)
# Flyover. Leave the through tracks clear below the blue steel spans.
def level(t):
    return 10.4*ease(t,480,932)
for z in range(480,1240,4):
    a,b=level(z),level(z+4)
    x,x2=branch(z),branch(z+4)
    def span(dx,y,w,h,color):
        beam(x+dx,a+y,z,w,h,z+4,color,ex=x2+dx,ey=b+y)
    span(0,5.36,.025,.025,0x383838)
    if z%40==0:
        beam(x-2,a+3,z,.18,6,z+.2,0x737978)
        beam(x-1,a+5.8,z,2.3,.12,z+.15,0x737978)
    for j in range(6):
        t=z+j*2/3
        beam(branch(t),level(t)-.095,t,2.26,.06,t+.22,0x948a7d)
    span(0,-.62,4.4,1.05,0x828989)
    for side in (-1,1):
        span(.567*side,-.032,.09,.07,0xbbaba1)
        span(2*side,.38,.18,.92,0x39799e if a>5 else 0x77797b)
    if z in (964,996,1028,1060,1092,1124):
        # Portal supports for the blue link over the through roads (photo 1).
        for cx in (-21,21):
            beam(cx,4,z,1,9,z+1,0x959998)
        beam(0,8.82,z,43,.7,z+1,0x447a9d)
    if z%20==0 and a>1 and z<940:
        beam(x,a/2-.6,z,1.45,a-.8,z+1.6,0x878882)
# Small clusters of foliage along the fence.
rng=np.random.default_rng(235)
for z in range(80,5000,7):
    x=(boundary(z)-4.6 if rng.random()<.55 else lateral(active(z)[-1],z)+4.3)
    if x<0 and 320<z<2020:continue
    h=rng.uniform(.65,4.7)
    beam(x,h*.27,z,.18,h*.65,z+.19,0x66513a)
    for j in range(6):
        a=x+rng.uniform(-1.1,1.1)
        b=z+rng.uniform(-.8,.8)
        r=h*rng.uniform(.25,.53)
        center=h*rng.uniform(.56,.96)
        ring=[point(a+r*math.cos(t),center+r*rng.uniform(-.3,.3),b+r*math.sin(t)) for t in np.arange(6)*math.pi/3]
        for k in range(6):
            col=[0x597541,0x445f36,0x647d41,0x3c633b][(k+j+z)%4]
            emit(casters,[ring[k-1],ring[k],point(a,center+r,b)],col,6)
            emit(casters,[ring[k-1],ring[k],point(a,center-r,b)],shade(col,.65),6)

for z in [120,380,660,850,950,4350,4850,5050,5150,5250,5350]:
    beam(-1.59,.94,z,.07,2.64,z+.08,0x454b52)
    beam(-1.59,2.2,z-.04,.54,.54,z+.11,0xffb32e if z==5350 else 0xf3f0e6)
    beam(-1.59,2.2,z-.06,.31,.31,z-.04,0x28323c)
with out.open('wb') as f:
    f.write(struct.pack('<4sIII',b'M3A4',len(line),len(casters)//16,len(ground)//16))
    f.write(np.column_stack((line,tangent)).astype('<f4').tobytes())
    f.write(profile.astype('<f4').tobytes())
    # Northing is monotone. Each triangle belongs to one 100 m draw range.
    table=[]
    base=0
    for raw in (casters,ground):
        triangles=np.frombuffer(raw,'<u4').reshape(-1,3,4)
        north=triangles.view('<f4')[:,:,2].mean(axis=1)
        bins=np.clip(np.interp(north,corridor[:,1],stations)//100,0,57).astype(int)
        table.extend(base+3*np.r_[0,np.cumsum(np.bincount(bins,minlength=58))])
        f.write(triangles[np.argsort(bins,kind='stable')].tobytes())
        base+=len(triangles)*3
    f.write(np.array(table,dtype='<u4').tobytes())
print('OFUNA',count,len(line),out.stat().st_size)
