"""Ofuna equinox lighting. Run with Blender 4.4 on the existing Ofuna scene."""
import bpy, sys
from math import sin, cos, radians, atan2, asin
from mathutils import Vector
from pathlib import Path

def illuminate(scene,hour=12):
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
    sky.sky_type='NISHITA'
    sky.sun_disc=False
    sky.sun_elevation=max(0,altitude)
    sky.sun_rotation=atan2(direction.x,direction.y)
    sky.air_density=1
    sky.dust_density=1.35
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
