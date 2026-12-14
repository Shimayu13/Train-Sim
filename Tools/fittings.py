"""Blender 4.4. Design coordinates in mm, depths positive toward the camera."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fascia import bpy, finish, assets, out, black, graphite, grey, metal, Vector, pi, radians
from math import sin,cos
silver, ivory, slate = '97a7b3','cdd2cf','526370'

def xyz(x,y,d):
    cx,cy = (1050,70) if model == desk else (W/2,H/2)
    return Vector(((x-cx)*.001,-d*.001,(cy-y)*.001))

def block(name,x,y,w,h,d,t,c,e=2,angle=0,slope=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=xyz(x,y,d))
    ob=bpy.context.object
    ob.name=name
    ob.dimensions=(w*.001,t*.001,h*.001)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    ob.rotation_euler=(-radians(slope),radians(angle),0)
    finish(ob,c,min(e,w*.49,t*.49,h*.49))

def rod(a,b,r,c,name='Rod'):
    start,end=xyz(*a),xyz(*b)
    v=end-start
    bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=r*.001,depth=v.length,location=(start+end)/2)
    ob=bpy.context.object
    ob.name=name
    ob.rotation_euler=v.to_track_quat('Z','Y').to_euler()
    finish(ob,c,min(r*.3,2))

def bolt(x,y,d,r=3):
    rod((x,y,d),(x,y,d+2),r,metal,'Fastener')
    block('Slot',x,y,r*1.4,1,d+2,1,black,.2,22)

def cord(points,r):
    cu=bpy.data.curves.new('Lead','CURVE')
    cu.dimensions='3D'
    cu.bevel_depth=r*.001
    cu.bevel_resolution=3
    line=cu.splines.new('POLY')
    line.points.add(len(points)-1)
    for pt,val in zip(line.points,points):
        pt.co=(*xyz(*val),1)
    ob=bpy.data.objects.new('Cable',cu)
    bpy.context.collection.objects.link(ob)
    finish(ob,black,0)

def desk():
    # One continuous top and bullnose across both displays.
    block('Cabinet',1390,-80,2780,456,-308,544,slate,22)
    block('Shadow reveal',1390,-80,2790,461,-36,12,graphite,5)
    block('Aluminium worktop',1390,-80,2800,472,-20,26,silver,7)
    block('Window trim',1390,-308,2780,12,-2,14,slate,5)
    block('Edge',1015,24,2030,8,-5,7,slate,3)
    assistant235() if name == 'Desk235' else assistant()
    base = set(bpy.data.objects)
    for x in (485,906,1100,1505,1870):
        block('Panel joint',x,85,1.6,108,-6,2,slate,.5)
        for y in (37,117): bolt(x+8,y,-6)
    block('Controller flange',680,73,322,79,0,12,graphite,5)
    block('Controller gate',709,74,54,68,7,5,black)
    block('Detent scale',753,74,37,67,7,6,grey)
    for i in range(-8,6):
        block('Notch',753,69+i*4.35,27,3,11,2,'b74b32' if i<0 else '399268' if i else ivory,.5)
    block('Reverse slot',585,71,37,55,7,4,black)
    rod((585,78,9),(585,48,43),6,metal)
    rod((585,48,42),(585,48,64),13,black)
    for x in (538,823):
        for y in (43,102):bolt(x,y,6)
    block('Palm rest',856,174,897,74,20,54,black,22)
    block('Recess',1230,68,221,55,1,15,slate,6)
    block('Inset',1230,68,205,43,9,5,black,4)
    block('Bracket',1230,81,34,35,29,43,graphite,5)
    rod((1149,59,50),(1310,59,50),15,black,'Handhold')
    for x in (932,1046,1400,1455):
        rod((x,71,0),(x,71,8),15,metal)
        rod((x,71,8),(x,71,17),10,'e4b547' if x==932 else graphite)
    for j in range(4):
        x=1350+32*j
        block('Key mount',x,45,25,30,2,11,black)
        block('Toggle',x,36,14,24,17,28,ivory if j==2 else graphite,3,slope=25)
    block('Cradle',1610,77,219,61,7,32,slate,10,17)
    for x,y in [(1544,65),(1674,105)]:
        block('Receiver cup',x,y,64,41,25,43,grey,13,17)
        block('Receiver end',x,y-7,69,37,39,32,ivory,12,17)
    block('Receiver',1609,78,182,27,48,36,ivory,12,17)
    cord([(1692+i*.55+7*sin(i*.57),109+i+3*cos(i*.57),44+6*cos(i*.57)) for i in range(60)],3)

    for ob in set(bpy.data.objects)-base: ob['controls'] = True

def handle():
    block('Boss',51,20,32,24,0,35,graphite,7)
    rod((9,16,22),(93,16,22),15,black,'Master grip')
    rod((88,16,22),(96,16,22),12,metal)
    for x in (14,19,24,76,81):
        rod((x,16,22),(x+2,16,22),15.4,graphite)

def assistant235():
    # Rear-facing reference photo viewed from behind the driver. Keep the
    # centre clear; move the equipment to the sill and the rail to the near edge.
    block('Side cabinet',2825,-72,86,490,35,85,silver,12)
    block('Side gasket',2820,-72,94,494,82,10,graphite,4)
    block('Side sill',2820,-72,100,498,95,18,silver,8)
    rod((2775,-295,7),(2775,156,7),7,slate)
    for y in (-206,-96,14,124):
        block('Side locker',2776,y,11,103,38,68,slate,4)
        block('Access plate',2769,y,5,96,38,61,silver,2)
        rod((2764,y-17,52),(2764,y+17,52),3,metal)
    for x in (362,2480):
        block('Window equipment',x,-181,142,63,39,92,silver,7)
        block('Gasket',x,-181,144,65,85,7,slate,3)
        block('Cover',x,-181,146,67,93,12,silver,5)
        block('Inspection plate',x,-148,67,4,46,46,grey,2)
        for dx in (-53,53): bolt(x+dx,-181,99)
    for x in (2448,2512):
        block('Lid bracket',x,-181,12,16,114,36,metal,3)
    block('Hinged lid',2480,-184,167,64,151,12,ivory,4,slope=-22)
    rod((2450,-147,40),(2450,-132,40),12,graphite,'Selector')
    block('Service hatch',2370,-87,374,88,-3,10,slate,4)
    block('Inset panel',2370,-87,363,80,2,5,'abb6bc',2)
    for j in range(7):
        block('Vent',2265+34*j,-87,5,52,5,2,grey,.8)
    block('Rail recess',2300,96,624,39,-2,12,graphite,5)
    for x in (2010,2590):
        block('Handle socket',x,96,24,30,13,40,slate,7)
    rod((2010,96,34),(2590,96,34),10,metal,'Grab rail')
    for x in (1970,2400):
        block('Locker door',x,150,422,12,-218,355,silver,5)
        bolt(x,114,-7,6)

def assistant():
    # Rounded return along the side wall, with a recessed trim strip.
    block('Window return',2820,-58,94,510,53,125,silver,17)
    block('Corner fillet',2763,-65,35,487,5,30,slate,12)
    rod((2753,-293,17),(2753,163,17),6,metal)
    block('Side sill',2832,-60,114,517,119,26,slate,10)
    for y in (-240,-90,60):
        rod((2771,y,63),(2776,y,63),6,metal)

    block('Equipment case',2450,-203,178,72,34,82,silver,10)
    block('Cap',2450,-203,182,74,81,17,slate,7)
    for x in (2390,2510):bolt(x,-203,89)
    block('Chart surround',2335,-101,344,117,0,15,slate,7)
    block('Chart glass',2335,-101,326,103,8,4,'748a9b')
    for i in range(12):
        block('Guard',2180+28*i,-101,4,99,13,5,metal,1)
    for y in (-133,-69):rod((2175,y,17),(2495,y,17),3,metal)
    block('Inset',2225,-8,374,52,0,14,graphite,6)
    rod((2060,-8,40),(2390,-8,40),11,metal,'Grab rail')
    for x in (2060,2390):
        block('Rail support',x,-8,30,41,15,52,slate,8)
    for x in (2050,2420):
        for y in (88,136):bolt(x,y,-7,5)
    for x in (1970,2400):
        block('Drawer',x,150,421,12,-224,341,'718493',6)
        block('Handle recess',x,158,178,6,-128,48,graphite,3)
        rod((x-71,164,-128),(x+71,164,-128),8,metal)
        for end in (x-71,x+71):block('Mount',end,160,16,13,-128,18,metal,3)

def pillar():
    block('Post',65,250,132,510,-26,46,silver,8)
    for x,w,c in [(7,14,black),(16,5,metal),(113,18,slate),(126,8,graphite)]:
        block('Glazing channel',x,250,w,510,0,18,c,3)
    block('Intercom',65,220,39,106,15,36,graphite,6)
    block('Face',65,220,34,99,34,6,slate,3)
    for i in range(11):block('Grille',65,185+i*4,24,2,38,2,black,.6)
    rod((65,250,37),(65,250,44),7,black)
    cord([(65+16*sin(t),270+30*sin(t/2),26) for t in [i*pi/24 for i in range(49)]],2)
    for y in (90,356,454):bolt(96,y,-3,4)

def blind():
    block('Valance',520,39,1042,80,-15,50,slate,9)
    rod((4,70,16),(1036,70,16),18,graphite)
    block('Shade',520,89,1008,9,24,9,grey,3)
    for x in (26,259,781,1014):
        block('Clip',x,67,24,20,32,13,metal,4)
        bolt(x,67,39)

for name,W,H,model in [('Desk235',3400,700,desk),('Desk',3400,700,desk),('Grip',104,36,handle),('Post',130,500,pillar),('Blind',1040,96,blind)]:
    if "--" in sys.argv and name not in sys.argv[sys.argv.index("--")+1:]: continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.world=bpy.data.worlds.new('Fill')
    s.world.color=(.43,.52,.64)
    s.render.engine='CYCLES'
    s.cycles.samples=8
    s.cycles.use_denoising=True
    s.render.film_transparent=True
    s.render.resolution_x,s.render.resolution_y=W*2,H*2
    s.render.resolution_percentage=100
    s.render.image_settings.color_mode='RGBA'
    s.render.filepath=str(assets/(name+'.png'))
    model()
    bpy.ops.object.camera_add(location=(0,-3,0),rotation=(pi/2,0,0))
    s.camera=bpy.context.object
    s.camera.data.type='ORTHO'
    s.camera.data.ortho_scale=max(W,H)*.001
    if model == desk:
        # Rotate the plan into world XY. +Y is forward; Z is height above the desk.
        from mathutils import Matrix
        plan=Matrix.Rotation(-pi/2,4,'X') @ Matrix.Diagonal((1,.6,2.2,1))
        for obj in list(s.objects):
            if obj==s.camera: continue
            # Apply after local rotations to preserve the oblique telephone footprint.
            obj.data.transform(plan @ obj.matrix_world)
            obj.matrix_world=Matrix.Identity(4)
        pitch=radians(27)
        distance=1.35
        s.camera.location=(.05,-distance*cos(pitch),distance*sin(pitch))
        s.camera.rotation_euler=(pi/2-pitch,0,0)
        cam=s.camera.data
        cam.type='PERSP'
        cam.sensor_fit='HORIZONTAL'
        cam.lens=36*distance/3.4
        cam.shift_x=.6/3.4
        cam.shift_y=-.02/3.4
        s.cycles.samples=5
    for pos,power,size in [((-.95,-.55,.65),23,.55),((.8,-.45,.82),16,.6),((0,-1,-.5),7,1.3)]:
        bpy.ops.object.light_add(type='AREA',location=pos)
        lamp=bpy.context.object
        lamp.rotation_euler=(-Vector(pos)).to_track_quat('-Z','Y').to_euler()
        lamp.data.energy,lamp.data.size=power,size
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')))
    if 'CONTROLS_ONLY' not in sys.argv:
        bpy.ops.render.render(write_still=True)
    if name == "Desk":
        # Transparent foreground at y=160..240, with exactly the same optical centre.
        for ob in s.objects:
            if ob.type in {'MESH','CURVE'} and not ob.get('controls'):
                ob.hide_render=True
        s.render.resolution_x,s.render.resolution_y=3200,160
        cam.lens=36*distance/1.6
        cam.shift_x=.1/1.6
        cam.shift_y=.05/1.6
        s.render.filepath=str(assets/'Controls.png')
        bpy.ops.render.render(write_still=True)
