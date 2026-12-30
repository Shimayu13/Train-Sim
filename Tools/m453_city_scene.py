"""Section D Blender preview. Run after m453_city.py."""
import bpy, json, random
import numpy as np
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parents[1]/'Local/M453/D'
data=json.loads((root/'city.json').read_text())
extended=globals().get('section_e',False)
if extended:
    root=root.parent/'E'
    ext=json.loads((root/'station.json').read_text())
    # One longitudinal datum for both tracks, the turnout fan and all platforms.
    # OSM island 145563669 projects to SO1 metres 758..974.
    so=np.array(ext['routes']['SO1'])
    axis=so[1295,:2]-so[974,:2]
    for key,raw in ext['routes'].items():
        if not key.startswith('SO'):continue
        points=np.array(raw)
        t=np.clip(((points[:,:2]-so[974,:2])@axis)/(axis@axis),0,1)
        # Ease the first and last 15% of the estimated climb.
        rise=np.where(t<.15,t*t/.3,np.where(t>.85,.85-(1-t)**2/.3,t-.075))/.85
        base=np.interp(points[:,1],[so[0,1],so[360,1],so[758,1]],[-7.525,-8.07,-8.2])
        points[:,2]=base+(-1.78-base)*rise
        ext['routes'][key]=points.tolist()
    for key,raw in ext['platforms'].items():
        if key.startswith('S'):
            g=np.array(raw)
            g[...,2]=-1.78
            ext['platforms'][key]=g.tolist()
    right=np.array(ext['routes']['SO1'])[758:975]
    left=np.array(ext['routes']['SO3'])
    u=np.gradient(right,axis=0)[:,[1,0,2]]*[1,-1,0]
    u/=np.linalg.norm(u,axis=1)[:,None]
    offsets=[]
    for v,n in zip(right,u):
        delta=left-v
        j=np.argmin(np.linalg.norm(delta,axis=1))
        offsets.append(-delta[j]@n)
    assert min(offsets)>5.8, min(offsets)
    ext['platforms']['SH']=np.stack([right-u*(np.array(offsets)[:,None]-1.55),right-u*1.55],1).tolist()
    data['tracks'].update(ext['routes'])
    colors_e={'sotetsu':'214877','keikyu':'b72833','jt':'ec8128','jk':'32a5dc','jo':'244d91'}
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
random.seed(453)
colors=dict(ground='858982',river='498795',road='666868',roof='505765',wall='d5cfc1',tan='b79981',
            gray='a0a7ac',tree='446535',leaf='668745',steel='92999c',tie='99968c',ballast='645d54',
            cement='afa99f',beam='49676b',wire='363b3e',edge='edb33d',glass='465969')
if extended:colors.update(colors_e)
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m453_finish as finish_pass
import m453_rail as rail
if finish_pass.detailed:rail.add_yard(data,root)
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
land=rail.grade(np.load(root/'land.npy'),data)
if extended:
    for key in ('SO1','SO3'):
        for x,y,z in ext['routes'][key][:1100:2]:
            j=np.argmin(abs(land[:,0,1]-y))
            i=np.argmin(abs(land[0,:,0]-x))
            patch=land[max(j-2,0):j+3,max(i-2,0):i+3]
            patch[:,:,2]=np.minimum(patch[:,:,2],z-.85+np.maximum(0,np.linalg.norm(patch[:,:,:2]-[x,y],axis=2)-6)*.38)
rows(land,'ground')
finish('Terrain • DEM5A')
for p,w in data['street']:strip(np.array(p),w/2,0,'road')
finish('Roads')
if finish_pass.e4:
    from m453_landscape import urban_trees
    urban_trees(globals(),land)
excluded=set(json.loads((root.parent/'D'/'excluded.json').read_text()))
if finish_pass.detailed:excluded.update(data['yard']['exclude'])
if extended:excluded.update(ext['exclude'])
for lod in [1,2]:
    buildings=[]
    for ident,level,polys in data['buildings']:
        if level!=lod or ident in excluded:continue
        wall=random.choice(['wall','tan','gray','cement','wall'])
        for poly in polys:
            zs=[v[2] for v in poly]
            color='roof' if max(zs)-min(zs)<.1 else wall
            add(poly,[tuple(range(len(poly)))],color)
        buildings.append(len(polys))
    finish('PLATEAU Yokohama LOD'+str(lod),buildings)
from m4520_alignment import smooth
tracks={k:smooth(k,np.array(v)) for k,v in data['tracks'].items()}
for name,r in tracks.items():
    if finish_pass.detailed:
        rail.track(globals(),name,r)
    else:
        strip(r,1.73,-.34,'ballast',depth=.76)
        for side in [-1,1]:strip(r,.035,0,'steel',side*(.7525 if name.startswith("KK") else .5685),.16)
        strip(r,.014,5.1,'wire',depth=.028)
        d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(r,axis=0),axis=1))]
        t=np.arange(0,d[-1],.65)
        p=np.stack([np.interp(t,d,v) for v in r.T],axis=1)
        for v,u in zip(p,normals(p)):
            a=u[:2]*1.18
            b=np.array([-u[1],u[0]])*.115
            prism([v[:2]+o for o in (-a-b,a-b,a+b,-a+b)],v[2]-.35,v[2]-.16,'tie')
        finish(name+' • track')
