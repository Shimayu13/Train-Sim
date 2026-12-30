"""Section C Blender preview. Run after m453_hills.py."""
import bpy, json, random
import numpy as np
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parents[1]/'Local/M453/C'
data=json.loads((root/'scene.json').read_text())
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
if finish_pass.detailed:rail.add_yard(data,root)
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
g=np.load(root/'ground.npz')
grid=rail.grade(g['grid'],data)
# Keep the neighbouring bore's DEM cover out of open cuts.
for line,(start,end) in data['tunnels'].items():
    for direction in 'UD':
        alignment=np.array(data['tracks'][line+direction])
        for x,y,z in np.vstack((alignment[:start+2],alignment[end-1:]))[::2]:
            col=round((x-grid[0,0,0])/5)
            row=round((y-grid[0,0,1])/5)
            patch=grid[max(0,row-4):row+5,max(0,col-4):col+5]
            distance=np.linalg.norm(patch[:,:,:2]-[x,y],axis=2)
            patch[:,:,2]=np.minimum(patch[:,:,2],z-.8+np.maximum(distance-8,0)*1.2)
# Soften the sharp grade change at the shoulder of each cut without
# raising any points on the open rail bed.
heights=grid[:,:,2]
for _ in range(2):
    core=heights[1:-1,1:-1]
    average=(heights[2:,1:-1]+heights[:-2,1:-1]+heights[1:-1,2:]+heights[1:-1,:-2])*.25
    core-=np.clip((core-average)*.45,0,.85)
omit=g['omit'].copy()
# A 5 m DEM cell can span the cut and the bore roof. Remove only the
# transition inside each portal and let the continuous lining bridge it.
for line,(start,end) in data['tunnels'].items():
    for direction in 'UD':
        alignment=np.array(data['tracks'][line+direction])
        for x,y,z in np.vstack((alignment[start:start+20],alignment[end-19:end+1])):
            col=round((x-grid[0,0,0])/5)
            row=round((y-grid[0,0,1])/5)
            window=np.s_[row-2:row+3,col-2:col+3]
            omit[window]|=np.linalg.norm(grid[window][:,:,:2]-[x,y],axis=2)<6

w=grid.shape[1]
j=np.where((~(omit[:-1,:-1]|omit[1:,:-1]|omit[:-1,1:]|omit[1:,1:])).ravel())[0]
j=j+j//(w-1)
add(grid.reshape(-1,3).tolist(),np.stack([j,j+1,j+w+1,j+w],1).tolist(),'ground')
finish('Terrain • DEM5A')
for key in ('street','river'):
    for p,w in data[key]:strip(np.array(p),w/2,0,'road' if key=='street' else 'river')
    finish(key)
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
from m46_a5 import freight
freight(tracks)
# Carry the freight pair beyond the visible portal on the common tangent.
for key in ('FU','FD'):
    r=tracks[key].copy()
    # Smooth the surveyed splice while keeping both end tangents.
    kernel=np.hanning(61)
    kernel/=kernel.sum()
    for axis in range(3):
        r[530:-30,axis]=np.convolve(r[500:,axis],kernel,'valid')
    tangent=r[-1]-r[-11]
    tangent/=np.linalg.norm(tangent)
    tracks[key]=np.vstack((r,r[-1]+np.arange(1,151)[:,None]*tangent))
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
def rect(x,y,z,a,b,h,c):
    prism([(x-a,y-b),(x+a,y-b),(x+a,y+b),(x-a,y+b)],z,z+h,c)

