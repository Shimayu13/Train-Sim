"""Blender background export of the continuous training corridor to Metal."""
import json
import bpy,numpy as np,sys,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from m453_signal_export import root,src,signals

from tempfile import TemporaryDirectory
from m453_quality import audit
resources=src/'TrainSimGraphics/Resources'
stage=TemporaryDirectory(dir=resources)
out=Path(stage.name)
t,y=[np.loadtxt(root/(k+'.csv'),delimiter=',',skiprows=1) for k in ('tokaido','yokosuka')]
axis=t[:,2]+.65*t[:,1]
assert np.all(np.diff(axis)>0)
bins=180
streams=[[],[]]
def collect(a,lo,hi,channel):
    north=(a.view('<f4')[:,:,2]+.65*a.view('<f4')[:,:,0]).mean(axis=1)
    use=(north>=lo)&(north<hi)
    if use.any():streams[channel].append(a[use])

old=resources/'Ofuna.m3pack'
with old.open('rb') as f:magic,n,c,g=struct.unpack('<4sIII',f.read(16))
assert magic==b'M3A4'
raw=np.memmap(old,dtype='<u4',offset=16+32*n,shape=((c+g)//3,3,4))
from route_sections import SECTIONS,boundaries
cuts=boundaries(axis)
from m46_a5_grade import grade_faces
streams[0].append(grade_faces(t))
from m46_video import fixtures
collect(fixtures(t,y),cuts[0],cuts[1],0)
from m46_streets import geometry as a4_streets
for channel,detail in enumerate(a4_streets()):collect(detail,cuts[0],cuts[1],channel)
from m46_buildings import buildings as a4_buildings
collect(a4_buildings(),cuts[0],cuts[1],0)
join=cuts[0]
collect(raw[:c//3],-1e6,join,0)
collect(raw[c//3:],-1e6,join,1)
from m453_landscape import rooflines
from m4512_streets import graded_roads,shrubs,infill
from m453_extension import down_roads,bridges
down_roads(out)
streams[0].extend([signals(t,y,out/"YokohamaSignals.swift"),bridges(t,y)])
def mesh_data(obj,lo,hi):
    mesh=obj.data
    size=len(mesh.loop_triangles)
    if size==0:return
    v=np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',v.ravel())
    if 'support_checks' in mesh:
        from route_sections import verify_piers
        expected=json.loads(mesh['support_checks'])
        verify_piers(v,expected)
        verified.add(obj.name)
        print('Verified piers',obj.name,len(expected),flush=True)
    if obj.name=="Terrain • DEM5A" and file=="E/E4/Yokohama":
        for plants in infill(v,root,t):collect(plants,lo,hi,1)
    if obj.name=='Roads':
        for strips in graded_roads(mesh,v):collect(strips,lo,hi,1)
        print('Road sections',len(mesh.polygons),flush=True)
    if obj.name=='Estimated vegetation':
        for plants in shrubs(v,np.random.default_rng(45120+i)):collect(plants,lo,hi,1)
        print('Understorey',len(v)//48,flush=True)
        from m3_grove import tree_mesh
        rng=np.random.default_rng(4530+i)
        for tree in v.reshape(-1,48,3):
            base=tree[8:16].mean(axis=0)
            base[2]=tree[0,2]+1
            leaves,wood=tree_mesh(base,max(1.,tree[-1,2]-base[2]),rng.uniform(0,6.28))
            collect(wood,lo,hi,0)
            collect(leaves,lo,hi,1)
        return
    elif obj.name=='OSM buildings':
        roofs=rooflines(mesh,v,np.random.default_rng(4535+i))
        if roofs is not None:collect(roofs,lo,hi,0)
    ix=np.empty((size,3),'i')
    mesh.loop_triangles.foreach_get('vertices',ix.ravel())
    ids=np.empty(size,'i')
    mesh.loop_triangles.foreach_get('material_index',ids)
    # Derive drain grates from the existing channel floor, so they follow
    # its actual width, grade and gaps through junctions and tunnel portals.
    if obj.name=='E4 • line equipment':
        for slot,mat in enumerate(mesh.materials):
            if mat.name!='silt':continue
            floor=ix[ids==slot]
            if not len(floor):continue
            # The exporter stores each floor as consecutive pairs of vertices.
            start=floor.reshape(-1,6).min(axis=1)
            ends=v[start+2]
            starts=v[start]
            spacing=np.linalg.norm(ends-starts,axis=1)
            valid=(spacing>.42)&(spacing<6)
            marks=np.cumsum(spacing)
            sel=start[valid & (marks//9 != (marks-spacing)//9)]
            if not len(sel):continue
            a0=v[sel]+[0,0,.046]
            a1=v[sel+1]+[0,0,.046]
            forward=v[sel+2]-v[sel]
            forward/=np.linalg.norm(forward,axis=1)[:,None]
            for dist in np.arange(.04,.39,.067):
                p0=a0+dist*forward
                p1=a1+dist*forward
                bar=np.stack([p0,p1,p1+.025*forward,p0+.025*forward],axis=1)
                tris=bar[:,[0,1,2,0,2,3]].reshape(-1,3,3)
                grate=np.empty((len(tris),3,4),'<u4')
                grate.view('<f4')[:,:,:3]=tris[:,:,[0,2,1]]
                grate[:,:,3]=0x13656059
                collect(grate,lo,hi,1)
            print('Drain grates',len(sel),flush=True)
    def code(m):
        rgb=np.rint(np.array(m.diffuse_color[:3])**(1/2.2)*255).astype(int)
        return int(m.get('M3_surface',0))<<24|int(rgb@[65536,256,1])
    colors=np.array([code(m) for m in mesh.materials],'<u4')[ids]
    a=np.empty((size,3,4),'<u4')
    a.view('<f4')[:,:,:3]=v[:,[0,2,1]][ix]
    a[:,:,3]=colors[:,None]
    textured=np.isin(colors>>24,[23,24])
    if obj.name=='OSM buildings' and file=='E4/Totsuka-HigashiTotsuka':
        from m46_a4_detail import facade
        facade(a,mesh,v,ix)
    elif textured.any() and mesh.uv_layers.active:
        uv=np.empty((len(mesh.loops),2),'f')
        mesh.uv_layers.active.data.foreach_get('uv',uv.ravel())
        mesh.loop_triangles.foreach_get('loops',ix.ravel())
        tiled=uv[ix[textured]]
        tiled-=np.floor(tiled.min(axis=1,keepdims=True))
        scale=np.maximum(1,tiled.max(axis=1,keepdims=True)*256/4095)
        q=np.rint(tiled*256/scale).astype('<u4')
        a[textured,:,3]=(colors[textured,None]&0xff000000)|q[:,:,0]|(q[:,:,1]<<12)
    channel=int(obj.name.endswith((' • track',' • contact')) or obj.name.startswith(('Terrain','Roads','Intertrack','E4 •')))
    collect(a,lo,hi,channel)

for i,(_,file) in enumerate(SECTIONS):
    bpy.ops.wm.open_mainfile(filepath=str((root/(file+'.blend')).resolve()))
    verified=set()
    for obj in bpy.context.scene.objects:
        if obj.type=='MESH' and not obj.hide_render:mesh_data(obj,cuts[i],cuts[i+1])
    needed={'E4/Totsuka-HigashiTotsuka':{'YD • bridges'},'E/E4/Yokohama':{k+' • elevated deck' for k in ('SO1','SO3','JK3','JK4')}}
    if needed.get(file,set())-verified:raise ValueError(('rebuild bridge geometry',file,verified))
    print('SECTION',file,sum(a.nbytes for s in streams for a in s),flush=True)
counts=[sum(len(a)*3 for a in s) for s in streams]
with (out/'Yokohama.m3pack').open('wb') as f:
    f.write(struct.pack('<4sIII',b'M3A4',len(t),*counts))
    for p in (t[:,1:5],t[:,5:]):p.astype('<f4').tofile(f)
    table=[]
    base=0
    for stream in streams:
        chunks=[[] for _ in range(bins)]
        while stream:
            a=stream.pop()
            north=(a.view('<f4')[:,:,2]+.65*a.view('<f4')[:,:,0]).mean(axis=1)
            b=np.clip(np.interp(north,axis,t[:,0])//100,0,bins-1).astype(int)
            parts=np.split(a[np.argsort(b,kind='stable')],np.cumsum(np.bincount(b,minlength=bins))[:-1])
            for dst,part in zip(chunks,parts):
                if len(part):dst.append(part)
        for chunk in chunks:
            table.append(base)
            for a in chunk:
                a.tofile(f)
                base+=len(a)*3
        table.append(base)
    np.array(table,'<u4').tofile(f)
with (out/'YokohamaUp.bin').open('wb') as f:
    f.write(struct.pack('<4sId',b'YU01',len(y),struct.unpack_from('<d',(resources/'YokosukaUp.bin').read_bytes(),8)[0]))
    y[:,1:].astype('<f4').tofile(f)
from m46_spacing import apply as adjust_spacing
adjust_spacing(out)
from m46_parallel import apply as parallel_roads
parallel_roads(out)
audit(out)
for name in ('DownRoads.bin','YokohamaUp.bin','Yokohama.m3pack'):
    (out/name).replace(resources/name)
(out/'YokohamaSignals.swift').replace(src/'TrainSimCore/YokohamaSignals.swift')
stage.cleanup()
print('PACKED',counts)
