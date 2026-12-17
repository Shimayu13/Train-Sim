"""Open K in Blender, then run this script with --baseline or --optics."""
from pathlib import Path
import bpy, sys
sys.path.insert(0,str(Path(__file__).parent))
from m3_daylight import illuminate
scene=bpy.context.scene
baseline='--baseline' in sys.argv
out=Path('Local/M3/Optics').resolve()
if baseline:out=out/'before'
out.mkdir(parents=True,exist_ok=True)
scene.render.resolution_x=1024
scene.render.resolution_y=576
scene.render.resolution_percentage=100
scene.cycles.samples=6
views=[('YokosukaWest',12),('Tokaido',12),('Town',12),('Platform',12),('Access',12),('YokosukaWest',16),('Platform',16)]
def configure(hour):
    if baseline:
        if hour!=12:illuminate(scene,hour,photographic=False)
    else:illuminate(scene,hour,photographic=True)
if not baseline:
    configure(12)
    scene.camera=bpy.data.objects['YokosukaWest']
    scene.render.filepath=str(out/'YokosukaWest.png')
    scene.cycles.samples=24
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Ofuna-Optics.blend'))
    scene.cycles.samples=6
for name,hour in views:
    if baseline and (name,hour) in views[:3]:continue
    configure(hour)
    scene.camera=bpy.data.objects[name]
    scene.camera.data.clip_end=2000
    scene.render.filepath=str(out/(name+('-16' if hour==16 else '')+'.png'))
    bpy.ops.render.render(write_still=True)