for bore in ('TU','TD','YU','YD','F'):
    key=bore[0]
    a,b=tracks[key+'U'],tracks[key+'D']
    if key=='F':
        a=a[-188:]
        b=b[-188:]
        a=a[-len(b):]
        lo,hi=0,len(a)-1
    else:
        lo,hi=data['tunnels'][key]
        a=b=tracks[bore]
    r=(a+b)/2
    lateral=normals(r)
    width=np.linalg.norm(a[:,:2]-b[:,:2],axis=1)/2+2.45
    def shell(start,end,extra,c):
        q=r[start:end]
        u=lateral[start:end]
        radius=width[start:end]+extra
        section=[(-1,-1),(-1,3.1)]+[(np.cos(t),3.1+(4.2+extra)*np.sin(t)) for t in np.linspace(np.pi,0,23)[1:]]+[(1,-1)]
        rows(np.stack([q+u*(x*radius[:,None])+[0,0,z] for x,z in section],1),c)
    shell(lo,hi+1,0,'roof')
    if key=='F':
        # The freight approach diverges left. Keep the eastern toe clear
        # of the open Yokosuka cut until the two corridors separate.
        rise=np.minimum(np.arange(len(r))*.32,10.)
        toe=np.minimum(11+np.arange(len(r))*.12,28.)
        crest=9.4+rise
        rows(np.stack([r-lateral*26-[0,0,3],
                       r-lateral*6+crest[:,None]*[0,0,1],
                       r+lateral*5+crest[:,None]*[0,0,1],
                       r+lateral*toe[:,None]-[0,0,3]],axis=1),'ground')
        for side,edge in [(-1,26),(1,11)]:
            u=lateral[0]*side
            add([r[0]+u*5-[0,0,3],r[0]+u*5+[0,0,9.4],
                 r[0]+u*edge-[0,0,3]],[(0,1,2)],'ground')
    strip(r[lo:hi+1],max(width)+.5,-.63,'ballast')
    for i in ([lo] if key=='F' else [lo,hi]):
        sign=1 if i==lo else -1
        face=r[i]
        u=lateral[i]
        radius=width[i]
        tangent=np.gradient(r,axis=0)[i]
        tangent[2]=0
        tangent/=np.linalg.norm(tangent)
        inward=tangent*sign
        up=np.array([0.,0.,1.])
        def pt(x,h,d=0):
            return face+u*x+up*h+inward*d
        # Extrude a continuous collar using exactly the lining's profile.
        def rim(extra,d):
            angles=np.linspace(np.pi,0,23)
            arc=[pt((radius+extra)*np.cos(theta),3.1+(4.2+extra)*np.sin(theta),d) for theta in angles]
            return np.array([pt(-radius-extra,-1,d),*arc,pt(radius+extra,-1,d)])
        rows(np.stack([rim(0,0),rim(0,-.46)]),'roof')
        rows(np.stack([rim(0,-.46),rim(.32,-.46)]),'cement')
        rows(np.stack([rim(.32,-.46),rim(.32,0)]),'gray')
        outer=rim(.32,0)[1:-1]
        crown=outer.copy()
        crown[:,2]=face[2]+8.48
        rows(np.stack([outer,crown]),'cement')
        edge=radius+.32
        if key=='F':
            strip(np.array([pt(0,0,0),pt(0,0,1)]),edge,9.4,'cement',depth=.94)
            continue
        peer=tracks[key+('D' if bore.endswith('U') else 'U')][i]
        gap=(peer-face)@u
        # One shared headwall per pair; the centre joint follows the bore spacing.
        inner=np.sign(gap)
        bounds=sorted((gap/2, -inner*(edge+1.6)))
        for s in (-1,1):
            limit=bounds[int(s>0)]
            rows(np.array([[pt(x,-1),pt(x,8.48)] for x in (s*edge,limit)]),'cement')
            if s!=inner:
                # Wing wall flares into the cutting, with coping and buttress.
                wall=[]
                for d in (0,3,8,14,19):
                    x=limit+s*.24*d
                    h=8.48-.44*d
                    wall.append([pt(x,-1,-d),pt(x,h,-d),pt(x+s*.4,h,-d),pt(x+s*.4,-1,-d)])
                rows(np.array(wall),'cement')
                rows(np.array(wall)[:,1:3]+up*.03,'gray')
        rows(np.array([[pt(x,8.34,-.22),pt(x,8.71,-.22),pt(x,8.71,.8)] for x in bounds]),'gray')
        # Cover the DEM cut-out with an apron below the ballast. Continue the
        # crown over both tubes into the intact DEM beyond the transition.
        strip(r[i-24:i+25],19,-.93,'ground')
        hill=[]
        for d in np.arange(0,37,2):
            height=8.62+min(d*.53,8.2)
            section=[]
            for outward in [gap*inner/2,0,-edge,-edge-1.6,-7,-11,-15,-20,-24]:
                x=outward*inner
                fall=max(0,-outward-edge-1.6)
                h=height-fall*.93+min(1,fall*.4)*np.sin(d*.31+x*.63)*.65
                section.append(pt(x,h,d))
            hill.append(section)
        rows(np.array(hill),'ground')
        # Close the exposed wedge on the outside of each portal.
        section=np.array(hill[0][3:])
        bottom=section.copy()
        bottom[:,2]=np.minimum(bottom[:,2]-.5,face[2]-1.5)
        rows(np.stack([section,bottom]),'ground')
        for d in (2,5,8,11,14):
            x=-inner*(edge+1.6+.24*d)
            rows(np.array([[pt(x,-.7,-d+delta),pt(x,8.4-.44*d,-d+delta)] for delta in (-.025,.025)])+u*inner*.02,'gray')
    for side in (-1,1):
        strip(r[lo:hi+1],.38,.15,'cement',side*(width[lo]- .55),.6)
        for i in range(lo+8,hi,24):
            box(r[i]+lateral[i]*side*(width[i]-.23)+[0,0,2.6],.13,.24,'wall')
    finish(bore+' portal and lining')
    if key=='F' or finish_pass.detailed:continue
    for i in range(20,len(r)-2,45):
        if lo-15<i<hi+15 or i<430:continue
        for side in [-1,1]:
            v=r[i]+side*lateral[i]*(width[i]+.6)
            # Avoid planting a mast on an adjacent railway.
            if min(np.linalg.norm(q[:,:2]-v[:2],axis=1).min() for q in tracks.values())>2.1:
                box(v-[0,0,1.6],.15,8.3,'gray')
                strip(np.array([v,r[i]]),.09,6.4,'steel',depth=.19)
    finish(key+' electrification')
if finish_pass.detailed:rail.overhead(globals())
from m46_a5 import platform,concourse
mid=platform(globals())
concourse(globals(),mid)
bpy.data.texts.new('Sources').write(data['credit'])
root=finish_pass.prepare(scene,root)
if '--station' in sys.argv:root=Path(__file__).resolve().parents[1]/'Local/M46/A5'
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
camera('hills',r[1350]+[440,-600,660],r[1350]+[-110,0,0])
camera('tokaido',r[939]+[0,0,2.6],r[1005]+[0,0,3])
r=tracks['YU']
camera('station',mid[151]+[95,-155,88],mid[151])
camera('platform',r[184]+[0,0,2.6],r[260]+[0,0,3])
camera('exit',r[1970]+[0,0,2.6],r[2028]+[0,0,3])
camera('yokosuka',r[980]+[0,0,2.6],r[1047]+[0,0,3])
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        v=area.spaces.active
        v.clip_end=12000
        v.region_3d.view_perspective='CAMERA'
        v.shading.color_type='MATERIAL'
bpy.ops.wm.save_as_mainfile(filepath=str(root/'HigashiTotsuka-Hodogaya.blend'))
