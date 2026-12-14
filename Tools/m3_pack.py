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
    pts=np.array(points)
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
    d-=np.interp(0,pts[:,1],d)
    print("LENGTH",d[-1])
    d-=145  # estimated north end of platform, relative to the M3 map origin
    # Continue the last tangent only in the scenery beyond the playable km.
    assert d[-1]>1050
    if d[0]>-330:
        pts=np.vstack([pts[0]+(pts[1]-pts[0])*(-331-d[0])/(d[1]-d[0]),pts])
        d=np.r_[-331,d]
    pts=np.vstack([pts,pts[-1]+(pts[-1]-pts[-2])*(1201-d[-1])/(d[-1]-d[-2])])
    d=np.r_[d,1201]
    curve=np.stack([np.interp(np.arange(-330,1201),d,z) for z in pts.T],axis=1)
    return np.stack([np.convolve(z,np.hanning(61)/30,'valid') for z in curve.T],axis=1)
# Station coordinates relative to the western RailCL reference. Blend the
# departure road back toward the through pair, preserving arc-length sampling.
def ease(distance,start,end):
    t=np.clip((distance-start)/(end-start),0,1)
    return t*t*(3-2*t)
reference=route()
stations=np.arange(-300,1171)
direction=np.gradient(reference,axis=0)
direction/=np.linalg.norm(direction,axis=1)[:,None]
shift=15.6-11.5*ease(stations,0,365)
path=reference+shift[:,None]*direction[:,::-1]*[1,-1]
length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
length-=length[300]
corridor=np.column_stack([np.interp(stations,length,a) for a in path.T])
assert np.allclose(np.linalg.norm(np.diff(corridor[250:1301],axis=0),axis=1),1,atol=.002)

# Eight roads around four canopy footprints. Distances are estimates in metres.
roads=(-11.2,0,4.4,15.6,20,31.2,35.6,46.8)
open_line=(-8.4,0,4.4,9,13.4,18,22.4,27)
def lateral(x,s):
    t=max(0,min(1,(s-84)/330))
    return x+(open_line[roads.index(x)]-x)*t*t*(3-2*t)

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
for f in sorted(folder.glob('14115-*.b3dm'))+sorted((folder/'lod2').glob('*.b3dm')):
    for pos,ids,faces,uv,lod in decode(f):
        xyz=(pos-origin)@axes.T
        # Flatten terrain for M3, retaining the individual LOD1 heights.
        delta=xyz[:,0]-np.interp(xyz[:,1],corridor[:,1],corridor[:,0])
        keep=(abs(delta)<285)&(xyz[:,1]>-140)&(xyz[:,1]<1220)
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
        bad=np.flatnonzero((hi>-15)&(lo<edge))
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
        tris=xyz[selected]
        normals=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
        normals/=np.maximum(.00001,np.linalg.norm(normals,axis=1))[:,None]
        for tri,n in zip(tris,normals):
            roof=abs(n[2])>.7
            palette=[0xd9d3c8,0xc5c6c2,0xdadad6,0xb4a491,0xa6aeb3]
            rgb=0x697684 if roof else palette[int(tri[0,0]+tri[0,1])%5]
            emit(casters,tri[:,[0,2,1]],shade(rgb,.82+.17*n[0]+.10*n[1]),0 if roof else 1)
tangent=np.gradient(line,axis=0)
tangent/=np.linalg.norm(tangent,axis=1)[:,None]
assert np.isfinite(tangent).all()
def point(x,y,d):
    k=d+50
    i=int(k)
    f=k-i
    a,b=line[i]; e,n=tangent[i]
    return a+f*e+x*n,y,b+f*n-x*e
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
quad(ground,(-800,-.45,-600),(800,-.45,-600),(800,-.45,1700),(-800,-.45,1700),0x798364,2)
def along(x,y,s,w,h,end,col,dx=0,**kwargs):
    beam(lateral(x,s)+dx,y,s,w,h,end,col,ex=lateral(x,end)+dx,**kwargs)

