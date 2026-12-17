"""Run after opening the F scene, or after m3_scene.py --match-review."""
from pathlib import Path
import bpy,sys
homes='--homes-review' in sys.argv
lots='--lots-review' in sys.argv
grove='--grove-review' in sys.argv
skyline='--skyline-review' in sys.argv
out=Path('Local/M3/Skyline' if skyline else 'Local/M3/Grove' if grove else 'Local/M3/Lots' if lots else 'Local/M3/Homes' if homes else 'Local/M3/Finish')
scene=bpy.context.scene
if '--baseline' in sys.argv:
    out=out/'before'
out.mkdir(parents=True,exist_ok=True)
scene.render.resolution_x=1024
scene.render.resolution_y=576
scene.render.resolution_percentage=100
scene.cycles.samples=6
views=('Town','Estate','Street','YokosukaApproach')
if homes:
    from mathutils import Vector
    home=Path('Local/M3/Homes')
    if '--baseline' in sys.argv:
        graph=bpy.context.evaluated_depsgraph_get()
        for row in (home/'views.txt').read_text().splitlines():
            _,x,y,z,a,b,c=map(float,row.split())
            eye=Vector((a+.83*(x-a),b+.83*(y-b),z+2.2))
            side=Vector((y-b,a-x,0)).normalized()
            rays=[Vector((a,b,h))+side*s-eye for s in (-2,0,2) for h in (c-1,c+2)]
            if not any(scene.ray_cast(graph,eye,r.normalized(),distance=r.length-1)[0] for r in rays):
                x,y,z=eye
                (home/'gate.txt').write_text(' '.join(map(str,(x,y,z,a,b,c))))
                break
        else:raise ValueError('No unobstructed view')
    x,y,z,a,b,c=map(float,(home/'gate.txt').read_text().split())
    bpy.ops.object.camera_add(location=(x,y,z))
    cam=bpy.context.object
    cam.name='Gate'
    cam.data.lens=28
    cam.rotation_euler=(Vector((a,b,c))-cam.location).to_track_quat('-Z','Y').to_euler()
    views=('Gate',) if '--gate-only' in sys.argv else ('Gate',)+views
if lots:
    from mathutils import Vector
    bpy.ops.object.camera_add(location=(385,4270,26))
    cam=bpy.context.object
    cam.name='Parcels'
    cam.data.lens=38
    cam.rotation_euler=(Vector((352,4319,1))-cam.location).to_track_quat('-Z','Y').to_euler()
    views=('Parcels',) if '--baseline' in sys.argv else ('Parcels',)+views
if grove:
    from mathutils import Vector
    bpy.ops.object.camera_add(location=(384.5,4257,3.18))
    cam=bpy.context.object
    cam.name='Copse'
    cam.data.lens=34
    cam.rotation_euler=(Vector((377.92,4262.22,3.62))-cam.location).to_track_quat('-Z','Y').to_euler()
    views=('Copse','Town','Estate','YokosukaWest','Tokaido')
if skyline:
    from mathutils import Vector
    for name,eye,target in [('Valley',(422,4235,48),(-65,4550,28)),('EastHill',(265,3200,30),(780,3390,39))]:
        bpy.ops.object.camera_add(location=eye)
        cam=bpy.context.object
        cam.name=name
        cam.data.lens=48
        cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    views=('Valley','EastHill','Town','Estate','YokosukaWest','Tokaido')
for name in views:
    scene.camera=bpy.data.objects[name]
    if skyline:scene.camera.data.clip_end=2000
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
