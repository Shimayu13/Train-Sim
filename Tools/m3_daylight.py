"""Ofuna equinox lighting. Run with Blender 4.4 on the existing Ofuna scene."""
import bpy, sys
from math import sin, cos, radians, atan2, asin
from mathutils import Vector
from pathlib import Path

def illuminate(scene,hour=12,photographic=True):
    # Same east / north / up basis and reference day as CabLighting.swift.
    lat=radians(35.354)
    a=radians((hour-12)*15+4.531)
    direction=Vector((-sin(a),-sin(lat)*cos(a),cos(lat)*cos(a)))
    altitude=asin(direction.z)
    t=min(1,max(0,(direction.z-.05)/.45))
    t=t*t*(3-2*t)
    sun=next((o for o in scene.objects if o.type=='LIGHT' and o.data.type=='SUN'),None)
    if sun is None:
        bpy.ops.object.light_add(type='SUN')
        sun=bpy.context.object
    sun.rotation_euler=direction.to_track_quat('Z','Y').to_euler()
    sun.data.angle=radians(.54)
    sun.data.energy=(3.4+2.1*t)*min(1,max(0,direction.z/.12))
    sun.data.color=(1,.46+.49*t,.21+.65*t)
    if not scene.world: scene.world=bpy.data.worlds.new('Ofuna daylight')
    scene.world.use_nodes=True
    tree=scene.world.node_tree
    tree.nodes.clear()
    sky=tree.nodes.new('ShaderNodeTexSky')
    sky.sky_type='SINGLE_SCATTERING' if bpy.app.version >= (5,0,0) else 'NISHITA'
    sky.sun_disc=False
    sky.sun_elevation=max(0,altitude)
    sky.sun_rotation=atan2(direction.x,direction.y)
    sky.air_density=1
    if hasattr(sky,"dust_density"): sky.dust_density=1.35
    sky.location=(-420,0)
    background=tree.nodes.new('ShaderNodeBackground')
    background.location=(-120,0)
    background.inputs['Strength'].default_value=.24 if altitude>0 else .003
    output=tree.nodes.new('ShaderNodeOutputWorld')
    output.location=(140,0)
    tree.links.new(sky.outputs[0],background.inputs[0])
    tree.links.new(background.outputs[0],output.inputs[0])
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene['Ofuna_hour']=hour
    if photographic:
        optics(scene,sun,sky,background,altitude,t)