for s in range(-40,1160,4):
    for x in roads:
        along(x,-.295,s,3.48,.29,s+4,0xaca396,kind=2)
        for side in (-.567,.567):
            along(x,-.085,s,.112,.122,s+4,0x80593b,side)
            along(x,-.013,s,.067,.035,s+4,0xe2e2db,side)
    for x,dx in [(roads[0],-3.1),(roads[-1],3.1)]:
        along(x,.26,s,.13,1.41,s+4,0x9b9e9b,dx)
        along(x,1,s,.18,.08,s+4,0xdddcd7,dx)
for s in np.arange(-38,1158,.625):
    for road in roads:
        x=lateral(road,s)
        quad(ground,point(x-1.12,-.143,s),point(x+1.12,-.143,s),point(x+1.12,-.143,s+.22),point(x-1.12,-.143,s+.22),0xaaa69e)
    for r in [-.567,.567]:
        beam(r,-.13,s,.26,.026,s+.21,0x52473d)
for s in range(-30,1130,40):
    left,right=lateral(roads[0],s)-2.7,lateral(roads[-1],s)+2.7
    for x in [left,right,(lateral(roads[4],s)+lateral(roads[5],s))/2]:
        beam(x,3.65,s,.24,8.2,s+.24,0x777e7d)
        beam(x,.05,s-.09,.44,1,s+.34,0xb0afaa)
    for h in [7.2,7.88]:beam((left+right)/2,h,s,right-left,.12,s+.16,0x657073)
    for x,x2 in zip(np.linspace(left,right,37),np.linspace(left,right,37)[1:]):
        a,b=(7.2,7.88) if round((x-left)*36/(right-left))%2 else (7.88,7.2)
        for z in (s,s+.12):
            quad(casters,point(x,a-.05,z),point(x2,b-.05,z),
                 point(x2,b+.05,z),point(x,a+.05,z),0x717a7c)
    if 10<=s<130 or 250<=s<490:
        beam(-2.45,3.6,s,.24,8,s+.24,0x939590)
        beam(-2.45,.05,s-.09,.45,1,s+.34,0xbab9af)
    for x in roads:
        along(x,6.7,s,.08,1,s+.1,0x444645)
        for j in range(4):along(x,6.96+.055*j,s-.02,.17,.03,s+.13,0xe1ddd1)
        for j in range(8):
            z=s+5*j
            wire=lambda t:6.3-.32*math.sin(t*math.pi/8)
            along(x,5.36,z,.025,.025,z+5,0x353839)
            along(x,wire(j),z,.026,.026,z+5,0x343739,ey=wire(j+1))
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
# Left approach joins the running line beyond the island tip.
def turnout(d):
    return lateral(roads[0],d)*(1-ease(d,16,236))
for z in range(16,236,2):
    a,b=turnout(z),turnout(z+2)
    beam(a,-.30,z,3.4,.28,z+2,0xaca396,ex=b,kind=2)
    for side in (-.567,.567):
        beam(a+side,-.058,z,.09,.13,z+2,0x8c796a,ex=b+side)
    if -9<a<-2:
        for j in range(3):
            t=z+j*2/3
            quad(ground,point(a-1.12,-.14,t),point(a+1.12,-.14,t),
                 point(a+1.12,-.14,t+.22),point(a-1.12,-.14,t+.22),0xa9a59b)
beam(17,9,164,66,1.18,171,0xbcc9c6)
for z in (164,170.9):
    beam(17,10.78,z,66,.09,z+.09,0xa9b8b7)
    for x in range(-16,51,2):
        beam(x,10.18,z,.07,1.2,z+.07,0x879493)
for x in (-15,49):
    beam(x,4,165,1.18,9,170,0xaaa9a1)
for z in [120,380,660,850,950,1000]:
    beam(-1.59,.94,z,.07,2.64,z+.08,0x454b52)
    beam(-1.59,2.2,z-.04,.54,.54,z+.11,0xffb32e if z==1000 else 0xf3f0e6)
    beam(-1.59,2.2,z-.06,.31,.31,z-.04,0x28323c)
with out.open('wb') as f:
    f.write(struct.pack('<4sIII',b'M3A2',len(line),len(casters)//16,len(ground)//16))
    f.write(np.column_stack((line,tangent)).astype('<f4').tobytes())
    f.write(casters);f.write(ground)
print('OFUNA',count,len(line),out.stat().st_size)
