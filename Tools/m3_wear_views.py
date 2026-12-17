"""Matched L/M inspection cameras. Run after loading Ofuna-Optics.blend."""
import bpy,sys
from pathlib import Path
from mathutils import Vector
out=Path('Local/M3/Weathering').resolve()
scene=bpy.context.scene
baseline='--baseline' in sys.argv
if baseline:out=out/'before'
out.mkdir(exist_ok=True,parents=True)
scene.render.resolution_x=1024
scene.render.resolution_y=576
scene.render.resolution_percentage=100
scene.cycles.samples=8
# Look down from above the centre of the running track.
ref=bpy.data.objects['Tokaido']
forward=ref.rotation_euler.to_quaternion()@Vector((0,0,-1))
forward.z=0
forward.normalize()
bpy.ops.object.camera_add(location=ref.location-Vector((0,0,1.32)))
cam=bpy.context.object
cam.name='RailSeat'
cam.data.lens=30
cam.rotation_euler=(forward*2.5-Vector((0,0,1.38))).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(444.1,4452.4,3.95))
foot=bpy.context.object
foot.name='Footing'
foot.data.lens=54
foot.rotation_euler=(Vector((446.795,4454.689,3.20))-foot.location).to_track_quat('-Z','Y').to_euler()
views=['Footing','RailSeat','Support','Turnout','Platform','Tokaido','YokosukaWest']
for name in views[:1] if '--foot-only' in sys.argv else views:
    scene.camera=bpy.data.objects[name]
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
