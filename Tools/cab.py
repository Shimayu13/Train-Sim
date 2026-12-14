"""Run with Blender 4.4 -b --factory-startup -P Tools/cab.py. Units: metres."""
import bpy
from math import pi, radians, sin, cos
from pathlib import Path
from mathutils import Vector

out = Path(__file__).resolve().parents[1] / 'Local' / 'Cab'
out.mkdir(parents=True, exist_ok=True)
eye = (-.65, 0, 1.60)  # provisional
steel, trim, glass, light = '8596a5','202937','091423','cad7de'

def box(name, pos, size, color=steel, bevel=.005, tilt=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.rotation_euler.x = tilt
    if bevel:
        m = obj.modifiers.new('Edge', 'BEVEL')
        m.width, m.segments = min(bevel,min(size)*.45), 3
    if color not in bpy.data.materials:
        mat = bpy.data.materials.new(color)
        mat.diffuse_color = (*[(int(color[i:i+2],16)/255)**2.2 for i in (0,2,4)],1)
    obj.data.materials.append(bpy.data.materials[color])
    return obj

def camera(name, location, rotation):
    bpy.ops.object.camera_add(location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.data.sensor_fit = 'HORIZONTAL'
    return obj

def build(series):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.world = bpy.data.worlds.new('Sky')
    s.world.color = (.55,.65,.8)
    s.render.engine = 'CYCLES'
    s.cycles.samples = 5
    s.cycles.use_denoising = True
    s.render.film_transparent = True
    s.render.resolution_x, s.render.resolution_y = 2500, 1250
    s.render.resolution_percentage = 60
    s.render.image_settings.color_mode = 'RGBA'
    s.render.filepath = str(out / (series+'.png'))
    s.camera = cam = camera('Driver', eye, (pi/2,0,0))
    cam.data.lens = 36*945/2500
    cam.data.shift_x = (1250-700)/2500
    cam.data.shift_y = (380-625)/2500
    plan = camera('Plan', (0,.37,5), (0,0,0))
    plan.data.type = 'ORTHO'
    plan.data.ortho_scale = 5.6
    bpy.ops.object.light_add(type='AREA', location=(0,1.3,2.15))
    lamp = bpy.context.object
    lamp.data.energy, lamp.data.size = 55, 1.7
    lamp.rotation_euler.x = -.65
    box('Floor',(0,.37,-.025),(2.7,2.30,.05),trim)
    box('Partition',(0,-.8,1.1),(2.7,.04,2.2))
    post = 1.18 if series=='E231' else 1.13
    for sign in [-1,1]:
        x = 1.37*sign
        box('Pillar',(sign*(post+1.35)/2,1.52,1.1),(1.35-post,.06,2.2))
        for y,w in [(-.27,1.02),(1.445,.15),(.805,.024)]:
            box('Side post',(x,y,1.1),(.04,w,2.2),trim if w<.03 else steel)
        box('Side wall',(x,.37,.6765),(.04,2.3,1.353))
        box('Lintel',(x,.37,2.008),(.04,2.3,.384))
        for z in (1.353,1.816):
            box('Seal',(x-sign*.02,.805,z),(.025,1.15,.028),trim)
    box('Blind',(0,1.47,2.035),(2*post,.13,.32),'48586a',.023)
    box('Sill',(0,1.55,.594),(2*post,.06,1.188))
    box('Seat',(-.65,-.08,.54),(.51,.5,.16),'233e58',.065)
    box('Back',(-.65,-.32,.91),(.51,.12,.84),'233e58',.05)
    h = .88 if series=='E235' else 1.005
    box('Assistant locker',(.86,.99,h/2),(.98,1.04,h))
    box('Assistant worktop',(.865,.99,h-.018),(.98,1.06,.036),light)
    box('Rail',(.87,.45,h-.05),(.75,.04,.04),steel,.018)
    existing = set(bpy.data.objects)
    box('Console',(-.485,.98,.54),(1.73,1.07,1.08))
    box('Desk',(-.485,.63,1.06),(1.73,.65,.055),light,.02)
    box('Wrist rest',(-.74,.33,1.09),(1.17,.09,.08),trim,.03)
    angle = radians(40 if series=='E235' else 25)
    # Front face tilted back. Local v runs up the face, d points toward driver.
    def panel(name,x,v,d,w,height,color,depth=.006):
        y = .82 + v*sin(angle)-d*cos(angle)
        z = 1.41 + v*cos(angle)+d*sin(angle)
        return box(name,(x,y,z),(w,depth,height),color,.004,-angle)
    length = .36/cos(angle)
    panel('Fascia',-.485,-length/2,-.04,1.73,length,trim,.08)
    for i,x in enumerate((-.99,-.438,.104)):
        panel('Bezel',x,-.18,.01,.442,.307,'11161e',.02)
        panel('LCD',x,-.18,.023,.398,.263,glass)
        if i==0:
            for cx in ([x-.096,x+.096] if series!='E233' else [x+.096]):
                for n in range(29):
                    a = radians(-130+n*260/28)
                    panel('Tick',cx+.082*sin(a),-.19+.082*cos(a),.029,.005,.011,light)
            if series=='E233':
                for dx in (-.14,-.075):
                    panel('Pressure',x+dx,-.185,.029,.017,.17,light)
        else:
            for j in range(10):
                panel('Status',x-.162+.036*j,-.25,.028,.032,.025,'71bbc8' if j in (1,2) else steel)
            panel('Header',x,-.09,.028,.36,.023,'44607a')
    for j,col in enumerate(('c42b32',steel,'f4df92')):
        panel('Switch',-.715,-.09-j*.091,.026,.05,.053,col,.04)
    for x in (-1.04,-.18):
        box('Slot',(x,.48,1.09),(.25,.24,.012),trim)
        box('Shaft',(x,.48,1.15),(.036,.036,.125))
        box('Grip',(x,.48,1.22),(.185,.058,.055),'15191f',.025)
    for j in range(5):
        box('Key',(.025+j*.049,.477,1.11),(.034,.056,.047),trim)
    # Provisional footprint, independent of equipment height and tilt.
    for obj in set(bpy.data.objects)-existing:
        obj.location.x = -.98 + (obj.location.x+1.35)*.78
        obj.scale.x *= .78
        obj.location.y += .21
        if obj.name == 'Console':
            obj.location.y -= .105
            obj.scale.y *= .80
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(series+'.blend')))
    bpy.ops.render.render(write_still=True)

for series in ('E235','E233','E231'):
    build(series)
