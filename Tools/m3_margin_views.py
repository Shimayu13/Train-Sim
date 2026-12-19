"""Load M, add only the N triangles, and inspect both sides at matched angles."""
import bpy,sys,csv
from pathlib import Path
import numpy as np
from mathutils import Vector
out=Path('Local/M3/Margin').resolve()
scene=bpy.context.scene
baseline='--baseline' in sys.argv
if baseline:
    out=out/'before'
    out.mkdir(exist_ok=True)
else:
    raw=np.load(out/'extra.npy')
    for tag,source in [(25,'Verge grasses'),(11,'Station concrete'),(19,'Galvanized fittings')]:
        data=raw[raw[:,3]>>24==tag]
        colors=data[:,3]
        mesh=bpy.data.meshes.new('N '+source)
        vertices=data.view('<f4')[:,[0,2,1]]
        mesh.from_pydata(vertices.tolist(),[],np.arange(len(data)).reshape(-1,3).tolist())
        mesh.update()
        obj=bpy.data.objects.new(mesh.name,mesh)
        scene.collection.objects.link(obj)
        mesh.materials.append(scene.objects[source].data.materials[0])
        attr=mesh.color_attributes.new(name='Paint',type='BYTE_COLOR',domain='CORNER')
        rgba=np.column_stack([((colors>>j)&255)/255 for j in (16,8,0)]+[np.ones(len(colors))])
        attr.data.foreach_set('color_srgb',rgba.astype('f').ravel())
        if tag==11:
            dist=mesh.attributes.new('M_distance','FLOAT','CORNER')
            dist.data.foreach_set('value',np.full(len(data),4,dtype='f'))
rows=list(csv.DictReader(open(out.parent/'margin.csv' if baseline else out/'margin.csv')))
for name,side in [('Channel','E'),('Lock','W')]:
    r=next(r for r in rows if r['side']==side and r['drain']=='1' and int(r['tufts'])>=5 and int(r['chainage_est'])%24==0 and int(r['chainage_est'])>2500)
    target=Vector(float(r[k]) for k in ('east','north','up'))
    f=Vector(float(r[k]) for k in ('dx','dz','dy')).normalized()
    right=Vector((f.y,-f.x,0))
    bpy.ops.object.camera_add(location=target-f*2.25+right*(1.22 if side=='W' else -1.22)+Vector((0,0,1.12)))
    cam=bpy.context.object
    cam.name=name
    cam.data.lens=35
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
if not baseline:
    scene.camera=scene.objects['Tokaido']
    scene.render.filepath=str(out/'Tokaido.png')
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Ofuna-Margin.blend'))
scene.render.resolution_x=1024
scene.render.resolution_y=576
scene.render.resolution_percentage=100
scene.cycles.samples=8
for name in ['Channel','Lock','Tokaido','YokosukaWest']:
    scene.camera=scene.objects[name]
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
