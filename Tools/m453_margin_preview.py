"""Render two E.4 review views from the saved Totsuka model without overwriting it."""
import bpy
from pathlib import Path
from mathutils import Vector

root=Path(bpy.data.filepath).parent
scene=bpy.context.scene
cam=scene.objects['driver']
scene.camera=cam
scene.render.filepath=str(root/'driver.png')
bpy.ops.render.render(write_still=True)
mesh=scene.objects['E4 • line equipment'].data
target=min((f.center for f in mesh.polygons if mesh.materials[f.material_index].name=='grass'),
           key=lambda p:(p-cam.location).length)
forward=cam.rotation_euler.to_matrix()@Vector((0,0,1))
cam.location=target+forward*4+Vector((1,0,1.65))
cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.filepath=str(root/'detail.png')
bpy.ops.render.render(write_still=True)
