"""Run after opening the F scene, or after m3_scene.py --match-review."""
from pathlib import Path
import bpy,sys
out=Path('Local/M3/Finish')
scene=bpy.context.scene
if '--baseline' in sys.argv:
    out=out/'before'
out.mkdir(parents=True,exist_ok=True)
scene.render.resolution_x=1024
scene.render.resolution_y=576
scene.render.resolution_percentage=100
scene.cycles.samples=6
for name in ('Town','Estate','Street','YokosukaApproach'):
    scene.camera=bpy.data.objects[name]
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
