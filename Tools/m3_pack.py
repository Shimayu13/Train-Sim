"""Blender 4.4 background conversion, PLATEAU LOD1 + GSI RailCL."""
import sys,json,struct,ctypes as ct, math
from pathlib import Path
m45="--m45" in sys.argv
wire=m45 and "--wire" in sys.argv
if wire: import m46_wire
flyover=wire or m45 and "--flyover" in sys.argv
if flyover: import m46_flyover as jo_bridge
kasama=flyover or m45 and "--kasama" in sys.argv
if kasama: import m46_kasama as field
branch_detail=kasama or m45 and "--branch-detail" in sys.argv
structure=branch_detail or m45 and "--structure" in sys.argv
if structure: import m46_structure as framing
a3=structure or (m45 and "--a3" in sys.argv)
if a3: import m46_totsuka as totsuka
entry_a2=a3 or (m45 and "--a2-entry" in sys.argv)
if entry_a2: import m46_entry
ring_a2=entry_a2 or (m45 and "--a2-ring" in sys.argv)
bridges_a2=ring_a2 or (m45 and "--a2-bridges" in sys.argv)
a2=bridges_a2 or (m45 and "--a2" in sys.argv)
if bridges_a2: import m46_bridges
m4=m45 or "--m4" in sys.argv
compare=m4 or any(x in sys.argv for x in ("--o-base","--o-update"))
corrected=m4 or "--o-update" in sys.argv
if not compare:import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
import m4_stations as station
from m3_rail import read
from m3_landscape import wall_uv,verge
folder=Path('Local/M3')
out=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/Ofuna.m3pack')
if '--track-only' in sys.argv or '--overhead-only' in sys.argv:
    out=folder/('Overhead' if '--overhead-only' in sys.argv else 'Track')/'Ofuna.m3pack'
    out.parent.mkdir(exist_ok=True)
if '--landscape-only' in sys.argv:
    out=folder/'Landscape'/'Ofuna.m3pack'
    out.parent.mkdir(exist_ok=True)
if compare:
    out=folder/'Comparison'/('base.m3pack' if not corrected else 'revised.m3pack')
    out.parent.mkdir(exist_ok=True)
    if m4:
        out=(Path('Local/M45') if m45 else folder/'M4')/'stations.m3pack'
        if m45 and ('--a1-base' in sys.argv or '--a1' in sys.argv):
            out=Path('Local/M46/A1')/('before.m3pack' if '--a1-base' in sys.argv else 'after.m3pack')
        if a2:
            out=Path("Local/M46/A2/after.m3pack")
        if bridges_a2:
            out=Path("Local/M46/A2Bridges/after.m3pack")
        if ring_a2:
            out=Path("Local/M46/A2Ring/after.m3pack")
        if entry_a2:
            out=Path("Local/M46/A2Entry/after.m3pack")
        if a3:
            out=Path("Local/M46/A3/after.m3pack")
        if structure: out=Path("Local/M46/Approach/after.m3pack")
        if branch_detail: out=Path("Local/M46/Branch/after.m3pack")
        if kasama: out=Path("Local/M46/Kasama/after.m3pack")
        if flyover: out=Path("Local/M46/Flyover/after.m3pack")
        if wire: out=Path("Local/M46/Wire/after.m3pack")
        out.parent.mkdir(exist_ok=True)
else:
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
reference+=(filtered-reference)*(ease(stations,-120,180)*(1-ease(stations,5500,5610)))[:,None]
direction=np.gradient(reference,axis=0)
direction/=np.linalg.norm(direction,axis=1)[:,None]
shift=15.6-5.4*ease(stations,80,550)-6.1*ease(stations,620,1180)
path=reference+shift[:,None]*direction[:,::-1]*[1,-1]
length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
length-=length[300]
corridor=np.column_stack([np.interp(stations,length,a) for a in path.T])
# Preserve a unit tangent beyond the final map sample for the scenery tail.
corridor+=np.maximum(stations-length[-1],0)[:,None]*direction[-1]
assert np.allclose(np.linalg.norm(np.diff(corridor[250:5801],axis=0),axis=1),1,atol=.002)

from m3_alignment import JO_HEIGHT, alignment, active, ends, freight, negishi, roads, sample, up, yard, totsuka_crossings, platform_gap
from m3_osm import correct,smooth
osm=correct(corridor)
if m4:
    from m3_osm import survey
    station.straighten(corridor[250:])
    osm=station.taper(survey(corridor[250:]))
    print("Platforms",[(a,b,w[a+50]) for a,b,w in osm['islands']])
offsets,lift,profile=alignment(corridor[250:],stations=m4,refine_approach=structure,compact=wire)
def lateral(x,s):
    return sample(offsets[x],s)
def elevation(x,s):
    return sample(lift,s) if x==up else 0

