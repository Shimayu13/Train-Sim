"""Blender 4.4: editable Ofuna scene from the same triangle stream used by Metal."""
import sys
import bpy
import numpy as np
from pathlib import Path
from mathutils import Vector

folder=Path('Local/M3').resolve()
root=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
passing='--passing-review' in sys.argv
m4='--m4-review' in sys.argv
comparison=m4 or passing or '--comparison-review' in sys.argv
track_review='--track-review' in sys.argv
landscape='--landscape-review' in sys.argv
streets='--streets-review' in sys.argv
skyline='--skyline-review' in sys.argv
grove=skyline or '--grove-review' in sys.argv
lots=grove or '--lots-review' in sys.argv
homes=lots or '--homes-review' in sys.argv
finish=homes or '--finish-review' in sys.argv
match_review=finish or '--match-review' in sys.argv
review=match_review or streets or landscape or '--overhead-review' in sys.argv
review_dir=folder/('Skyline' if skyline else 'Grove' if grove else 'Lots' if lots else 'Homes' if homes else 'Match' if match_review else 'Streets' if streets else 'Landscape' if landscape else 'Overhead')
if '--baseline' in sys.argv:
    review_dir=review_dir/'before'
source=folder/'M4' if m4 else folder/"Comparison" if comparison else review_dir if review else folder/'Track' if track_review else root
pack=(source/'Ofuna.m3pack').read_bytes()
assert pack[:4]==b'M3A4'
offset=16+32*int.from_bytes(pack[4:8],'little')
values=np.frombuffer(pack[:-118*4],'<u4',offset=offset).reshape(-1,3,4)
sys.path.insert(0,str(Path(__file__).parent))
from m3_traffic import snapshot
values=np.concatenate((values,snapshot(root/'OfunaTraffic.bin',141)))
bits=values[:,:,3]
surface=np.where(bits>>31,4+((bits>>30)&1),bits>>24)
surface[(surface>=32)&(surface<128)]=0
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
def render_preview():
    if comparison or track_review or review or '--check-materials' in sys.argv: return
    if '--traffic-only' not in sys.argv or Path(scene.render.filepath).stem in ('Traffic','FreightTraffic','BridgeTraffic'):
        bpy.ops.render.render(write_still=True)

for k,name in enumerate(['Equipment and roofs','LOD1 walls','Ground','Platform lights','LOD2 East','LOD2 Station','Vegetation','Ofuna balconies','Signal lights','Reflective signs','Ballast','Station concrete','Tactile tiles','Brushed train steel','Tinted train glazing','Running surface','Rail web and foot','Concrete sleepers','Rail pads','Galvanized fittings','Porcelain insulators','Overhead wires','Signal glass','Residential walls','Urban walls','Verge grasses','River surface','Roof finishes','Leaf clusters','Street asphalt','Residential details','Parked car glazing']):
    mask=surface[:,0]==k
    data=values[mask].reshape(-1,4)
    if not len(data):continue
    coords=data.view('<f4')[:,[0,2,1]]
    colors=data[:,3]
    vertices,indices=np.unique(coords,axis=0,return_inverse=True)
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(vertices.tolist(),[],indices.reshape(-1,3).tolist())
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    mat=bpy.data.materials.new(name)
    mesh.materials.append(mat)
    from m3_surface import surface_material
    surface_material(k,mat,root,mesh,coords,colors,folder,
                     skyline or not review and not track_review,
                     streets or '--baseline' not in sys.argv)
if not review and not track_review:
    from m3_weathering import apply
    apply(scene)
