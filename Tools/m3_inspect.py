"""Blender background inspection. See docs/M3.2.md."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector,Matrix
from bpy_extras.object_utils import world_to_camera_view

p=argparse.ArgumentParser()
p.add_argument('--lines',choices=['T','Y'],nargs='+',default=['T','Y'])
p.add_argument('--views',choices=['cab','aerial','side'],nargs='+',default=['cab','aerial','side'])
p.add_argument('--meters',type=float,nargs='+')
p.add_argument('--step',type=int,default=100)
p.add_argument('--width',type=int,default=768)
p.add_argument('--samples',type=int,default=2)
p.add_argument('--output',type=Path,default=Path('Local/M3/Review'))
p.add_argument('--fov',type=float)
p.add_argument('--height',type=float,default=2.65)
p.add_argument('--lateral',type=float,default=-.65)
p.add_argument('--setback',type=float,default=3.2)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
assert a.step>0 and a.width>=160 and a.samples>0 and (a.fov is None or 1<a.fov<175)
meters=a.meters or [*range(0,5350,a.step),5350]
tracks=json.loads(Path('Local/M3/tracks.json').read_text())
out=a.output.resolve()
out.mkdir(exist_ok=True,parents=True)
scene=bpy.context.scene
r=scene.render
r.resolution_x=a.width
r.resolution_y=round(a.width*9/16)
r.resolution_percentage=100
r.pixel_aspect_x=r.pixel_aspect_y=1
r.image_settings.file_format='PNG'
r.use_persistent_data=True
r.use_border=False
scene.cycles.samples=a.samples
bpy.ops.object.camera_add()
cam=scene.camera=bpy.context.object
cam.rotation_mode='QUATERNION'
c=cam.data
c.sensor_fit='HORIZONTAL'
c.sensor_width=36
c.clip_end=8000
Z=Vector((0,0,1))
for m in meters:
    assert 0<=m<=5350
    for line in a.lines:
        for view in a.views:
            u=m+50-(a.setback if view=='cab' else 0)
            i=math.floor(u)
            rows=tracks[line]
            assert 0<=i<len(rows)-1
            x,y,z,e,n,g,b,k=[v+(w-v)*(u-i) for v,w in zip(rows[i],rows[i+1])]
            pos=Vector((x,y,z))
            F=Vector((e,n,g)).normalized()
            R=F.cross(Z).normalized()
            U=R.cross(F)
            R,U=(R+b*U).normalized(),(U-b*R).normalized()
            c.shift_y=0
            c.type='ORTHO'
            if view=='cab':
                c.type='PERSP'
                c.lens=18*(.76+.14*min(1,max(0,-a.lateral/.45)))
                if a.fov: c.angle=math.radians(a.fov)
                c.shift_y=.06*r.resolution_y/r.resolution_x
                cam.location=pos+a.lateral*R+a.height*U
            elif view=='aerial':
                c.ortho_scale=200
                cam.location=pos+Z*145
                R=F.cross(Z).normalized()
                U,F=Z.cross(R),-Z
            else:
                c.ortho_scale=112
                cam.location=pos+R*85+Z*10
                F=(pos+Z*4-cam.location).normalized()
                R=F.cross(Z).normalized()
                U=R.cross(F)
            cam.rotation_quaternion=Matrix((R,U,-F)).transposed().to_quaternion()
            bpy.context.view_layer.update()
            if view=='cab':
                ndc=world_to_camera_view(scene,cam,cam.location+100*F)
                assert abs(ndc.x-.5)<.001 and abs(ndc.y-.44)<.001,ndc
            path=out/f'{line}-{m}-{view}.png'
            r.filepath=str(path)
            bpy.ops.render.render(write_still=True)
            path.with_suffix('.json').write_text(json.dumps(dict(line=line,m=m,view=view,img=path.name,
                z=z,grade=g*1000,bank=b*1000,curve=k,fov=math.degrees(c.angle) if view=='cab' else None,
                eye=list(cam.location),axis=list(F))))
