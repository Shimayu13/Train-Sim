"""Perspective side glazing. The camera samples x/depth=0.65...2.65."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fascia import bpy,finish,assets,out,pi,Vector
from math import sin,cos

for name,r in [('Window235',.082),('Window231',.02),('Window233',.05)]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.world=bpy.data.worlds.new('Skylight')
    s.world.color=(.48,.57,.68)
    s.render.engine='CYCLES'
    s.cycles.samples=5
    s.cycles.use_denoising=True
    s.render.film_transparent=True
    s.render.resolution_x,s.render.resolution_y=2000,1600
    s.render.resolution_percentage=100
    s.render.image_settings.color_mode='RGBA'
    s.render.filepath=str(assets/(name+'.png'))
    def tube(label,points,radius,c,closed=True):
        cu=bpy.data.curves.new(label,'CURVE')
        cu.dimensions='3D'
        cu.bevel_depth=radius
        cu.bevel_resolution=5
        line=cu.splines.new('POLY')
        line.points.add(len(points)-1)
        line.use_cyclic_u=closed
        for pt,val in zip(line.points,points):
            pt.co=(*val,1)
        ob=bpy.data.objects.new(label,cu)
        bpy.context.collection.objects.link(ob)
        finish(ob,c,0)
    for off,radius,c in [(.038,.008,'adb7bf'),(.022,.016,'111821'),(.006,.006,'38404a')]:
        pts=[]
        for i,(y,z) in enumerate([(1.28-r,.216-r),(.24+r,.216-r),(.24+r,-.247+r),(1.28-r,-.247+r)]):
            for j in range(25):
                a=(i+j/24)*pi/2
                pts.append((1,y+(r+off)*cos(a),z+(r+off)*sin(a)))
        tube('Glazing strip',pts,radius,c)
    mid=(.24+1.28)/2
    tube('Divider',[(1,mid,-.247),(1,mid,.216)],.013,'252d39',False)
    bpy.ops.object.camera_add(location=(0,0,0),rotation=(pi/2,0,0))
    s.camera=bpy.context.object
    s.camera.data.lens=18
    s.camera.data.sensor_width=36
    s.camera.data.shift_x=.825
    for pos in [(.42,.45,.66),(.45,1.5,.3)]:
        bpy.ops.object.light_add(type='AREA',location=pos)
        ob=bpy.context.object
        ob.data.energy,ob.data.size=13,.55
        ob.rotation_euler=(Vector((1,1,0))-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')))
    bpy.ops.render.render(write_still=True)
