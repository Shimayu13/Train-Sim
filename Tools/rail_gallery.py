"""Run with Blender -b --factory-startup -P Tools/rail_gallery.py."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'Tools'))
from rail_equipment import Signal, build

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.world=bpy.data.worlds.new("Studio")
scene.world.color=(.32,.4,.48)
scene.render.engine='CYCLES'
scene.cycles.samples=8
scene.render.resolution_x=1400
scene.render.resolution_y=900
scene.render.resolution_percentage=100
materials={}


def paint(obj,color,kind):
    key=color,kind
    if key not in materials:
        mat=bpy.data.materials.new(hex(color))
        mat.use_nodes=True
        shader=mat.node_tree.nodes['Principled BSDF']
        rgba=[((color>>i&255)/255)**2.2 for i in (16,8,0)]+[1]
        shader.inputs['Base Color'].default_value=rgba
        if kind==8:
            shader.inputs['Emission Color'].default_value=rgba
            shader.inputs['Emission Strength'].default_value=3
        materials[key]=mat
    obj.data.materials.append(materials[key])


def beam(x,y,s,w,h,end,col,kind=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,(s+end)/2,y))
    obj=bpy.context.object
    obj.dimensions=(w,end-s,h)
    paint(obj,col,kind)


def emit(dst,pts,col,kind=0):
    mesh=bpy.data.meshes.new('Face')
    mesh.from_pydata(pts,[],[(i,i+1,i+2) for i in range(0,len(pts),3)])
    obj=bpy.data.objects.new('Face',mesh)
    scene.collection.objects.link(obj)
    paint(obj,col,kind)


for i,name in enumerate(('three','four','five','relay')):
    x=(i-1.5)*1.55
    build(beam,lambda a,b,c:(a,c,b),emit,None,lambda r,t:x-2.12,
          lambda r,t:0,[],lambda t:[0],{('demo','up'):0},
          [Signal('demo','up',0,1,name,0,plate=('15','2出','1場','4中')[i])])
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.join()
    bpy.context.object.name=name
    bpy.ops.object.select_all(action='DESELECT')
    # Move each finished model to its own collection before the next join.
    obj=bpy.context.object
    group=bpy.data.collections.new(name)
    scene.collection.children.link(group)
    group.objects.link(obj)
    scene.collection.objects.unlink(obj)
    obj.hide_set(True)

for obj in scene.objects:
    obj.hide_set(False)
bpy.ops.object.light_add(type='SUN',rotation=(.8,-.4,-.3))
bpy.context.object.data.energy=3
bpy.ops.object.camera_add(location=(2,-13,5.7))
cam=bpy.context.object
scene.camera=cam
cam.rotation_euler=(Vector((0,0,3.95))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type='ORTHO'
cam.data.ortho_scale=6.65
out=root/'Local/M3'
out.mkdir(parents=True,exist_ok=True)
scene.render.filepath=str(out/'Signals.png')
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Signals.blend'))
bpy.ops.render.render(write_still=True)