from m3_land import Land
line=corridor[250:]
land=Land(folder,line,profile)
# Dilate the formation over a building-length neighbourhood.
right_edge=np.array([offsets[active(i-50)[-1]][i] for i in range(len(line))])
right_edge=np.maximum.reduce([np.pad(right_edge,25,mode='edge')[i:i+len(line)] for i in range(51)])+5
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
for f in [] if compare else sorted((folder/'north').glob('*.b3dm'))+sorted(folder.glob('14115-*.b3dm'))+sorted((folder/'lod2').glob('*.b3dm')):
    for pos,ids,faces,uv,lod in decode(f):
        xyz=(pos-origin)@axes.T
        north=xyz[:,1]
        distance=np.interp(north,corridor[:,1],stations)
        for _ in range(3):
            idx=np.rint(distance+50).astype(int).clip(1,len(line)-2)
            axis=(line[idx+1]-line[idx-1])*.5
            local=xyz[:,:2]-line[idx]
            distance=idx-50+(local*axis).sum(axis=1)
        delta=local[:,0]*axis[:,1]-local[:,1]*axis[:,0]
        keep=(abs(delta)<285)&(xyz[:,1]>-140)&(xyz[:,1]<5800)
        keep &= (lod[ids]==(2 if uv is not None else 1))
        batches=np.unique(ids[keep])
        # A station roof can span the entire corridor without a vertex inside it.
        lo=np.full(len(lod),np.inf)
        hi=np.full(len(lod),-np.inf)
        np.minimum.at(lo,ids,delta)
        np.maximum.at(hi,ids,delta)
        edge=np.full(len(lod),-np.inf)
        np.maximum.at(edge,ids,right_edge[idx])
        bad=np.flatnonzero((hi>-27)&(lo<edge))
        on_water=(north<4600)&(xyz[:,0]>np.interp(north,land.n,land.left)-15)&(xyz[:,0]<np.interp(north,land.n,land.right)+6)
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
        floor=np.full_like(base,np.inf)
        np.minimum.at(floor,ids,land.surface(xyz[:,0],north))
        xyz[:,2]+=floor[ids]-base[ids]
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
        # Use the existing photo tile only on taller apartment-scale blocks near Totsuka.
        residential=np.unique(ids[used & (distance>3950)&(distance<4900)&(delta<145)&(height[ids]>24)])
        blocks=np.union1d(blocks,residential)
        print('BALCONIES',f.stem,blocks)
        tris=xyz[selected]
        normals=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
        normals/=np.maximum(.00001,np.linalg.norm(normals,axis=1))[:,None]
        heights=np.zeros_like(base)
        np.maximum.at(heights,ids,xyz[:,2]-floor[ids])
        building_ids=ids[selected[:,0]]
        tiles,styles=wall_uv(tris,normals,building_ids,floor,heights)
        # Narrow paved strips follow the lower edges of nearby building walls.
        for tri,n,building,tile,style in zip(tris,normals,building_ids,tiles,styles):
            coords=tri[:,[0,2,1]]
            if abs(n[2])>.7:
                rgb=(0x646469,0x655448,0x536374,0x7b7871)[int(building)%4]
                emit(casters,coords,shade(rgb,.92+.06*n[0]),27)
                continue
            if building in blocks:
                emit(casters,coords,0xcecac4,7)
            else:
                for (x,y,z),uvcode in zip(coords,tile):
                    casters.extend(vertex.pack(x,y,z,int(uvcode)|(int(style)<<24)))
            if min(abs(lo[building]),abs(hi[building]))<95:
                edge=coords[abs(coords[:,1]-floor[building])<.045]
                if len(edge)==2:
                    a,b=edge+[0,.028,0]
                    offset=np.array([n[0],0,n[1]])*1.35
                    emit(ground,[a-offset,b-offset,b+offset,a-offset,b+offset,a+offset],0x99968d,11)
tangent=np.gradient(line,axis=0)
tangent/=np.linalg.norm(tangent,axis=1)[:,None]
assert np.isfinite(tangent).all()
def point(x,y,d):
    if d < -50:
        a,b=line[0]; e,n=tangent[0]
        return a+(d+50)*e+x*n,y+profile[0,0],b+(d+50)*n-x*e
    k=d+50
    i=int(k)
    f=k-i
    a,b=line[i]; e,n=tangent[i]
    return a+f*e+x*n,y+sample(profile[:,0],d),b+f*n-x*e
def quad(dst,a,b,c,d,col,kind=0):
    emit(dst,(a,b,c,a,c,d),col,kind)