r=tracks['YU']
norm=normals(r)
if finish_pass.detailed:rail.overhead(globals())
else:
    for i in range(12,len(r)-5,43):
        if 300<i<423 or (extended and i>1460):continue
        group=np.array([q[np.linalg.norm(q[:,:2]-r[i,:2],axis=1).argmin()] for q in tracks.values()])
        off=(group-r[i])@norm[i]
        ends=np.array([r[i]+norm[i]*x for x in (min(off)-3.1,max(off)+3.1)])
        top=max(group[:,2])+6.6
        for v in ends:box(v-[0,0,2],.16,top-v[2]+2,'gray')
        strip(ends,.14,top-r[i,2],'steel',depth=.3)
        for v in group:box(v+[0,0,5.1],.032,top-v[2]-5.1,'wire')
    finish('Overhead')
# Build a longitudinally tapered island and two stair flights to the concourse.
for start,end,name in [(166,486,'Hodogaya'),(3030,3413,'Yokohama Y')]:
    if extended and start>1000:continue
    up=r[start:end+1]
    down=tracks['YD'][start:end+1]
    mid=(up+down)/2
    left=up+norm[start:end+1]*1.65
    right=down-norm[start:end+1]*1.65
    rows(np.stack([left,mid,right],1)+[0,0,1.1],'cement')
    for sign,edge in [(1,left),(-1,right)]:
        strip(edge,.08,1.10,'cement',depth=2.1)
        strip(edge,.14,1.115,'edge',sign*.44)
        strip(edge,.055,1.115,'wall',sign*.14)
    if start>1000:
        finish(name)
        continue
    for section in (mid[:157],mid[235:]):
        for sign in [-1,1]:
            strip(section,1.55,5.38,'gray',sign*1.55,.22)
            strip(section,.086,5.05,'wall',sign*2.35,.075)
            strip(section,.08,5.42,'beam',sign*3.05,.32)
        for i in range(5,len(section),10):
            box(section[i]+[0,0,1.1],.14,4.1,'steel')
            strip(section[i]+np.outer([-3,3],normals(section)[i]),.11,5.15,'steel',depth=.26)
        for i in range(10,len(section)-5,23):
            strip(section[i:i+4],.38,1.58,'beam',.88,.13)
            for j in [i,i+3]:box(section[j]+normals(section)[j]*.88+[0,0,1.1],.075,.45,'steel')
    finish('Hodogaya island and canopies')
    front=mid[196]
    axis=normals(mid)[196]
    along=np.array([-axis[1],axis[0],0])
    def block(x,y,z,w,l,h,c):
        v=front+axis*x+along*y
        prism([(v+axis*a*w/2+along*b*l/2)[:2] for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]],v[2]+z,v[2]+z+h,c)
    block(0,0,7,58,48,.65,'cement')
    block(0,0,7.65,56,46,4.7,'wall')
    block(0,0,12.35,59,49,.45,'roof')
    for sign in [-1,1]:
        for x in range(-26,27,3):block(x,sign*23,8.6,2.64,.14,2.7,'glass')
        for x in [-4,4,-21,25]:block(x,sign*20,-2,.68,.68,9,'cement')
        for j in range(39):
            block(0,sign*(35.4-j*.30),1.07,2.5,.31,.2+j*.168,'cement')
        for x in [-1.3,1.3]:
            for j in range(39):block(x,sign*(35.4-j*.30),1.08+j*.168,.11,.31,1.05,'steel')
        block(sign*36,0,7.1,14,7,.55,'cement')
        block(sign*36,0,11.6,14,7,.25,'gray')
    block(0,8,1.1,2.6,3.3,6.6,'glass')
    finish('Hodogaya stairs lift and concourse')
bpy.data.texts.new('Sources').write(data['credit'])
root=finish_pass.prepare(scene,root)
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
if finish_pass.detailed:
    y=tracks['YU']
    camera('yard',y[485]+[-100,-155,100],y[517])
    camera('siding',y[303]+[0,0,2.6],y[370]+[-3,0,2.6])
if extended:
    build_station(globals())
else:
    camera('city',r[2990]+[350,-670,360],r[3150]+[0,0,33])
    camera('station',r[337]+[-124,-152,118],r[337])
    camera('approach',r[218]+[0,0,2.6],r[288]+[0,0,3.2])
    camera('yokohama',r[2900]+[0,0,2.6],r[2970]+[0,0,4])
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        v=area.spaces.active
        v.clip_end=12000
        v.region_3d.view_perspective='CAMERA'
        v.shading.color_type='MATERIAL'
bpy.ops.wm.save_as_mainfile(filepath=str(root/('Yokohama.blend' if extended else 'Hodogaya-Yokohama.blend')))
