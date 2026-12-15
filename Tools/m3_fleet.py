"""Blender inspection library. Shared E233 mesh with per-object livery materials."""
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from m3_traffic import vehicle
from m3_stock import paints
folder=Path('Local/M3').resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.world=bpy.data.worlds.new('Sky')
scene.world.color=(.36,.43,.53)
scene.render.engine='CYCLES'
scene.cycles.samples=5
scene.render.resolution_x=1500
scene.render.resolution_y=1030
scene.render.resolution_percentage=100
palette={}
def material(c):
    if c not in palette:
        m=bpy.data.materials.new('%06x'%c)
        m.diffuse_color=tuple(((c>>i&255)/255)**2.2 for i in (16,8,0))+(1,)
        m.roughness=.25 if c==0x152834 else .5
        kind=c>>24
        if kind in (8,9,13,14):
            m.use_nodes=True
            bs=m.node_tree.nodes.get('Principled BSDF').inputs
            bs['Base Color'].default_value=m.diffuse_color
            bs['Metallic'].default_value=.72 if kind==13 else .08
            bs['Roughness'].default_value=.31 if kind==13 else .105
            bs['Coat Weight'].default_value=.65 if kind==14 else .14
            if kind in (8,9):
                bs['Emission Color'].default_value=m.diffuse_color
                bs['Emission Strength'].default_value=3 if kind==8 else .38
        palette[c]=m
    return palette[c]
shared=None
for i,code in enumerate(['233-3000','233-1000','233-6000','231','235-1000','engine','257-2000','259','261','235-1000:green']):
    data=np.frombuffer(vehicle(code if code=='engine' or ':' in code else code+':front'),'<u4').reshape(-1,4)
    xyz=data.view('<f4')[:,[0,2,1]]
    colors=data[::3,3]
    if code.startswith('233') and shared:
        mesh,indices,points=shared
        assert np.array_equal(points,xyz)
    else:
        mesh=bpy.data.meshes.new(code)
        mesh.from_pydata(xyz.tolist(),[],np.arange(len(xyz)).reshape(-1,3).tolist())
        variants=[colors]
        if code.startswith('233'):
            for other in ('233-1000','233-6000'):
                variants.append(np.frombuffer(vehicle(other+':front'),'<u4').reshape(-1,4)[::3,3])
        _,indices,slots=np.unique(np.column_stack(variants),axis=0,return_index=True,return_inverse=True)
        for j in indices:mesh.materials.append(material(int(colors[j])))
        mesh.polygons.foreach_set('material_index',slots.astype('i'))
        mesh.update()
        if code.startswith('233'):shared=mesh,indices,xyz
    obj=bpy.data.objects.new('E'+code if code!='engine' else 'Freight',mesh)
    scene.collection.objects.link(obj)
    for j,slot in enumerate(obj.material_slots):
        slot.link='OBJECT'
        slot.material=material(int(colors[indices[j]]))
    obj.hide_render=code.endswith(":green")
    obj.rotation_euler.z=-.47
    obj.location=((i%3-1)*14,0,(1-i//3)*9)
bpy.ops.object.light_add(type='SUN')
sun=bpy.context.object
sun.rotation_euler=(-.6,.45,.2)
sun.data.energy=3.4
bpy.ops.object.camera_add(location=(0,60,12))
cam=bpy.context.object
cam.rotation_euler=(Vector((0,0,2))-cam.location).to_track_quat('-Z','Y').to_euler()
# Softbox strips make the different specular lobes visible in the inspection scene.
for location,width,height in [((-6,24,10),36,4),((18,9,4),4,19),((-19,-6,6),16,3)]:
    bpy.ops.object.light_add(type='AREA',location=location)
    light=bpy.context.object
    light.data.shape='RECTANGLE'
    light.data.size=width
    light.data.size_y=height
    light.data.energy=1700
    light.rotation_euler=(Vector((0,0,2))-light.location).to_track_quat('-Z','Y').to_euler()
cam.data.type='ORTHO'
cam.data.ortho_scale=42
scene.camera=cam
scene.render.filepath=str(folder/'Fleet.png')
bpy.ops.wm.save_as_mainfile(filepath=str(folder/'Fleet.blend'))
bpy.ops.render.render(write_still=True)

# Inspect the four front styles at the same focal length.
for code in ('233-3000','231','235-1000','233-6000','233-1000'):
    train=bpy.data.objects['E'+code]
    for obj in scene.objects:
        if obj.type=='MESH':obj.hide_render=obj!=train
    cam.data.type='PERSP'
    cam.data.lens=67
    cam.location=train.matrix_world@Vector((3.7,19,2.65))
    aim=train.matrix_world@Vector((0,9.45,2.18))
    cam.rotation_euler=(aim-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=970
    scene.render.resolution_y=810
    scene.render.filepath=str(folder/('Cab-E'+code+'.png'))
    bpy.ops.render.render(write_still=True)

# Same side and scale for comparing windows and eaves.
for obj in scene.objects:
    if obj.type=='MESH':obj.hide_render=True
for i,code in enumerate(('231','233-3000','235-1000')):
    train=bpy.data.objects['E'+code]
    train.hide_render=False
    train.location=(0,0,5.0*(1-i))
    train.rotation_euler.z=-1.57079632679
cam.data.type='ORTHO'
cam.data.ortho_scale=21.4
cam.location=(0,-38,5.0)
cam.rotation_euler=(Vector((0,0,2.3))-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=2140
scene.render.resolution_y=1500
scene.render.filepath=str(folder/'Sides.png')
bpy.ops.render.render(write_still=True)

for obj in scene.objects:
    if obj.type=='MESH':obj.hide_render=not obj.name.endswith(':green')
green=bpy.data.objects['E235-1000:green']
green.location=(0,0,0)
green.rotation_euler.z=-1.36
cam.location=(0,-38,8.5)
cam.rotation_euler=(Vector((0,0,2.3))-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_y=655
scene.render.filepath=str(folder/'GreenCar.png')
bpy.ops.render.render(write_still=True)