columns=[]
def beam(x,y,s,w,h,end,col,ex=None,ey=None,kind=0,ew=None):
    if h>2 and w<3 and 0<end-s<=6: columns.append((x,y,s,w,h,end))
    dst=casters if y>1.9 else ground
    def rect(cx,cy,z,w):
        return [point(cx+dx*w/2,cy+dy*h/2,z) for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    a=rect(x,y,s,w);b=rect(x if ex is None else ex,y if ey is None else ey,end,w if ew is None else ew)
    for i,k in enumerate([.55,.83,1,.70]):
        j=(i+1)%4
        quad(dst,a[i],a[j],b[j],b[i],shade(col,k),kind)
    if end-s<2 or ew is not None:
        quad(dst,*a,shade(col,.86),kind)
        quad(dst,*b,shade(col,.86),kind)
# Oblique Kashio crossing beneath the south end of the two islands (photo 10).
def bank(x,d,h):
    return point(x,h-3.68,5064+.39*x+d)
if ring_a2:
    import m46_ring
    m46_ring.terrain(land,quad,emit,ground)
else:
    land.draw(lambda *args:quad(ground,*args))
for z in range(5400,6100,100):
    quad(ground,(-900,-.45,z),(1200,-.45,z),(1200,-.45,z+100),(-900,-.45,z+100),0x797f60,2)
for x in range(-120,120,4):
    quad(ground,bank(x,-14,-4),bank(x+4,-14,-4),bank(x+4,14,-4),bank(x,14,-4),0x355255,26)
    for sign in (-1,1):
        def rim(a):
            return (bank(a,sign*21,0)[0],-.45,5000+sign*400)
        quad(ground,rim(x),rim(x+4),bank(x+4,sign*21,-.45),bank(x,sign*21,-.45),0x797f60,2)
        quad(ground,bank(x,sign*21,-.45),bank(x+4,sign*21,-.45),
             bank(x+4,sign*14,-4),bank(x,sign*14,-4),0x60754a,2)
for x,border in [(-120,-900),(120,1200)]:
    for sign in (-1,1):
        a=(bank(x,sign*21,0)[0],-.45,5000+sign*400)
        b=bank(x,sign*21,-.45)
        quad(ground,a,b,(border,-.45,b[2]),(border,-.45,a[2]),0x797f60,2)
    a,b=bank(x,-21,-.45),bank(x,21,-.45)
    quad(ground,a,b,(border,-.45,b[2]),(border,-.45,a[2]),0x797f60,2)
# Separate bridge decks follow the station fan rather than fixed offsets.
for road in (*freight,up,0,roads[2],roads[7]):
    z=5064+.39*lateral(road,5064)
    if entry_a2: m46_entry.river(beam,lateral,road,z)
    for a in np.arange(z-24,z+24,4):
        x,x2=lateral(road,a),lateral(road,a+4)
        beam(x,-.88,a,4,1.14,a+4,0x77828b,ex=x2)
        for sign in (-1,1):
            beam(x+sign*1.88,-.22,a,.18,1.35,a+4,0x5596ba,ex=x2+sign*1.88)
    for t in [z-20,z+20]:
        beam(lateral(road,t),-3.94,t,4,6.88,t+1,0x878784)

import rail_detail as detail
import station_detail

def along(x,y,s,w,h,end,col,dx=0,**kwargs):
    def z(t):
        return elevation(x,t)+(dx*sample(profile[:,2],t) if x==0 else 0)
    ey=kwargs.pop('ey',y)
    beam(lateral(x,s)+dx,y+z(s),s,w,h,end,col,ex=lateral(x,end)+dx,ey=ey+z(end),**kwargs)

def boundary(t):
    return outer(t)-6.2*(1-ease(t,-8,116))

def outer(t):
    return lateral(freight[0],t)

def inner(t):
    return lateral(freight[1],t)

# Independent grade-separated freight connector. Do not treat XY crossings as points.
link_offset=smooth(osm['link']-osm['main'],145)
def connector(t):
    centre=(outer(t)+inner(t))*.5
    return centre+(sample(link_offset,t)-centre)*ease(t,445,565)

def branch(t):
    return inner(t)+(connector(t)-inner(t))*ease(t,322,378)

def feeder(t):
    return outer(t)+(connector(t)-outer(t))*ease(t,322,378)

from m3_track import Track
track=Track(point,lambda a,b,c,d,color,kind:quad(ground,a,b,c,d,color,kind))
def bed_path(road):
    def section(t):
        return lateral(road,t),elevation(road,t),sample(profile[:,2],t) if road==0 else 0.
    return section

import m3_comparison as correction
def support(deck,height,s):
    below=[lateral(r,t) for t in (s-1,s,s+1) for r in active(t)
           if not (s>1400 and r==up)]
    if flyover and s>1400:
        return jo_bridge.frame(beam,point,quad,emit,casters,deck,height,s,below)
    correction.portal(beam,deck,height,s,below,kasama)

if a3:
    seam=bytearray()
for s in range(-40,5680,4):
    # Continuous weathered ballast across the formation below individual beds.
    def shoulder(t):
        return boundary(t)-2.5,lateral(active(s)[-1],t)+2.5
    l,r=shoulder(s)
    l2,r2=shoulder(s+4)
    if branch_detail and 1160<=s<1320:
        # Keep a separate ballast shoulder on each formation as they fan out.
        def fork(t):
            a=lateral(roads[7],t)+2.5
            b=max(a,lateral(negishi[0],t)-2.5)
            return a,a+(b-a)*ease(t,1160,1188)
        a,b=fork(s)
        c,d=fork(s+4)
        for u,v,U,V in ((l,a,l2,c),(b,r,d,r2)):
            quad(ground,point(u,-.32,s),point(v,-.32,s),point(V,-.32,s+4),
                 point(U,-.32,s+4),0x817766,10)
        if d>c:
            for u,v,sign in ((a,c,1),(b,d,-1)):
                quad(ground,point(u,-.32,s),point(v,-.32,s+4),
                     point(v+sign*min(1.6,(d-c)/2),-.72,s+4),
                     point(u+sign*min(1.6,(b-a)/2),-.72,s),0x706e55,2)
            quad(ground,point(a,-.73,s),point(b,-.73,s),point(d,-.73,s+4),
                 point(c,-.73,s+4),0x777a50,2)
        if s>=1188:
            for u,v in ((a,c),(b,d)):
                beam(u,.12,s,.1,.91,s+.12,0x646f72)
                for y in (.22,.54):
                    beam(u,y,s,.046,.05,s+4,0x8f9896,ex=v)
    else:
        quad(ground,point(l,-.32,s),point(r,-.32,s),point(r2,-.32,s+4),
             point(l2,-.32,s+4),0x796958 if s<680 else 0x817766,10)
    # Close the raised formation to the surrounding flat terrain.
    for edge,edge2,dx in [(l,l2,-1.6),(r,r2,1.6)]:
        toe=list(point(edge+dx,0,s))
        toe2=list(point(edge2+dx,0,s+4))
        toe[1]-=.65
        toe2[1]-=.65
        quad(ground,point(edge,-.32,s),point(edge2,-.32,s+4),toe2,toe,0x667247,2)
    if corrected and s in (1880,1912,1944,1976,2008,2040):
        support(lateral(up,s),elevation(up,s),s)
    if not corrected and 1880<=s<=2050 and s%32==0:
        # Straddle the two Tokaido roads and clear the lower overhead portals.
        left,right=outer(s)-4.5,lateral(roads[7],s)+4.5
        for cx in (left,right):
            beam(cx,3.95,s,1.1,8.7,s+1.25,0x99998f)
        beam((left+right)/2,8.49,s,right-left+1.1,.58,s+1.25,0x77828b)
    for x in active(s):
        if flyover and x==up and 1412<=s<2480:
            jo_bridge.deck(beam,lambda t:lateral(up,t),lambda t:elevation(up,t),s)
        elif x==up and 1412<=s<2480:
            along(x,-.77,s,4.15,.92,s+4,0x818789)
            for side in (-1,1):
                along(x,.09,s,.16,1.48,s+4,0x657e8b,2*side)
            h=elevation(x,s)
            if bridges_a2 and h>1.4:
                m46_bridges.trim(beam,lateral(x,s),h,s,lateral(x,s+4),elevation(x,s+4))
            if s%24==0 and h>1.4 and not 1880<s<2050:
                if branch_detail: m46_bridges.pier(beam,lateral(x,s),s,h-1.23)
                else: beam(lateral(x,s),(h-1.6)/2,s,1.7,h-.8,s+1.5,0x92928b)
        path=bed_path(x)
        start_bytes=len(ground)
        road_mesh=m46_bridges.normal_track(track,path) if branch_detail and x in negishi and s>=1100 else track
        road_mesh.bed(path,s,s+4)
        if a3 and x in (roads[2],roads[7]) and 5320<=s<5348:
            seam.extend(ground[start_bytes:])
        for t in (s,s+2):
            start_bytes=len(ground)
            road_mesh.rails(path,t,t+2)
            if a3 and x in (roads[2],roads[7]) and 5320<=t<5350:
                seam.extend(ground[start_bytes:])
    for y,w,h,color in [(.26,.13,1.41,0x9b9e9b),(1,.18,.08,0xdddcd7)]:
        beam(boundary(s)-3.1,y,s,w,h,s+4,color,ex=boundary(s+4)-3.1)
        along(active(s)[-1],y,s,w,h,s+4,color,3.1)
for s in np.arange(-38,5678,.625):
    for road in active(s):
        start_bytes=len(ground)
        path=bed_path(road)
        if branch_detail and road in negishi and s>=1100:
            m46_bridges.normal_track(track,path).sleeper(path,s)
        else: track.sleeper(path,s)
        if a3 and road in (roads[2],roads[7]) and 5320<=s<5349.8:
            seam.extend(ground[start_bytes:])
if a3:
    (out.parent/'seam.bin').write_bytes(seam)
from m3_catenary import supports,limit,contact
from m3_overhead import Overhead, STEEL, COPPER
overhead=(m46_wire.Supports if wire else Overhead)(point,lambda *args:quad(casters,*args),beam,columns)
def joint(r,s,index):
    return lateral(r,s)+contact(index,r,s),5.36+elevation(r,s),s

def wire_span(r,s,b,index):
    # Interpolate both cables in world space. Hangers share their endpoints.
    start=point(*joint(r,s,index))
    end=point(*joint(r,b,index+1))
    a=np.array(start)
    delta=np.array(end)-a
    def cable(p,q,w):
        x=np.array([w,0.,0.])
        y=np.array([0.,w,0.])
        quad(casters,p-x,p+x,q+x,q-x,0x393530,COPPER)
        quad(casters,p-y,p+y,q+y,q-y,0x393530,COPPER)
    cable(a,a+delta,.011)
    prev=a+[0,.94,0]
    steps=max(2,math.ceil((b-s)/5))
    for j in range(1,steps+1):
        u=j/steps
        p=a+u*delta
        q=p+[0,.94-4*u*(1-u)*.32*((b-s)/40)**2,0]
        cable(prev,q,.010)
        if j<steps:
            quad(casters,p-[.006,0,0],p+[.006,0,0],q+[.006,0,0],q-[.006,0,0],0x484842,STEEL)
        prev=q

# Retain the original contact stations and stagger on the gentler ramps.
span_lift=lift*10/JO_HEIGHT if wire else lift
poles=supports(line,offsets,profile,span_lift,corrected)
print('CHECK overhead spans',len(poles)-1,min(np.diff(poles)),max(np.diff(poles)))
for index,(s,b) in enumerate(zip(poles,poles[1:])):
    left,right=boundary(s)-2.7,lateral(active(s)[-1],s)+2.7
    under_station=5190<=s<=5248
    hung=wire and (1112<=s<=1224 or 1872<=s<=2084)
    if hung:
        if s<1300:
            # The Negishi pair has already left the formation at the north end.
            edge=lateral(roads[7],s)+2.64 if s>=1190 else right
            overhead.below(s,left,edge,branch(s),m46_wire.LINK_HEIGHT,1.26)
            if s>=1190:
                near=lateral(negishi[0],s)-2.85
                for x in (near,right): overhead.mast(x,s)
                overhead.portal(near,right,s)
        else:
            overhead.below(s,left,right,lateral(up,s),elevation(up,s),1.23)
    elif wire and (480<=s<1112 or 1410<=s<2480):
        overhead.split(s,left,right,branch(s) if s<1112 else lateral(up,s))
    elif not under_station and not (structure and framing.supports(
            overhead,s,left,right,[lateral(r,s) for r in active(s)])):
        for x in [left,right]:
            if kasama and s in (732,820,1112,1150,1224,1256,1312):
                field.lattice(overhead,x,s,-.4,8.6)
            else: overhead.mast(x,s)
        # Leave a gap above climbing decks until the soffit clears the truss.
        if corrected and 1190<=s<1320:
            # Independent supports after the pair starts to fan out.
            if branch_detail:
                gap=lateral(roads[7],s)+2.64
                outer_pair=lateral(negishi[0],s)-2.85
                assert outer_pair>gap
                overhead.mast(outer_pair,s)
            else: gap=(lateral(roads[7],s)+lateral(negishi[0],s))/2
            overhead.mast(gap,s)
            overhead.portal(left,gap,s)
            overhead.portal(outer_pair if branch_detail else gap,right,s)
        elif 480<=s<=850 or (1410<=s<2480 and elevation(up,s)<9.4):
            cx=branch(s) if s<900 else lateral(up,s)
            for x in (cx-2.35,cx+2.35):
                overhead.mast(x,s,r=.094)
            for l,r in ((left,cx-2.35),(cx+2.35,right)):
                overhead.portal(l,r,s)
        else:
            overhead.portal(left,right,s)
    if 1410<=s<2480:
        if kasama:
            pole=lateral(up,s)-1.9
            if 1858<=s<=2040: field.lattice(overhead,pole,s,elevation(up,s),6.7)
            else: overhead.mast(pole,s,elevation(up,s),6.7,.11)
            field.arm(overhead,pole,elevation(up,s),s,joint(up,s,index)[0])
        else: overhead.mast(lateral(up,s)-1.9,s,elevation(up,s),6.7,.11)
        if flyover:
            along(up,6.38,s,2.38,.086,s+.10,0x727f83,-.85)
            along(up,.92,s,.24,.19,s+.30,0xc7c9bd,-1.9)
            along(up,1.38,s,.25,.11,s+.30,0x586467,-1.9)
        else:
            along(up,6.38,s,2.2,.14,s+.18,0x777e7d,-.95)
    for r in active(s):
        if r==yard and not entry_a2:continue
        top=6.38 if r==up and 1410<=s<2480 else (7.4 if under_station else 7.2)
        if hung and not (s>=1872 and r==up) and not (1190<=s<=1224 and r in negishi): top=6.71
        overhead.suspension(*joint(r,s,index),1 if index%2 else -1,top+elevation(r,s))
        if top==7.2 and ((kasama and 480<=s<=1386) or (flyover and 1410<=s<2480 and r!=up)):
            field.drop(overhead,joint(r,s,index)[0],s,1 if index%2 else -1)
        wire_span(r,s,min(b,4888 if r==yard else limit(r)),index)
if entry_a2:
    first=next(i for i,s in enumerate(poles) if yard in active(s))
    wire_span(yard,4580,poles[first],first-1)
    # A mast cap fans to a single vertex. Emit one triangle per segment.
    def terminal_face(a,b,c,d,col,kind):
        if c==d:
            emit(casters,(a,b,c),col,kind)
        else:
            quad(casters,a,b,c,d,col,kind)
    terminal=Overhead(point,terminal_face,beam,columns)
    last=next(i for i,p in enumerate(poles) if p>4888)
    for t,index in ((4580,first-1),(4888,last)):
        x=lateral(yard,t)
        terminal.mast(x+2.55,t,-.4,7.18,.11)
        beam(x+1.26,6.4,t,2.76,.11,t+.13,0x717c7b)
        terminal.suspension(*joint(yard,t,index),1,6.4)
    m46_entry.stairs(beam)
    m46_entry.verge(beam,lateral,lambda t:active(t)[-1],poles)

# PLATEAU data58 batches 387, 373, 17, 440. Open-sided roof replacements.
def island(index,left,right):
    start,end,widths=osm['islands'][index]
    start=max(start,-40)
    def section(t):
        a,b=lateral(left,t)+platform_gap,lateral(right,t)-platform_gap
        # Keep clearance constant; absorb small survey corrections in the slab.
        assert b-a>4 and abs(b-a-sample(widths,t))<.75,(index,t,b-a,sample(widths,t))
        return (a+b)/2,b-a
    cuts=set(range(start,end,2))|{end}
    wells=totsuka.UP_WELLS if a3 and index==5 else station.wells
    if a3 and index>=5:
        t=totsuka.LIFTS[index]
        cuts.update((5172,5190,t-.5,t+3))
    if m4 and index>=5:
        for a,b,_ in wells: cuts.update((a,b))
    for s,finish in zip(sorted(cuts),sorted(cuts)[1:]):
        well=next(((a,b) for a,b,_ in wells if a<=s<b),None) if m4 and index>=5 else None
        x,w=section(s)
        x2,w2=section(finish)
        def slab(y,h,color,margin=0):
            if well and y<2:
                mid=section(sum(well)/2)[0]
                for side in (-1,1):
                    def half(c,width):
                        inner=mid+side*1.3
                        outer=c+side*(width+margin)/2
                        return (outer+inner)/2,abs(outer-inner)
                    c,l=half(x,w)
                    e,r=half(x2,w2)
                    beam(c,y,s,l,h,finish,color,ex=e,ew=r)
                return
            beam(x,y,s,w+margin,h,finish,color,ex=x2,ew=w2+margin,kind=11 if y==.33 else 0)
        def stripe(side,inset,y,sw,h,col,kind=0):
            beam(x+side*(w/2-inset),y,s,sw,h,finish,col,
                 ex=x2+side*(w2/2-inset),kind=kind)
        if corrected:
            if structure:
                framing.deck(beam,section,s,finish,not well and (s-start)%4==0)
                if well: slab(.20,1.26,0x655f56,-1.35)
            else: slab(.20,1.26,0x655f56,-.46)
            slab(.96,.26,0xaca9a3 if index<5 else 0x96918a)
            if not structure and (s-start)%4==0:
                for side in (-1,1):
                    beam(x+side*(w/2-.17),.26,s,.24,1.14,s+.32,0x827e75,kind=11)
        else:slab(.33,1.52,0xaca9a3 if index<5 else 0x96918a)
        for side in (-1,1):
            stripe(side,.12,1.11,.22,.04,0xe6e2db)
            stripe(side,.57,1.11,.36,.045,0xe6ad24)
            stripe(side,.788,1.123,.04,.035,0xf0b32a)
            # Normalised UV in the red and green channels. Six panels per 2 m.
            def paving(u,d):
                cx,width=section(d)
                return point(cx+side*(width/2-.39-u*.36),1.134,d)
            for u,d in ((0,s),(1,s),(1,finish),(0,s),(1,finish),(0,finish)):
                emit(ground,[paving(u,d)],(u*255<<16)|(round((d-s)*127.5)<<8),12)
        if not well and s%4==start%4:
            beam(x,1.092,s,w-1.76,.004,s+.014,0x655f57)
        if m4 or (index<5 and s<end-12) or (index>=5 and start+4<=s<end-16):
            y=4.78 if index<5 else 5.04
            opening=index>=5 and (5172<=s<=5191 or 5204<=s<=5209 or (not m4 and 5246<=s<=5265))
            if index>=5:
                if a3: opening=totsuka.opening(index,s)
                station_detail.canopy(beam,point,quad,casters,section,s,finish,opening)
            else:
                slab(y,.18,0xc1c6c1,.2)
            for side in (-1,1):
                if index<5:
                    stripe(side,0,y-.05,.14,.26,0x487a71)
                elif structure:
                    a,b=w/2-1.12,w2/2-1.12
                    if not opening or min(a,b)>1.55:
                        beam(x+side*a,4.71+.115*a,s,.14,.055,finish,0x606869,
                             ex=x2+side*b,ey=4.71+.115*b)
                        if (s-start)%4==0:
                            beam(x+side*a,4.67+.115*a,s,.12,.03,finish,0xfffbe1,
                                 ex=x2+side*b,ey=4.67+.115*b,kind=3)
                    continue
                elif not opening:
                    stripe(side,1.35,y-.08,.033,.37,0x797872)
                if not opening:
                    stripe(side,1.35,y-.19,.185,.115,0x747877)
                    if (s-start)%4==0:
                        stripe(side,1.35,y-.258,.13,.03,0xfffbe1,3)
                    stripe(side,.65,y-.16,.069,.074,0x777e80)
                    stripe(side,.77,y-.16,.047,.058,0x505759)
            if a3 and index>=5 and any(t-.4<s<t+1.3 for t in (5192,5198 if index==5 else 5210,5228,5240)):continue
            if well or opening or (index>=5 and 5092<=s<=5102):
                continue
            if (s-start)%8==0:
                if structure: framing.frame(overhead,x,w,s,index<5)
                if not structure or index<5: beam(x,y-.21,s,w,.24,s+.17,0x677476)
                for dx in ([-1.3,1.3] if index<5 else [0]):
                    beam(x+dx,(y+.9)/2,s,.36,y-1.25,s+.36,0xe7e6db)
                    if index<5:
                        beam(x+dx,3.34,s-.03,.39,.37,s+.39,0x35856e)
                    else:
                        beam(x,2.96,s-.04,.39,.46,s+.39,0xf2eee5)
                        for h in (2.79,2.95,3.11):
                            quad(casters,point(x-.19,h-.046,s-.05),point(x+.19,h+.058,s-.05),
                                 point(x+.19,h+.136,s-.05),point(x-.19,h+.032,s-.05),0xc54f48)
                    if (s-start)%32==0:
                        beam(x+dx,2.38,s-.11,.26,.42,s-.03,0xfac242)
                        beam(x+dx,2.38,s-.16,.15,.15,s-.11,0xc02c21)
                        beam(x+dx,2.67,s-.09,.22,.092,s-.03,0xdd4332,kind=9)
                if structure: continue
                for side in (-1,1):
                    beam(x+side*w*.31,y-.395,s,.065,.081,s+1.25,0x606669,ey=y-.14)
    if index>=5:
        for t in (start+.23,end-.28):
            station_detail.end_rail(beam,section,t)
        station_detail.decorate(beam,point,quad,casters,section,'戸 塚','Totsuka',
                                [5083,5155,5283,5323],5108 if index==5 else None,5093,up_island=index==5)
    elif index<4:
        station_detail.decorate(beam,point,quad,casters,section,'大 船','Ofuna',
                                [-13],3 if index==0 else None,None)
    if corrected and index<5:station_detail.end_rail(beam,section,end-.27)
    detail.platform(beam,section,start,end,(index*2+1,index*2+2) if index<5 else
                    ((1,2) if index==5 else (3,4)),[(5091,5102),(5171,5268)])
    return section

south=[island(i,*(roads+negishi)[2*i:2*i+2]) for i in range(5)]
if corrected:
    correction.ofuna(beam,track,offsets,roads,negishi,south,m4,structure=overhead if structure else None,a1=a2 or (m45 and "--a1" in sys.argv))
    correction.woods(land,point,vertex,ground,casters,ring_a2)
# Estimated switchwork, fixed route. Extra timbers only in the gap between roads.
def link(path,start,end,parent,wired=True):
    for z in range(start,end,2):
        a,b=path(z),path(z+2)
        section=lambda t:(path(t),0.,0.)
        if abs(a-parent(z))>2:
            track.bed(section,z,z+2)
        track.rails(section,z,z+2)
        if abs(a-parent(z))>1:
            for j in range(3):
                track.sleeper(section,z+j*2/3)
        if a2 and wired and end<=480:
            beam(a,6.25,z,.018,.018,z+2,0x464443,ex=b)
            if (z-start)%6==0:
                beam(a,5.805,z,.014,.89,z+.014,0x565354)
        if wired: beam(a,5.36,z,.025,.025,z+2,0x373736,ex=b)

assert branch(322)==inner(322) and feeder(322)==outer(322)
assert abs(feeder(378)-branch(378))<1e-6
for t in range(480,1101):
    assert min(inner(t)-branch(t),branch(t)-outer(t))>4.7,t
link(branch,322,480,inner)
link(feeder,322,378,lambda t:outer(t) if t<350 else branch(t))
def west_siding(t): return outer(t)-6.2*(1-ease(t,-8,116))
link(west_siding,-8,116,outer,wired=False)
def switch(path,stock,start,end):
    gap=lambda t:path(t)-stock(t)
    frog=min(range(start,end+1),key=lambda t:abs(abs(gap(t))-1.134))
    sign=1 if gap(frog)>0 else -1
    for z in range(frog-4,frog+4):
        for x,dx in [(stock,-.44*sign),(path,.44*sign)]:
            beam(x(z)+dx,-.054,z,.055,.102,z+1,0x998679,ex=x(z+1)+dx,kind=16)
    blade=min(range(start,end+1),key=lambda t:abs(abs(gap(t))-.14))
    # Tapered point blade against the stock rail.
    print("SWITCH",start,end,blade,frog)
    toward=1 if frog>blade else -1
    tip=blade-toward*5
    for j in range(10):
        a=tip+j*toward
        b=a+toward
        side=sign*.567
        if (a2 and end<=400) or (entry_a2 and 4772<=start<=5024):
            beam(stock(a)+side-sign*.009*j,-.026,a,.012+.005*j,.05,b,
                 0xb7b5ae,ex=stock(b)+side-sign*.009*(j+1),ew=.012+.005*(j+1),kind=15)
            if j in (1,4,7):
                beam(stock(a)+side,-.132,a,.38,.035,a+.16,0x564d44)
            continue
        beam(stock(a)+side-sign*.009*j,-.023,a,.012+.005*j,.054,b,
             0xb7b5ae,ex=stock(b)+side-sign*.009*(j+1),kind=15)
    x=stock(blade)-sign*1.46
    detail.machine(beam,x,blade,sign)
switch(lambda t:lateral(roads[0],t),lambda t:0,84,164)
switch(lambda t:lateral(roads[3],t),lambda t:lateral(roads[2],t),90,164)
switch(branch,inner,322,354)
switch(feeder,outer,322,350)
switch(feeder,branch,350,378)
switch(west_siding,outer,30,116)

def diagonal(a,b,start,end):
    mid=(start+end)//2
    def path(t): return a(t)+(b(t)-a(t))*ease(t,start,end)
    link(path,start,end,lambda t:a(t) if t<mid else b(t))
    switch(path,a,start,mid)
    switch(path,b,mid,end)

def road_path(r): return lambda t:lateral(r,t)
nine,ten=map(road_path,negishi)
diagonal(nine,ten,26,94)
diagonal(ten,nine,142,194)
diagonal(road_path(roads[2]),road_path(roads[1]),4976,5024)

def scissors(left,right,start,end):
    mid=(start+end)//2
    def path(t):
        return left(t)+(right(t)-left(t))*ease(t,start,end)
    def reverse(t):
        return left(t)+right(t)-path(t)
    assert abs(path(mid)-reverse(mid))<1e-6
    for route,a,b in [(path,left,right),(reverse,right,left)]:
        link(route,start,end,lambda t:a(t) if t<mid else b(t))
        switch(route,a,start,mid)
        switch(route,b,mid,end)
        for side in (-.43,.43):
            for z in range(mid-12,mid+12):
                beam(route(z)+side,-.052,z,.058,.10,z+1,0x786754,ex=route(z+1)+side)
    for z in np.arange(mid-13,mid+13,.65):
        beam((left(z)+right(z))/2,-.19,z,right(z)-left(z)+2.4,.095,z+.24,0x837970)
scissors(road_path(roads[5]),road_path(roads[6]),140,184)
for left,right,start,end in totsuka_crossings:
    scissors(lambda t:lateral(left,t),lambda t:lateral(right,t),start,end)

# East-side maintenance siding. Its sole lead turns back towards the down road.
def siding(t): return lateral(yard,t)
def down(t): return lateral(roads[7],t)
def lead(t): return siding(t)+(down(t)-siding(t))*ease(t,4772,4826)
link(lead,4772,4826,lambda t:siding(t) if t<4799 else down(t),wired=False)
switch(lead,siding,4772,4799)
switch(lead,down,4799,4826)
for t in (4580,4887):
    for dx in (-.57,.57):
        beam(siding(t)+dx,.37,t,.14,.95,t+.55,0x655c4e)
    beam(siding(t),.79,t,1.85,.23,t+.21,0xdbbb59)
for i,j in [(5,4),(6,7)]:
    switch(road_path(roads[i]),road_path(roads[j]),184,ends[roads[i]])

# Cable ducts and louvred relay boxes, outside the nearest rail.
from m3_wayside import signals,ats_sites
detail.service_strip(beam,point,emit,ground,boundary,120,4952,
                     [h.metre for h in signals]+list(poles))
if m45:
    # Match the in-cab beacon distances on each driving path.
    for road,sites in [(0,[39,340,1030,1575,2760,3790,4510,4975,5157,5375]),
                       (up,[93,607,1030,1575,2760,3790,4510,4975,5375])]:
        for t in sorted({s-d for s in sites for d in (900,600,180,30) if s>d}):
            detail.transponder(along,road,t)
    detail.transponder(along,0,4750)
else:
    for t in ats_sites:
        detail.transponder(along,0,t)
for z in range(90,4940,160):
    x=lateral(active(z)[-1],z)+2.2
    beam(x,-.19,z,1,.52,z+1,0x83827a)
    beam(x,.76,z+.1,.84,1.42,z+.9,0xcaccc2)
    beam(x,1.5,z+.04,.95,.08,z+.96,0x808983)
    for j in range(5):
        beam(x,1.06+j*.06,z+.08,.52,.023,z+.11,0x535955)
beam(7,9,232,78,1.18,237,0xbcc9c6)
for z in (232,236.9):
    beam(7,10.78,z,78,.09,z+.09,0xa9b8b7)
    for x in range(-32,47,2):
        beam(x,10.18,z,.07,1.2,z+.07,0x879493)
for x in (-31,45):
    beam(x,4,233,1.18,9,236,0xaaa9a1)
# Totsuka paired islands, central bridge concourse and entrance stairs.
if a3:
    platform_start=(len(casters),len(ground))
station_sections=[island(5,up,0),island(6,roads[2],roads[7])]
if a3:
    # Isolate the islands before route stitching. Include no running rails,
    # approach signals or overpass geometry owned by the extension.
    for k,stream in enumerate((casters,ground)):
        (out.parent/f'island{k}.bin').write_bytes(stream[platform_start[k]:])
from rail_passengers import waiting
queues=[(5063,4),(5073,5),(5086,4),(5103,3),(5114,4),(5129,5),(5144,3),
        (5159,5),(5195,3),(5220,5),(5235,4),(5272,4),(5290,5),(5306,4),(5326,3)]
waiting(point,emit,casters,station_sections[0],
        [(side,t+(1 if side<0 else 0),n) for t,n in queues for side in (-1,1)])
for index,section in enumerate(station_sections,5):
    station_detail.access(beam,section,corrected,m4,totsuka.LIFTS[index] if a3 else 5206)
    if m4:
        wells=totsuka.UP_WELLS if a3 and index==5 else station.wells
        station.underground(beam,section,wells)
        if a3:
            totsuka.fitout(beam,section,index,wells)
            start,end,_=osm['islands'][index]
            for t in (start-.16,end):totsuka.fascia(beam,section,t)
beam(4,10,5190,68,5.2,5248,0xb2aaa1,kind=11)
beam(4,12.8,5189,69,.46,5249,0xd0d2ce)
for x in range(-28,37,3):
    beam(x,10.1,5189.85,2.87,2.72,5190,0x516574 if x%4 else 0x857966)
    for dx in (-1.45,0,1.45):
        beam(x+dx,10.1,5189.73,.075,2.88,5189.86,0xd6d6ca)
    for y in (8.71,10.84,11.49):
        beam(x,y,5189.72,3,.098,5189.86,0xe8e5d7)
for t in range(5190,5248,4):
    beam(4,7.32,t,68,.16,t+.24,0x635e53)
for y,h,c in [(7.74,.49,0x987f5c),(8.1,.16,0xe7d9b9),(11.98,.66,0xdbd9ce)]:
    beam(4,y,5189.55,68,h,5190,c)
for z in (5192,5210 if m4 else 5216,5228,5240):
    beam(31,3.6,z,1.1,7.8,z+1.2,0x92928d)
    for index,section in enumerate(station_sections,5):
        t=5198 if a3 and index==5 and z==5210 else z
        beam(section(t)[0],3.6,t,1.1,7.8,t+1.2,0x92928d)

# Curved steel ribs of the pedestrian crossing.
for z in (232,236.9):
    for i in range(38):
        x=-31+2*i
        def arch(u):return 10.6+4.7*(1-((u-7)/38)**2)
        y,h=arch(x),arch(x+2)
        quad(casters,point(x,y,z),point(x+2,h,z),point(x+2,h+.2,z),point(x,y+.2,z),0xb8c5c8)
        beam(x,(y+10)/2,z,.1,y-10,z+.1,0xb1bdbd)
# Kasama bridge, elevated road and subsequent overpasses (approximate chainages).
for side in (-1,1):
    for i in range(32):
        def ramp(j,dx,dy):
            t=j*math.pi/32
            return point(7+side*(38+(9+dx)*math.sin(t)),9.59-j*.106+dy,225.5+(9+dx)*math.cos(t))
        quad(casters,ramp(i,-2,0),ramp(i,2,0),ramp(i+1,2,0),ramp(i+1,-2,0),0x818993)
        for dx in (-2,2):
            quad(casters,ramp(i,dx,-.55),ramp(i,dx,.65),ramp(i+1,dx,.65),ramp(i+1,dx,-.55),0xadbbbf)
    for i in range(30):
        z=216.5-2*i
        beam(7+side*38,5.98-i*.2,z,4,.42,z-2,0xa3aeb4,ey=5.78-i*.2)
if a2:
    import m46_exit
    m46_exit.crossing(beam)
    m46_exit.banks(land,line,quad,ground)
from m3_bridges import build as build_bridges
from m3_traffic import export as export_traffic
clearance=np.array([point(x,0,t)[::2] for t in range(0,5501,2)
                    for x in [lateral(r,t) for r in active(t)]+([branch(t)] if 322<=t<1320 else [])])
bridges=build_bridges(point,clearance,quad,casters,ring_a2,entry_a2)
if not m45 and (m4 or not compare):export_traffic(out.with_name('OfunaTraffic.bin'),point,lateral,roads[2],freight[0],roads[7],negishi[1],bridges)
# Flyover. Leave the through tracks clear below the blue steel spans.
def level(t):
    return (m46_wire.LINK_HEIGHT if wire else 10.4)*ease(t,480,932)
for z in range(480,1320,4):
    a,b=level(z),level(z+4)
    x,x2=branch(z),branch(z+4)
    def span(dx,y,w,h,color):
        beam(x+dx,a+y,z,w,h,z+4,color,ex=x2+dx,ey=b+y)
    span(0,5.36,.025,.025,0x383838)
    if z%40==0:
        overhead.mast(x-2,z,a,6.7,.105)
        if kasama: field.arm(overhead,x-2,a,z,x)
        beam(x-1,a+6.38,z,2.3,.12,z+.15,0x737978,kind=STEEL)
        overhead.suspension(x,a+5.36,z,1,a+6.38)
    span(0,6.3,.02,.02,0x454240)
    beam(x,a+5.83,z,.015,.94,z+.015,0x494c4c,kind=STEEL)
    section=lambda t:(branch(t),level(t),0.)
    road_mesh=m46_bridges.normal_track(track,section) if branch_detail and z>=1100 else track
    for j in range(6):
        road_mesh.sleeper(section,z+j*2/3)
    for t in (z,z+2):
        road_mesh.rails(section,t,t+2)
    if bridges_a2:
        road_mesh.bed(section,z,z+4)
        span(0,-.78,4.4,.96,0x828989)
        if a>1 and not kasama:
            m46_bridges.trim(beam,x,a,z,x2,b)
        if not branch_detail and z%20==0 and a>1 and z<=1120:
            beam(x,a-1.34,z,2.56,.32,z+1.6,0x767977)
    else:
        span(0,-.72,4.4,1.05,0x828989)
    if kasama: field.parapet(beam,x,x2,a,b,z)
    else:
        for side in (-1,1):
            span(2*side,.38,.18,.92,0x39799e if a>5 else 0x77797b)
    if corrected and z in (1140,1172,1204,1236,1260,1280,1300,1316):
        support(x,a,z)
    if not corrected and z in (1140,1172,1204,1236,1268,1300):
        # Portal supports for the blue link over the through roads (photo 1).
        right=lateral(negishi[1],z)+5
        for cx in (-24,right):
            beam(cx,4,z,1,9,z+1,0x959998)
        beam((right-24)/2,8.82,z,right+25,.7,z+1,0x447a9d)
    if kasama and 640<=z<=1120:
        if z%20==0:
            for t in (z,z+10):
                field.bent(overhead,branch(t),t,level(t)-1.26)
    elif z%20==0 and a>1 and z<=1120:
        if branch_detail: m46_bridges.pier(beam,x,z,a-1.26)
        else: beam(x,a/2-.6,z,1.45,a-.8,z+1.6,0x878882)
if kasama: field.fork(track,overhead,lateral,negishi,branch,level(1320))
elif corrected:correction.divergence(track,beam,lateral,negishi,branch,overhead,bridges_a2,branch_detail)
if bridges_a2 and not kasama: m46_bridges.crossing(beam,lateral,negishi,branch)
from m3_wayside import build as build_wayside
build_wayside(beam,point,emit,casters,lateral,elevation,poles,corrected,m4,m45,a2,ring_a2,entry_a2)
for x,y,s,w,h,end in columns:
    for t in np.linspace(s,end,5):
        tracks=[(lateral(r,max(-40,t)),elevation(r,max(-40,t))) for r in active(t)]
        if 4772<=t<=4826: tracks.append((lead(t),0))
        if -8<=t<=116: tracks.append((west_siding(t),0))
        if 322<=t<1320: tracks.append((branch(t),level(t)))
        for cx,cy in tracks:
            if y-h/2<cy+4.3 and y+h/2>cy+.2 and abs(cx-x)-w/2<1.55:
                raise ValueError(('column clearance',s,x,cx,cy))
print('CHECK columns',len(columns))
verge(point,beam,emit,casters,ground,shade,boundary,lambda t:lateral(active(t)[-1],t))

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
