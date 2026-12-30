"""Build the standalone six-track corridor from corridor.json in Blender."""
import bpy, json, random
import numpy as np
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parents[1]/'Local/M453'
data=json.loads((root/'corridor.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
random.seed(453)
colors=dict(ground='849266',river='498795',road='666868',roof='505765',wall='d5cfc1',tan='b79981',
            gray='a0a7ac',tree='446535',leaf='668745',steel='92999c',tie='99968c',ballast='645d54',
            cement='afa99f',beam='49676b',wire='363b3e',edge='edb33d',glass='465969')
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m453_finish as finish_pass
import m453_rail as rail
if finish_pass.e4:
    for key,tone in [('gravel','918578'),('cinder','776f64'),('washed','998f84')]:
        finish_pass.codes[key]=10
        colors[key]=tone
for key,tone in [('portalIvory','c3c1a6'),('portalBlue','a3b7b5'),('seam','7e827c'),
                 ('rust','905d3c'),('stain','a58a66'),('pierRC','bdbcb6')]:
    finish_pass.codes[key]=11 if key=='pierRC' else 19
    colors[key]=tone
colors['mint']='94b9af'
finish_pass.codes['mint']=19
colors.update(warning='c65240',lightPanel='fff6d7')
finish_pass.codes.update(warning=0,lightPanel=0)
materials=finish_pass.materials_for(colors)
verts=[]; faces=[]; ids=[]
def add(v,f,c):
    start=len(verts)
    verts.extend(v)
    faces.extend(tuple(start+i for i in face) for face in f)
    ids.extend([list(colors).index(c)]*len(f))
def finish(name,buildings=None):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    for m in materials:mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index',np.array(ids,dtype=np.int32))
    mesh.update()
    finish_pass.corners(mesh,colors,buildings)
    scene.collection.objects.link(bpy.data.objects.new(name,mesh))
    if globals().get('pier_checks'):
        mesh['support_checks']=json.dumps(pier_checks)
        pier_checks.clear()
    verts.clear();faces.clear();ids.clear()
def prism(p,lo,hi,c,cap=None):
    n=len(p)
    add([(x,y,h) for h in (lo,hi) for x,y in p],[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]+[tuple(range(n,2*n))],c)
    if cap:ids[-1]=list(colors).index(cap)
def box(v,w,h,c):
    x,y,z=v
    prism([(x-w,y-w),(x+w,y-w),(x+w,y+w),(x-w,y+w)],z,z+h,c)
def rows(p,c):
    n,k,_=p.shape
    add(p.reshape(-1,3).tolist(),[(j,j+1,j+k+1,j+k) for j in range((n-1)*k) if j%k!=k-1],c)
def normals(r):
    d=np.gradient(r,axis=0)
    return np.c_[d[:,1],-d[:,0],np.zeros(len(d))]/np.linalg.norm(d[:,:2],axis=1)[:,None]
def strip(r,w,h,c,x=0,depth=0):
    a=normals(r)
    b=r+a*x+[0,0,h]
    p=[b-w*a,b+w*a]
    if depth:p=[p[0]-[0,0,depth],*p,p[1]-[0,0,depth]]
    rows(np.stack(p,axis=1),c)
grid=np.array(data['grid'])
from m46_roads import crossing,riverdeck
crossing(globals())
# Restore the rail embankment at the former road cut, leave the river open.
if not data.get('river_cut'):
    # Undo the former artificial road trench in older cached DEM grids.
    lateral=np.arange(-240,241,4)
    stations=np.arange(len(grid))*5+5350
    ends=np.arange(len(grid))*5
    track=data['tracks']
    tu=np.array(track['TU'])[ends]
    axis=normals(tu)
    offset=lambda key:((np.array(track[key])[ends]-tu)*axis).sum(1)[:,None]
    margin=np.maximum(offset('FU')-4-lateral,lateral-np.maximum(offset('TD'),offset('YD'))-4)
    grid[:,:,2]+=4*np.clip((42-abs(stations[:,None]-6758-lateral*.82))/11,0,1)*(1-np.clip(margin/16,0,1))
river_x=610.693+.073*(grid[:,:,1]-6598.307)
mask=np.clip((38-abs(grid[:,:,0]-river_x))/13,0,1)*np.clip((90-abs(grid[:,:,1]-6610))/15,0,1)
grid[:,:,2]+=mask*np.minimum(0,1.15-grid[:,:,2])
rows(grid,'ground')
finish('Terrain • DEM5A')
for key in ('street','river'):
    for p,w in data[key]:strip(np.array(p),w/2,0,'road' if key=='street' else 'river')
    finish(key)
# Section C also covers the approach south of the platform.
def footprint(poly):
    return tuple(np.round(np.mean(poly,axis=0),1))
known={footprint(p) for p,_,_ in data['building']}
for p,lo,hi in json.loads((root/'C/scene.json').read_text())['building']:
    if footprint(p) in known or min(v[1] for v in p)>8650:continue
    if min(v[1] for v in p)<7950:continue
    center=np.mean(p,axis=0)
    radius=np.linalg.norm(np.array(p)-center,axis=1).max()
    if any(np.linalg.norm(np.array(r)[-1400:,:2]-center,axis=1).min()<radius+6 for r in data['tracks'].values()):continue
    data['building'].append([p,lo,hi])
    known.add(footprint(p))
for p,lo,hi in data['building']:
    prism(p,lo,hi,random.choice(['wall','wall','tan','gray']),'roof')
finish('OSM buildings',[len(p)+1 for p,lo,hi in data['building']])
for x,y,z in data['trees']:
    h=random.uniform(3,9)
    box(np.array([x,y,z-1]),.12,h*.58+1,'tan')
    rings=[]
    for t,radius in ((.24,.18),(.54,.34),(.84,.24),(1,.06)):
        rings.append([(x+h*radius*np.cos(a),y+h*radius*np.sin(a),z+h*t) for a in np.linspace(0,2*np.pi,8)])
    rows(np.array(rings),random.choice(['leaf','tree']))
    add(rings[-1], [tuple(range(7))], 'leaf')
finish('Estimated vegetation')
from m4520_alignment import smooth
tracks={k:smooth(k,np.array(v)) for k,v in data['tracks'].items()}
from m46_a4 import transition
legacy_bed='--a4-baseline' in sys.argv
if not legacy_bed:tracks['YD']=transition(tracks['YD'])
for name,r in tracks.items():
    if finish_pass.detailed:
        rail.track(globals(),name,r)
    else:
        strip(r,1.73,-.34,'ballast',depth=.76)
        for side in [-1,1]:strip(r,.035,0,'steel',side*.5685,.16)
        strip(r,.014,5.1,'wire',depth=.028)
        d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(r,axis=0),axis=1))]
        t=np.arange(0,d[-1],.65)
        p=np.stack([np.interp(t,d,v) for v in r.T],axis=1)
        for v,u in zip(p,normals(p)):
            a=u[:2]*1.18
            b=np.array([-u[1],u[0]])*.115
            prism([v[:2]+o for o in (-a-b,a-b,a+b,-a+b)],v[2]-.35,v[2]-.16,'tie')
        finish(name+' • track')
    a,b=np.searchsorted(r[:1700,0],[604,651])
    assert 1300<a<b<1515
    for start,end in [(a,b),(2770,2820),(3950,3990)]+([(75,1040)] if name=='YD' else []):
        deck=r[start:end]
        strip(deck,1.76,-.61,'beam',depth=1.08)
        for side in [-1,1]:strip(deck,.09,.25,'cement',side*1.7,1)
        from m453_support import bridge
        if start==a:riverdeck(globals(),name,deck)
        elif name=='YD' and start==75:
            from m46_a4_piers import flyover
            flyover(globals(),start,end)
        else:bridge(globals(),name,deck,1.69,26)
    finish(name+' • bridges')
