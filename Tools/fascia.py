"""Bake the dashboard in CabShell's 1600 x 214 design space. Blender 4.4."""
import bpy
from math import radians, cos, sin, pi
from pathlib import Path
from mathutils import Vector
root = Path(__file__).resolve().parents[1]
assets = root/'Packages/TrainSimKit/Sources/TrainSimGraphics/Resources'
assets.mkdir(exist_ok=True)
out = root/'Local/Cab'
out.mkdir(parents=True,exist_ok=True)
black, graphite, metal, grey = '0b1016','252c34','a3adb4','424951'

def finish(obj, color, edge):
    if color not in bpy.data.materials:
        mat = bpy.data.materials.new(color)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        bs = nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value = (*[(int(color[i:i+2],16)/255)**2.2 for i in (0,2,4)],1)
        bs.inputs['Metallic'].default_value = .85 if color==metal else .16
        bs.inputs['Roughness'].default_value = .28 if color in (metal,'b5101e') else .48
        if color in (grey,graphite,black):
            noise = nodes.new('ShaderNodeTexNoise')
            noise.inputs['Scale'].default_value = 430
            bump = nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value = .16
            bump.inputs['Distance'].default_value = .0007
            link = mat.node_tree.links.new
            link(noise.outputs['Fac'],bump.inputs['Height'])
            link(bump.outputs['Normal'],bs.inputs['Normal'])
    obj.data.materials.append(bpy.data.materials[color])
    if edge:
        bevel = obj.modifiers.new('Fillet','BEVEL')
        bevel.width,bevel.segments = edge*.001,5
        obj.modifiers.new('Normals','WEIGHTED_NORMAL')

def bake(series):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new('Window fill')
    scene.world.color = (.43,.52,.64)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 10
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.resolution_x,scene.render.resolution_y = 3200,428
    scene.render.resolution_percentage = 100
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.filepath = str(assets/(series+'.png'))
    tilt = radians(40 if series=='E235' else 25)
    pitch = radians(19)
    a = tilt-pitch
    def part(name,x,y,w,h,d,t,c,edge=1,round_face=False):
        # Top face centre projected onto the LCD design plane.
        v = ((107-y)-d*sin(a))/cos(a)
        pos = ((x-800)*.001,(v*sin(tilt)-(d-t/2)*cos(tilt))*.001,
               (v*cos(tilt)+(d-t/2)*sin(tilt))*.001)
        if round_face:
            bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=w*.0005,depth=t*.001,
                location=pos,rotation=(pi/2-tilt,0,0))
        else:
            bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
            bpy.context.object.dimensions = (w*.001,t*.001,h*.001/cos(a))
            bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
            bpy.context.object.rotation_euler.x = -tilt
        obj = bpy.context.object
        obj.name = name
        finish(obj,c,edge)
        return obj
    def disc(x,y,r,d,c,e=1):
        part('Round fitting',x,y,r*2,0,d,abs(d)+2,c,e,True)
    left = {'E233':166,'E231':137,'E235':149}[series]
    part('Cowling',(left+1558)/2,111,1558-left,217,0,55,graphite,10)
    part('Sun hood',(left+1558)/2,7,1558-left,15,23,32,black,6)
    part('Lip',(left+1558)/2,3,1540-left,3,24,4,grey)
    for x,y,w,h in [(329,110,246,168),(709,110,246,168)]:
        part('Recess',x,y,w+33,h+28,5,10,grey,4)
        part('Gasket',x,y,w+26,h+23,9,9,black,4)
        part('LCD',x,y,w+5,h+5,10,4,'080e16')
        part('Shade',x,y-h/2-8,w+26,9,18,14,graphite,3)
    part('Switch plate',518,110,82,186,5,8,grey,3)
    for y,r,c in [(52,16,'b5101e'),(100,13,black),(158,23,'f6df89')]:
        disc(518,y,r+5,7,black)
        disc(518,y,r+2,9,metal)
        disc(518,y,r,21,c,4)
    part('Selector',518,100,10,19,25,9,metal,2)
    part('Radio housing',952,110,88,185,8,15,black,6)
    part('Radio face',952,109,75,172,11,6,grey,3)
    part('Alarm',952,60,66,61,13,5,'89111d')
    for r,d,c in [(24,15,metal),(21,18,black),(8,21,'b5101e')]:
        disc(952,60,r,d,c)
    part('Slot',1032,112,54,175,6,10,black,4)
    part('Latch',1032,95,32,10,14,12,metal,2)
    for x,y,n,m,step,depth in [(858,86,6,8,6,1),(935,102,7,9,6,12),(1421,72,10,9,8,1)]:
        for i in range(n):
            for j in range(m):
                disc(x+i*step+j%2*2,y+j*step,step*.32,depth,'030507',.2)
    for x in [185,479,567,850,901,1001,1067,1383,1534]:
        for y in [21,197]:
            disc(x,y,3.6,7,metal)
            part('Slot',x,y,5,1.2,8,2,black,.1)
    bpy.ops.object.camera_add(location=(0,-3*cos(pitch),3*sin(pitch)),rotation=(pi/2-pitch,0,0))
    scene.camera = bpy.context.object
    scene.camera.data.type = 'ORTHO'
    scene.camera.data.ortho_scale = 1.6
    for pos,power,size in [((-.95,-.55,.65),23,.55),((.8,-.45,.82),16,.6),((0,-1,-.5),7,1.3)]:
        bpy.ops.object.light_add(type='AREA',location=pos)
        lamp = bpy.context.object
        lamp.rotation_euler = (-Vector(pos)).to_track_quat('-Z','Y').to_euler()
        lamp.data.energy,lamp.data.size = power,size
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(series+'-Panel.blend')))
    bpy.ops.render.render(write_still=True)

if __name__ == '__main__':
    for model in ('E235','E233','E231'):
        bake(model)
