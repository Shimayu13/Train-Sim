"""Blender 4.4: editable Ofuna scene from the same triangle stream used by Metal."""
import bpy
import numpy as np
from pathlib import Path
from mathutils import Vector

folder=Path('Local/M3').resolve()
root=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
pack=(root/'Ofuna.m3pack').read_bytes()
assert pack[:4]==b'M3A4'
offset=16+32*int.from_bytes(pack[4:8],'little')
values=np.frombuffer(pack[:-118*4],'<u4',offset=offset).reshape(-1,3,4)
import sys
sys.path.insert(0,str(Path(__file__).parent))
from m3_traffic import snapshot
values=np.concatenate((values,snapshot(root/'OfunaTraffic.bin',141)))
bits=values[:,:,3]
surface=np.where(bits>>31,4+((bits>>30)&1),bits>>24)
surface[(surface>=32)&(surface<128)]=0
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
def render_preview():
    if '--traffic-only' not in sys.argv or Path(scene.render.filepath).stem in ('Traffic','FreightTraffic','BridgeTraffic'):
        bpy.ops.render.render(write_still=True)

for k,name in enumerate(['Equipment and roofs','LOD1 walls','Ground','Platform lights','LOD2 East','LOD2 Station','Vegetation','Ofuna balconies','Signal lights','Reflective signs','Ballast','Station concrete','Tactile tiles','Brushed train steel','Tinted train glazing']):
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
    mat.use_nodes=True
    tree=mat.node_tree
    shader=tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.78
    if k in (13,14):
        shader.inputs['Metallic'].default_value=.72 if k==13 else .08
        shader.inputs['Roughness'].default_value=.31 if k==13 else .105
        shader.inputs['Coat Weight'].default_value=.14 if k==13 else .65
    if k==7:
        faces=coords.reshape(-1,3,3)
        normals=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
        use_y=np.repeat(abs(normals[:,0])>abs(normals[:,1]),3)
        span=np.where(use_y,coords[:,1],coords[:,0])
        uv=mesh.uv_layers.new()
        tile=np.column_stack((span/27,(coords[:,2]+.42)/19))
        uv.data.foreach_set('uv',tile.astype('f').ravel())
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.extension='MIRROR'
        tex.image=bpy.data.images.load(str((root/'OfunaBalcony.png').resolve()))
        tex.image.pack()
    elif k in (4,5):
        uv=mesh.uv_layers.new()
        coords=np.column_stack(((colors&32767)/32767,1-((colors>>15)&32767)/32767))
        uv.data.foreach_set('uv',coords.astype('f').ravel())
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(str(folder/'lod2'/('14204-data%d.webp'%(k+43))))
        tex.image.pack()
    else:
        attr=mesh.color_attributes.new(name='Paint',type='BYTE_COLOR',domain='CORNER')
        rgba=np.column_stack([((colors>>j)&255)/255 for j in (16,8,0)]+[np.ones(len(colors))])
        attr.data.foreach_set('color_srgb',rgba.astype('f').ravel())
        tex=tree.nodes.new('ShaderNodeVertexColor')
        tex.layer_name='Paint'
    tex.location=(-500,300)
    tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    if k==1:
        # Recessed panes on plain LOD1 walls, leaving photo-atlas buildings intact.
        faces=coords.reshape(-1,3,3)
        normals=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
        use_y=np.repeat(abs(normals[:,0])>abs(normals[:,1]),3)
        span=np.where(use_y,coords[:,1],coords[:,0])
        uv=mesh.uv_layers.new()
        uv.data.foreach_set('uv',np.column_stack((span*.34,(coords[:,2]+.42)*.323)).astype('f').ravel())
        panes=tree.nodes.new('ShaderNodeTexBrick')
        panes.offset=0
        for key,val in [('Scale',1),('Brick Width',1),('Row Height',1),
                        ('Mortar Size',.165),('Mortar Smooth',.018)]:
            panes.inputs[key].default_value=val
        panes.inputs['Color1'].default_value=(.044,.083,.108,1)
        panes.inputs['Color2'].default_value=(.155,.215,.24,1)
        tree.links.new(tree.nodes.new('ShaderNodeTexCoord').outputs['UV'],panes.inputs['Vector'])
        tree.links.new(tex.outputs[0],panes.inputs['Mortar'])
        tree.links.new(panes.outputs[0],shader.inputs['Base Color'])
    if k==12:
        shader.inputs['Base Color'].default_value=(.92,.51,.038,1)
        for link in list(shader.inputs['Base Color'].links):
            tree.links.remove(link)
        uv=mesh.uv_layers.new()
        grid=np.column_stack((((colors>>16)&255)*5/255,((colors>>8)&255)*30/255))
        uv.data.foreach_set('uv',grid.astype('f').ravel())
        studs=tree.nodes.new('ShaderNodeTexVoronoi')
        studs.voronoi_dimensions='2D'
        studs.inputs['Scale'].default_value=1
        studs.inputs['Randomness'].default_value=0
        uvShift=tree.nodes.new('ShaderNodeVectorMath')
        uvShift.operation='ADD'
        uvShift.inputs[1].default_value=(.5,.5,0)
        tree.links.new(tree.nodes.new('ShaderNodeTexCoord').outputs['UV'],uvShift.inputs[0])
        tree.links.new(uvShift.outputs[0],studs.inputs['Vector'])
        ramp=tree.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position=.14
        ramp.color_ramp.elements[1].position=.23
        bump=tree.nodes.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.005
        bump.invert=True
        tree.links.new(studs.outputs['Distance'],ramp.inputs[0])
        tree.links.new(ramp.outputs[0],bump.inputs['Height'])
        tree.links.new(bump.outputs[0],shader.inputs['Normal'])
    if k==11:
        coord=tree.nodes.new('ShaderNodeTexCoord')
        size=tree.nodes.new('ShaderNodeVectorMath')
        size.operation='SCALE'
        size.inputs['Scale'].default_value=1/3.8
        tree.links.new(coord.outputs['Object'],size.inputs[0])
        floor=tree.nodes.new('ShaderNodeTexImage')
        floor.image=bpy.data.images.load(str((root/'StationConcrete.png').resolve()))
        floor.image.pack()
        floor.projection='BOX'
        tree.links.new(size.outputs[0],floor.inputs['Vector'])
        bump=tree.nodes.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.012
        bump.inputs['Strength'].default_value=.34
        tree.links.new(floor.outputs[0],bump.inputs['Height'])
        tree.links.new(bump.outputs[0],shader.inputs['Normal'])
        mix=tree.nodes.new('ShaderNodeMixRGB')
        mix.blend_type='OVERLAY'
        mix.inputs[0].default_value=.43
        tree.links.new(tex.outputs[0],mix.inputs[1])
        tree.links.new(floor.outputs[0],mix.inputs[2])
        tree.links.new(mix.outputs[0],shader.inputs['Base Color'])
    if k==10:
        coord=tree.nodes.new('ShaderNodeTexCoord')
        stones=tree.nodes.new('ShaderNodeTexVoronoi')
        stones.inputs['Scale'].default_value=21
        tree.links.new(coord.outputs['Object'],stones.inputs['Vector'])
        bump=tree.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.64
        bump.inputs['Distance'].default_value=.022
        bump.invert=True
        tree.links.new(stones.outputs['Distance'],bump.inputs['Height'])
        tree.links.new(bump.outputs['Normal'],shader.inputs['Normal'])
        mix=tree.nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=.65
        tree.links.new(tex.outputs['Color'],mix.inputs[1])
        tree.links.new(stones.outputs['Distance'],mix.inputs[2])
        tree.links.new(mix.outputs[0],shader.inputs['Base Color'])
    if k in (3,8,9):
        tree.links.new(tex.outputs['Color'],shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value=0.38 if k==9 else 3
scene.world=bpy.data.worlds.new('Day')
scene.world.color=(.52,.66,.86)
bpy.ops.object.light_add(type='SUN')
sun=bpy.context.object
sun.rotation_euler=(.5,-.55,-.2)
sun.data.energy=3
sun.data.angle=.06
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
scene.render.engine='CYCLES'
scene.cycles.samples=5
scene.cycles.use_denoising=True
scene.render.resolution_x=1280
scene.render.resolution_y=720
scene.render.resolution_percentage=100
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
bpy.ops.wm.save_as_mainfile(filepath=str(folder/"Ofuna.blend"))
render_preview()