def optics(scene,sun,sky,background,altitude,t):
    # Preserve diffuse skylight in covered platforms while tinting direct sky views.
    tree=scene.world.node_tree
    link=tree.links.new
    day=max(0,min(1,altitude/.18))
    sun.data.energy*=1.16
    sun.data.color=(1,.54+.41*t,.32+.52*t)
    if hasattr(sky,"dust_density"): sky.dust_density=.72
    sky.air_density=1.08
    background.inputs['Strength'].default_value=.003+.202*day
    path=tree.nodes.new('ShaderNodeLightPath')
    path.location=(-980,510)
    incoming=tree.nodes.new('ShaderNodeNewGeometry')
    incoming.location=(-1240,900)
    split=tree.nodes.new('ShaderNodeSeparateXYZ')
    split.location=(-1010,900)
    link(incoming.outputs['Incoming'],split.inputs[0])
    elevation=tree.nodes.new('ShaderNodeMath')
    elevation.location=(-820,900)
    elevation.operation='ABSOLUTE'
    link(split.outputs['Z'],elevation.inputs[0])
    ramp=tree.nodes.new('ShaderNodeValToRGB')
    ramp.location=(-605,880)
    ramp.color_ramp.interpolation='EASE'
    low,high=ramp.color_ramp.elements
    low.color=(.76,.92,1.05,1)
    high.position=.45
    high.color=(.24,.66,1.27,1)
    link(elevation.outputs[0],ramp.inputs[0])
    strength=tree.nodes.new('ShaderNodeMath')
    strength.location=(-620,460)
    strength.operation='MULTIPLY'
    strength.inputs[1].default_value=day*(.42+.58*t)
    link(path.outputs['Is Camera Ray'],strength.inputs[0])
    tone=tree.nodes.new('ShaderNodeMixRGB')
    tone.location=(-310,370)
    tone.blend_type='MULTIPLY'
    link(strength.outputs[0],tone.inputs[0])
    link(sky.outputs[0],tone.inputs[1])
    link(ramp.outputs[0],tone.inputs[2])
    link(tone.outputs[0],background.inputs[0])
    scene.view_settings.exposure=.06*day
    # The K scenery uses a camera-only airlight emission. Match it to the sky,
    # including dusk, without touching signal lamps or other emissive materials.
    for obj in scene.objects:
        if obj.type!='MESH':continue
        for mat in obj.data.materials:
            if not mat or not mat.use_nodes:continue
            for node in mat.node_tree.nodes:
                if node.type=='EMISSION' and tuple(round(v,2) for v in node.inputs[0].default_value[:3])==(.54,.66,.77):
                    node.label='Ofuna airlight'
                if node.label=='Ofuna airlight':
                    node.inputs[0].default_value=(.65-.24*t,.49+.11*t,.38+.44*t,1)
                    node.inputs[1].default_value=.018+day*(.52+.43*t)
    # Keep the original image dominant. Only very bright sources bloom.
    if bpy.app.version >= (5,0,0):
        if not scene.compositing_node_group:
            group=bpy.data.node_groups.new('Ofuna optics','CompositorNodeTree')
            scene.compositing_node_group=group
            group.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
            group.nodes.new('CompositorNodeRLayers')
            group.nodes.new('NodeGroupOutput')
        graph=scene.compositing_node_group
    else:
        scene.use_nodes=True
        graph=scene.node_tree
    nodes=graph.nodes
    links=graph.links
    glare=nodes.get('Ofuna lens')
    if not glare:
        glare=nodes.new('CompositorNodeGlare')
        glare.name='Ofuna lens'
        if glare.inputs.get('Type'):
            glare.inputs['Type'].default_value='Fog Glow'
            glare.inputs['Quality'].default_value='High'
        else:
            glare.glare_type='FOG_GLOW'
            glare.quality='HIGH'
        source=next(n for n in nodes if n.type=='R_LAYERS')
        result=next(n for n in nodes if n.type in ('COMPOSITE','GROUP_OUTPUT'))
        glare.location=(50,0)
        result.location=(560,0)
        links.new(source.outputs['Image'],glare.inputs['Image'])
        modern=bpy.app.version >= (5,0,0)
        lift=nodes.new('ShaderNodeMix' if modern else 'CompositorNodeMixRGB')
        if modern:lift.data_type='RGBA'
        lift.name='Ofuna shadow floor'
        lift.blend_type='ADD'
        lift.location=(310,0)
        links.new(glare.outputs['Image'],lift.inputs[6 if modern else 1])
        links.new(lift.outputs[2 if modern else 0],result.inputs['Image'])
    lift=nodes['Ofuna shadow floor']
    lift.inputs[0].default_value=day
    lift.inputs[7 if lift.bl_idname=='ShaderNodeMix' else 2].default_value=(.002,.0025,.0034,1)
    if glare.inputs.get('Threshold'):
        glare.inputs['Threshold'].default_value=2.2
        glare.inputs['Strength'].default_value=.065
        glare.inputs['Size'].default_value=.15
    else:
        glare.threshold=2.2
        glare.mix=-.935
        glare.size=7

if __name__=='__main__':
    scene=bpy.context.scene
    out=Path('Local/M3/Daylight').resolve()
    out.mkdir(parents=True,exist_ok=True)
    scene.render.engine='CYCLES'
    extra="--open-track" in sys.argv
    afternoon="--afternoon" in sys.argv
    scene.cycles.samples=24 if extra or afternoon else 64
    scene.cycles.use_denoising=True
    scene.render.resolution_percentage=100
    scene.render.resolution_x=1280
    scene.render.resolution_y=720
    scene.render.image_settings.file_format='PNG'
    for h in ((16,) if afternoon else (17,7,12)):
        illuminate(scene,h)
        for name in (('Traffic','Platform','Turnout') if afternoon else ('Turnout',) if extra else ('Traffic','Platform')):
            scene.camera=bpy.data.objects[name]
            scene.render.filepath=str(out/f'{name}-{h:02}.png')
            bpy.ops.render.render(write_still=True)
    if not (extra or afternoon): bpy.ops.wm.save_as_mainfile(filepath=str(out/'Ofuna-Daylight.blend'))
