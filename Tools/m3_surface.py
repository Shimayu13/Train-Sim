"""Shared Cycles shaders for packed Ofuna triangles and extension meshes."""
import bpy
import numpy as np
from m3_daylight import illuminate

def setup_render(scene, photographic=True):
    scene.render.engine='CYCLES'
    scene.cycles.samples=5
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1280
    scene.render.resolution_y=720
    scene.render.resolution_percentage=100
    illuminate(scene,photographic=photographic)

def surface_material(k,mat,root,mesh=None,coords=None,colors=None,folder=None,
                     haze_enabled=True,landscape_enabled=True):
    """Packed meshes supply paint and UVs. Other meshes have UVs assigned per corner."""
    mat.use_nodes=True
    tree=mat.node_tree
    shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value=.78
    if k==31:
        shader.inputs['Coat Weight'].default_value=.75
        shader.inputs['Roughness'].default_value=.16
    if k==30:
        shader.inputs['Roughness'].default_value=.65
    if k==29:
        grit=tree.nodes.new('ShaderNodeTexNoise')
        grit.inputs['Scale'].default_value=28
        grit.inputs['Detail'].default_value=3
        tree.links.new(tree.nodes.new('ShaderNodeTexCoord').outputs['Object'],grit.inputs[0])
        bump=tree.nodes.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.006
        tree.links.new(grit.outputs[0],bump.inputs['Height'])
        tree.links.new(bump.outputs[0],shader.inputs['Normal'])
        shader.inputs['Roughness'].default_value=.92
    if k in (13,14):
        shader.inputs['Metallic'].default_value=.72 if k==13 else .08
        shader.inputs['Roughness'].default_value=.31 if k==13 else .105
        shader.inputs['Coat Weight'].default_value=.14 if k==13 else .65
    if mesh is None:
        tex=tree.nodes.new('ShaderNodeRGB')
        tex.outputs[0].default_value=mat.diffuse_color
    elif k==7:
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
        if mesh is not None:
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
        if mesh is not None:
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
        floor.image=bpy.data.images.load(str((root/'StationConcrete.png').resolve()),check_existing=True)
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
    if k in (10,15,16,17,18):
        from m3_track_material import configure
        configure(k,tree,shader,tex.outputs['Color'])
    if k in (2,6,23,24,25,26,27,28) and landscape_enabled:
        from m3_land_material import configure
        configure(k,tree,shader,mesh,root,coords,colors,tex.outputs['Color'])
    if 19<=k<=22:
        metal,rough,coat={19:(.62,.43,.05),20:(0,.24,.38),
                          21:(.45,.49,0),22:(.05,.19,.57)}[k]
        shader.inputs['Metallic'].default_value=metal
        shader.inputs['Roughness'].default_value=rough
        shader.inputs['Coat Weight'].default_value=coat
    if k in (3,8,9):
        tree.links.new(tex.outputs['Color'],shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value=0.38 if k==9 else 3
    if haze_enabled and k in (0,1,2,4,5,6,7,23,24,27,30):
        # Camera-only aerial perspective. Leave shadow and bounce rays intact.
        def node(kind,x,y):
            result=tree.nodes.new('ShaderNode'+kind)
            result.location=(x,y)
            return result
        depth=node('CameraData',-400,820)
        haze=node('MapRange',-150,820)
        haze.interpolation_type='SMOOTHERSTEP'
        haze.inputs[1].default_value=52
        haze.inputs[2].default_value=1280
        haze.inputs[4].default_value=.68
        link=tree.links.new
        link(depth.outputs['View Distance'],haze.inputs[0])
        factor=node('Math',100,820)
        factor.operation='MULTIPLY'
        link(haze.outputs[0],factor.inputs[0])
        link(node('LightPath',-160,520).outputs['Is Camera Ray'],factor.inputs[1])
        air=node('Emission',280,540)
        air.inputs[0].default_value=(.54,.66,.77,1)
        mix=node('MixShader',540,340)
        link(factor.outputs[0],mix.inputs[0])
        link(shader.outputs[0],mix.inputs[1])
        link(air.outputs[0],mix.inputs[2])
        output=next(o for o in tree.nodes if o.type=='OUTPUT_MATERIAL')
        output.location=(780,340)
        link(mix.outputs[0],output.inputs['Surface'])