from m3_surface import setup_render
from m3_daylight import illuminate
setup_render(scene,photographic=not m4)
bpy.ops.object.camera_add(location=(130,-90,95))
cam=bpy.context.object
cam.rotation_euler=(Vector((42,60,7))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.lens=42
cam.data.clip_end=2000
cam.name='Track overview'
bpy.ops.object.camera_add(location=(36,110,115))
east=bpy.context.object
east.name='Ofuna East'
east.rotation_euler=(Vector((172,-35,6))-east.location).to_track_quat('-Z','Y').to_euler()
east.data.lens=39
scene.camera=east
if (surface[:,0]==28).any(): scene.cycles.transparent_max_bounces=64
scene.render.filepath=str(folder/'Ofuna-Cycles.png')
render_preview()

bpy.ops.object.camera_add(location=(388,4910,82))
arrival=bpy.context.object
arrival.name='Totsuka station'
arrival.rotation_euler=(Vector((303,5140,3))-arrival.location).to_track_quat('-Z','Y').to_euler()
arrival.data.lens=38
scene.camera=arrival
scene.render.filepath=str(folder/'Totsuka.png')
render_preview()

# Track-relative view of the two through freight tracks below the flyover.
route=np.frombuffer(pack,dtype='<f4',count=(offset-16)//8,offset=16).reshape(-1,4)
def track_view(t,x,z):
    e,n,de,dn=route[t+50]
    return Vector((e+x*dn,n-x*de,z))
height_profile=np.frombuffer(pack,dtype="<f4",offset=16+route.nbytes,count=route.size).reshape(-1,4)
for name,t,x,z,target,tx,tz in [
    ('Street',4571,-68,6.5,4590,-77,1.15),
    ('Estate',4260,-23,14,4325,-52,1),
    ('Bank',3590,2,3.4,3612,15,1.7),
    ('Town',4260,-13,6.2,4290,-44,5.1),
    ('YokosukaWest',3855,-4.05,2.7,3890,-7,2.6),
    ('Support',4478,1.8,4.65,4484,0,6.63),
    ('Tokaido',4488,0,2.65,4510,0,4.45),
    ('Yokosuka',4629,-4.05,2.7,4640,-5.6,4.7),
    ('Head',4499,0,3.65,4510,2.12,4.55),
    ('Traffic',2290,0,3.1,2335,2,2.3),
    ('FreightTraffic',2280,-30,13,2320,-9,2),
    ('BridgeTraffic',3775,5,39,3842,5,7),
    ('Paving',5070,-2.55,1.95,5072,-2.25,1.1),
    ('Canopy',5027,0,2.7,5054,-2,3.45),
    ('Platform',5075,0,2.7,5083,-2,3.15),
    ('Totsuka2',5083,0,3.64,5083,-3.37,3.7),
    ('Totsuka1',5083,-10.03,3.64,5083,-6.66,3.7),
    ('YokosukaApproach',5075,-10.03,2.7,5083,-8.03,3.15),
    ('Concourse',5100,-3.8,2.65,5108,-4,3.2),
    ('Access',5165,-3,2.7,5178,-4,3.2),
    ('Turnout',4836,2.7,2.9,4846,1,.12),
    ('Service',305,-13,3.5,318,-16,0)]:
    bpy.ops.object.camera_add(location=track_view(t,x,z+height_profile[t+50,0]))
    preview=bpy.context.object
    preview.name=name
    preview.rotation_euler=(track_view(target,tx,tz+height_profile[target+50,0])-preview.location).to_track_quat('-Z','Y').to_euler()
    preview.data.lens=38
    scene.camera=preview
    scene.render.filepath=str(folder/(name+'.png'))
    render_preview()

bpy.ops.object.camera_add(location=track_view(4484,0,2.7))
signal=bpy.context.object
signal.name='Totsuka first home'
signal.rotation_euler=(track_view(4510,-2,4.45)-signal.location).to_track_quat('-Z','Y').to_euler()
signal.data.lens=45
scene.camera=signal
scene.render.filepath=str(folder/'Wayside.png')
render_preview()

bpy.ops.object.camera_add(location=track_view(1040,-43,47))
freight=bpy.context.object
freight.name='Freight pair and Negishi link'
freight.rotation_euler=(track_view(1200,-1,3)-freight.location).to_track_quat('-Z','Y').to_euler()
freight.data.lens=40
scene.camera=freight
scene.render.filepath=str(folder/'Freight.png')
render_preview()

bpy.ops.object.camera_add(location=track_view(1810,32,47))
fly=bpy.context.object
fly.name='Yokosuka up crossing'
fly.rotation_euler=(track_view(1970,2,6)-fly.location).to_track_quat('-Z','Y').to_euler()
fly.data.lens=38
scene.camera=fly
scene.render.filepath=str(folder/'Yokosuka.png')
render_preview()

bpy.ops.object.camera_add(location=track_view(4760,-12,65))
cross=bpy.context.object
cross.name='Totsuka south crossover'
cross.rotation_euler=(track_view(4893,1,3)-cross.location).to_track_quat('-Z','Y').to_euler()
cross.data.lens=51
scene.camera=cross
scene.render.filepath=str(folder/'Totsuka-Cross.png')
render_preview()

# Station throat looking north along the four islands.
cam.location=(33,22,65)
cam.rotation_euler=(Vector((67,196,1))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.lens=32
scene.camera=cam
scene.render.filepath=str(folder/'Ofuna-Throat.png')
if skyline:
    for camera in bpy.data.cameras:
        camera.clip_end=max(2000,camera.clip_end)
if '--check-materials' in sys.argv:
    assert scene.render.engine=='CYCLES' and scene.world.use_nodes
    assert bpy.data.materials['Ballast'].node_tree.nodes.get('M wear')
    assert bpy.data.materials['LOD1 walls'].node_tree.nodes.get('Ofuna airlight') or any(
        n.label=='Ofuna airlight' for n in bpy.data.materials['LOD1 walls'].node_tree.nodes)
    print('Verified Ofuna surface and lighting setup')
elif comparison:
    scene.camera=bpy.data.objects['YokosukaWest']
    for camera in bpy.data.cameras:camera.clip_end=max(2000,camera.clip_end)
    scene.cycles.samples=24
    scene.render.filepath=str(source/'YokosukaWest.png')
    if passing:
        scene.camera=bpy.data.objects['Traffic']
        scene.render.filepath=str(folder/'Passing/Traffic.png')
        bpy.ops.wm.save_as_mainfile(filepath=str(folder/'Passing/Ofuna-Passing.blend'))
        scene.cycles.samples=5
        bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.wm.save_as_mainfile(filepath=str(source/'Ofuna-Comparison.blend'))
elif finish:
    target=folder/('Skyline' if skyline else 'Grove' if grove else 'Lots' if lots else 'Homes' if homes else 'Finish')
    target.mkdir(exist_ok=True)
    scene.camera=bpy.data.objects['Estate']
    scene.render.filepath=str(target/'Estate.png')
    bpy.ops.wm.save_as_mainfile(filepath=str(target/('Ofuna-Skyline.blend' if skyline else 'Ofuna-Grove.blend' if grove else 'Ofuna-Lots.blend' if lots else 'Ofuna-Homes.blend' if homes else 'Ofuna-Finish.blend')))
elif match_review:
    scene.camera=bpy.data.objects['YokosukaApproach']
    scene.cycles.samples=12
    scene.render.filepath=str(review_dir/'Approach.png')
    bpy.ops.wm.save_as_mainfile(filepath=str(review_dir/'Ofuna-Match.blend'))
elif review:
    scene.cycles.samples=12
    views=('Tokaido','YokosukaWest','Bank','Town') if landscape else ('Tokaido','Head','Yokosuka','Support')
    if streets: views=('Tokaido','Town','Estate','Street','YokosukaWest','Bank')
    for name in views:
        if streets and '--baseline' in sys.argv and name not in ('Estate','Street'):continue
        scene.camera=bpy.data.objects[name]
        scene.render.filepath=str(review_dir/(name+'.png'))
        if name=='Tokaido' and '--baseline' not in sys.argv:
            bpy.ops.wm.save_as_mainfile(filepath=str(review_dir/('Ofuna-Streets.blend' if streets else 'Ofuna-Landscape.blend' if landscape else 'Ofuna-Overhead.blend')))
        bpy.ops.render.render(write_still=True)
elif track_review:
    out=folder/'Track'
    from shutil import copyfile
    (out/'before').mkdir(exist_ok=True)
    for file in [*sorted((folder/'Daylight').glob('Turnout-*.png')),folder/'Daylight'/'Platform-12.png']:
        target=out/'before'/file.name
        if file.exists() and not target.exists():
            copyfile(file,target)
    copyfile(Path(__file__).with_name('m3_track.html'),out/'index.html')
    scene.camera=bpy.data.objects['Turnout']
    scene.cycles.samples=24
    scene.render.filepath=str(out/'Turnout-12.png')
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Ofuna-Track.blend'))
    for hour,name in [(12,'Turnout'),(16,'Turnout'),(12,'Platform'),(7,'Turnout'),(17,'Turnout')]:
        illuminate(scene,hour)
        scene.camera=bpy.data.objects[name]
        scene.render.filepath=str(out/f'{name}-{hour:02}.png')
        bpy.ops.render.render(write_still=True)
else:
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"Ofuna.blend"))
    render_preview()