if finish_pass.detailed:
    rail.overhead(globals())
    from m46_a4 import scenery
    scenery(globals())
    if finish_pass.e4:
        from m46_a4_detail import corridor
        corridor(globals())
else:
    # Portal frames outside the full track envelope.
    for i in range(20,4330,45):
        point=tracks['TU'][i]
        u=normals(tracks['TU'][i-1:i+2])[1]
        group=np.array([q[np.argmin(np.linalg.norm(q[:,:2]-point[:2],axis=1))] for q in (tracks[k] for k in ('TU','TD','YD','FU','FD','YU'))])
        off=(group-point)@u
        lo,hi=off.min()-3.5,off.max()+3.5
        top=group[:,2].max()+6.5
        for x in (lo,hi):box(point+u*x-[0,0,5],.18,top-point[2]+5,'gray')
        strip(np.array([point+u*lo,point+u*hi]),.16,top-point[2],'steel',depth=.32)
        for v in group:
            limit=top
            if group[2,2]-v[2]>7 and np.linalg.norm(group[2,:2]-v[:2])<2:
                limit=group[2,2]-1.69
            box(v+[0,0,5.1],.025,limit-v[2]-5.1,'wire')
    finish('Catenary')
from m46_a5 import platform,concourse
mid=platform(globals())
concourse(globals(),mid)
bpy.data.texts.new('Sources').write(data['credit'])
root=finish_pass.prepare(scene,root)
if '--crossings' in sys.argv:root=Path(__file__).resolve().parents[1]/'Local/M46/Roads'
if '--station' in sys.argv:root=Path(__file__).resolve().parents[1]/'Local/M46/A5'
if '--piers' in sys.argv:root=root.parents[1]/'M46/A4c'
elif legacy_bed:root=root.parents[1]/'M46/A4b'
elif '--a4b' in sys.argv:root=root.parents[1]/'M46/A4b'
elif '--a4' in sys.argv:root=root.parents[1]/'M46/A4'
def camera(name,eye,target):
    bpy.ops.object.camera_add(location=eye)
    cam=bpy.context.object
    cam.name=name
    cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
    cam.data.clip_end=8000
    cam.data.lens=34
    scene.camera=cam
    scene.render.filepath=str(root/(name+'.png'))
    finish_pass.render(scene,name)
r=tracks['TU']
camera('station',r[4090]+[85,-140,110],r[4090])
camera('crossing',r[510]+[-65,-115,65],r[510])
camera('driver',r[389]+[0,0,2.6],r[465]+[0,0,2.6])
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        v=area.spaces.active
        v.clip_end=12000
        v.region_3d.view_perspective='CAMERA'
        v.shading.color_type='MATERIAL'
bpy.ops.wm.save_as_mainfile(filepath=str(root/('baseline.blend' if legacy_bed else 'Totsuka-HigashiTotsuka.blend')))
