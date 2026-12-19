"""Match the cab views and add oblique cameras for structures hidden by roofs."""
import bpy,sys,runpy,json
from pathlib import Path
from mathutils import Vector
out=Path('Local/M3/Comparison').resolve()
before='--baseline' in sys.argv
if before:out=out/'before'
scene=bpy.context.scene
scene.render.resolution_x=800
scene.render.resolution_y=450
scene.render.resolution_percentage=100
scene.cycles.samples=4
scene.render.use_persistent_data=True
rows=json.loads(Path('Local/M3/tracks.json').read_text())['T']
def at(t,x,h):
    e,n,z,u,v=rows[max(t+50,0)][:5]
    return Vector((e+v*x+min(t+50,0)*u,n-u*x+min(t+50,0)*v,z+h))
bpy.ops.object.camera_add()
cam=scene.camera=bpy.context.object
for name,eye,look in [
    ('Ofuna',(-48,-3,3.5),(-80,-5,3.8)),
    ('Fork',(1130,39,64),(1240,16,5)),
    ('Cross',(1870,-16,34),(1960,2,5)),
    ('Steps',(5162,-4,2.7),(5185,-5,4.4))]:
    cam.location=at(*eye)
    cam.rotation_euler=(at(*look)-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=31
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
if not before:
    for lines,meters in [('T Y','5060 5120 5180 5300'),('T','0 1100 1210 1810 1950')]:
        sys.argv=['blender','--','--views','cab','--lines',*lines.split(),'--meters',*meters.split(),'--width','800','--samples','4','--fov','64','--output',str(out)]
        runpy.run_path('Tools/m3_inspect.py')
