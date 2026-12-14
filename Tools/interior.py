"""Assemble self-contained Blender cabs. X right, Y forward, Z height (metres)."""
import sys
from pathlib import Path
from math import pi, radians, sin, cos
import bmesh
from mathutils import Matrix, Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fascia import bpy, finish, assets, out, black, graphite, grey, metal
T=Matrix.Translation
def scale(x,y,z): return Matrix.Diagonal((x,y,z,1))
def group(label):
    global current
    current=bpy.data.collections.new(label)
    bpy.context.scene.collection.children.link(current)
def move(obj):
    for c in list(obj.users_collection): c.objects.unlink(obj)
    current.objects.link(obj)
    return obj

def append(name,matrix):
    with bpy.data.libraries.load(str(out/(name+'.blend')),link=False) as (src,dst):
        dst.objects=[n for n in src.objects if not n.startswith(('Camera','Area','Light'))]
    objs=[]
    for obj in dst.objects:
        if obj and obj.type in {'MESH','CURVE'}:
            move(obj)
            obj.matrix_world=matrix @ obj.matrix_basis
            objs.append(obj)
    return objs

silver='8999a7'
pale='bac6ce'
blue='1d4168'
def box(label,pos,dims,c=silver,e=.005):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
    o=move(bpy.context.object)
    o.name=label
    o.dimensions=dims
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    finish(o,c,1000*min(e,.48*min(dims)))  # finish expects mm
    return o

def cam(label,pos,target,lens):
    bpy.ops.object.camera_add(location=pos)
    o=move(bpy.context.object)
    o.name=label
    o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    o.data.lens=lens
    o.data.clip_start=.025
    return o

def fold_panel(objects):
    # Keep vertical sections at their original rake. Split each continuous
    # extrusion at the same station, then bend its plan through 22 degrees.
    hinge=-.58+.96*(1.076-.800)
    angle=radians(22)
    bpy.context.view_layer.update()
    for ob in objects:
        world=ob.matrix_world.copy()
        inv=world.inverted()
        xs=[(world @ v.co).x for v in ob.data.vertices]
        if max(xs)<=hinge: continue
        ob.data=ob.data.copy()
        bm=bmesh.new()
        bm.from_mesh(ob.data)
        if min(xs)<hinge:
            bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                plane_co=inv @ Vector((hinge,0,0)),
                plane_no=world.to_3x3().transposed() @ Vector((1,0,0)),dist=1e-6)
        for v in bm.verts:
            pt=world @ v.co
            dx=pt.x-hinge
            if dx>0:
                pt.x=hinge+dx*cos(angle)
                pt.y-=dx*sin(angle)
                v.co=inv @ pt
        bm.normal_update()
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()
        if ob.name.startswith(('Cowling','Panel support','Sun hood','Lip','Visor top','Visor return')):
            assert min(xs)<hinge<max(xs)
            assert any(abs((world @ v.co).x-hinge)<1e-5 for v in ob.data.vertices)

def build(series):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.world=bpy.data.worlds.new('Daylight')
    modern=series in ("E233","E235")
    s.world.color=(.94,.94,.92) if modern else (.72,.82,.98)
    s.render.engine='CYCLES'
    s.cycles.samples=6
    s.cycles.use_denoising=True
    s.render.resolution_x,s.render.resolution_y=1600,960
    s.render.resolution_percentage=100
    s.render.image_settings.color_mode='RGBA'
    group('01 | Structure')
    box('Non-slip floor',(0,.35,-.034),(2.80,2.42,.068),'455360')
    box('Ceiling',(0,.35,2.26),(2.80,2.42,.08),pale)
    box('Front bulkhead',(0,1.545,.535),(2.76,.06,1.07))
    box('Header',(0,1.54,2.055),(2.76,.08,.36))
    box('Front sill',(0,1.50,1.093),(2.70,.11,.05),graphite)
    box('Front capping',(0,1.458,1.873),(2.70,.072,.034),slate)
    # Rear frame has an opening for the inspection camera.
    for side in [-1,1]:
        box('Rear jamb',(side*1.31,-.84,1.11),(.14,.06,2.22))
    box('Rear lintel',(0,-.84,2.12),(2.52,.06,.20))
    post=1.30
    for side in [-1,1]:
        x=side*1.39
        group('02 | '+('Driver wall' if side<0 else 'Assistant wall'))
        box('Wall lower',(x,.88,.6765),(.08,1.28,1.353))
        box('Wall upper',(x,.88,2.018),(.08,1.28,.404))
        box('Corner',(x,1.40,1.586),(.08,.24,.51))
        box('Corner lining',(side*1.33,1.489,1.59),(.088,.086,.60),pale,.016)
        box('Corner bead',(side*1.305,1.451,1.59),(.022,.023,.60),slate,.008)
        box('Door post',(x,.16,1.11),(.08,.16,2.22))
        box('Rear trim',(x,-.775,1.11),(.08,.15,2.22))
        # Glazed sliding door.
        for y in (-.654,.034):
            box('Door stile',(x,y,1.11),(.085,.092,2.22),slate)
        for z,h in [(.46,.92),(2.07,.30)]:
            box('Door skin',(x,-.31,z),(.08,.60,h))
        for z in (.92,1.92):
            box('Door seal',(x,-.31,z),(.09,.62,.036),black)
        for y in (-.61,-.01):
            box('Door seal',(x,y,1.42),(.09,.03,1),black)
        box('Door handle',(1.313*side,-.054,1.12),(.025,.024,.29),metal)
        for z in (.99,1.25):
            box('Support',(1.34*side,-.054,z),(.055,.03,.035),metal)
        box('Side locker',(1.29*side,.38,.60),(.12,.54,1.2))
        for j in range(4):
            z=.27+.235*j
            box('Inset',(1.225*side,.38,z),(.018,.45,.215),slate)
            box('Drawer',(1.214*side,.38,z),(.012,.432,.194))
            box('Pull',(1.20*side,.38,z+.038),(.021,.135,.019),metal)
        box('Door switch',(1.322*side,.142,1.41),(.061,.115,.235),'923931')
        box('Cover',(1.28*side,.142,1.36),(.037,.109,.114),'c57a32')
        append('Window'+series[1:],T((side*.346,0,1.60)) @ scale(side,1,1))
        # Pillar lies along Y, between the side glass and front corner.
        append('Post',T((side*1.346,1.388,1.54)) @ Matrix.Rotation(-side*pi/2,4,'Z') @ scale(.95,1,1.40))
        if series=='E233':
            # Top opening wider by 120 mm per side, tapering continuously to sill.
            for name,y,width,depth,color in [('Front reveal',1.478,.183,.053,pale),
                                             ('Windshield seal',1.447,.023,.022,black)]:
                outer=1.36 if name=='Front reveal' else post-.123
                edge=box(name,(side*(outer-width/2),y,1.495),(width,depth,.77),color,.004)
                for v in edge.data.vertices:
                    if name=='Windshield seal' or side*v.co.x<0:
                        v.co.x+=side*.12*(v.co.z/.77+.5)
                edge.data.update()
        else:
            box('Windshield seal',(side*post,1.51,1.5),(.04,.039,.81),black)
    group('03 | Roof and lighting')
    append('Blind',T((-.25,1.437,1.95)) @ scale(1.67,1,1.55))
    box('Radio',(.91,1.414,1.825),(.381,.13,.161),graphite,.016)
    for i in range(5): box('Radio vent',(1.015,1.344,1.79+.013*i),(.095,.005,.006),grey)
    for side in [-1,1]:
        x=side*.94
        box('Light rail',(x,.38,2.19),(.137,1.91,.064),slate)
        lamp=box('Diffuser',(x,.38,2.15),(.102,1.85,.029),'fff9e7')
        mat=lamp.data.materials[0]
        bs=mat.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Emission Color'].default_value=(1,.96,.88,1)
        bs.inputs['Emission Strength'].default_value=2
        bpy.ops.object.light_add(type='AREA',location=(x*.79,.32,2.11))
        light=move(bpy.context.object)
        light.data.energy=33
        light.data.shape='RECTANGLE'
        light.data.size=.18
        light.data.size_y=1.68
    box('Vent duct',(0,.39,2.16),(.40,2.13,.125),pale,.017)
    for i in range(32):
        for x in (-.096,.096):
            box('Louvre',(x,-.5+.057*i,2.096),(.15,.012,.008),grey)
    if modern:
        # Sloped shoulders from the high roof bays down to the central duct.
        for side in (-1,1):
            for x,z,w,h,angle in [(.29,2.169,.22,.038,31),
                                   (1.193,2.148,.351,.041,-23)]:
                box('Roof shoulder',(side*x,.36,z),(w,2.16,h),pale,.009).rotation_euler.y=-side*radians(angle)
            box('Forward soffit',(side*.72,1.35,2.15),(.72,.268,.043),pale,.008).rotation_euler.x=-.51
            box('Light channel',(side*.94,.38,2.198),(.17,2.04,.043),silver,.009)
            box('Duct edging',(side*.195,.39,2.095),(.014,2.115,.014),metal)
        # Paired inspection hatches above the windscreen and suspended housing.
        for side in (-1,1):
            x=side*1.04
            box('Inspection hatch',(x,1.489,2.065),(.264,.022,.231),pale)
            for dx in (-.061,.061):
                for j in range(4):
                    box('Hatch slot',(x+dx,1.476,2.136-.019*j),(.084,.006,.009),grey)
                box('Hatch hinge',(x+dx,1.472,1.959),(.046,.014,.012),metal)
            box('Ceiling seam',(side*.48,1.497,2.06),(.004,.009,.31),grey)
            box('Duct outlet',(side*.201,.79,2.157),(.01,.41,.087),black)
            for j in range(9):
                box('Outlet vane',(side*.208,.61+j*.045,2.157),(.015,.009,.085),slate)
            box('Hanger',(side*.19,1.214,2.037),(.021,.041,.13),metal)
            box('Wall appliance',(side*1.266,1.08,1.976),(.113,.20,.134),silver,.012)
        box('Suspended case',(0,1.219,1.984),(.406,.19,.085),silver,.008)
        box('Case underside',(0,1.219,1.929),(.389,.18,.03),graphite)
        for x in (-.17,-.063,.063,.17):
            box('Fastener',(x,1.121,1.99),(.009,.007,.009),metal)
    group('04 | Continuous worktop')
    body=append('Desk235' if modern else 'Desk',T((-.14,.68,1.15)) @ scale(.94,1,1))
    for ob in body:
        if ob.name.startswith(('Cabinet','Drawer','Locker door','Handle recess','Mount')):
            bpy.data.objects.remove(ob,do_unlink=True)
        elif ob.get('controls'):
            ob.location.x-=.162
            if ob.name.startswith(('Controller','Detent','Notch','Reverse')):
                ob.location.x-=.17
            if modern:
                if ob.name.startswith(('Receiver','Cradle','Cable')):
                    ob.location.x-=.36
                elif not ob.name.startswith(('Controller','Detent','Notch','Reverse')):
                    ob.location.x-=.19
    if modern:
        # Flexible lead from the near end of the handset over the front edge.
        lead=bpy.data.curves.new('Handset flex','CURVE')
        lead.dimensions='3D'
        lead.bevel_depth=.003
        lead.bevel_resolution=3
        path=lead.splines.new('POLY')
        pts=[(-.026,.46,1.176),(-.029,.31,1.165),(-.029,.27,1.159)]
        for i in range(481):
            t=i*pi/10
            pts.append((-.043+.014*cos(t),.267+.014*sin(t),1.145-.33*i/480))
        pts.extend([(-.029,.27,.80),(-.029,.32,.80)])
        path.points.add(len(pts)-1)
        for pt,v in zip(path.points,pts): pt.co=(*v,1)
        flex=bpy.data.objects.new('Coiled handset lead',lead)
        current.objects.link(flex)
        finish(flex,black,0)
    for x,w in [(-1.162,.375),(.525,1.62)]:
        box('Lower cabinet',(x,.91,.55),(w,1.12,1.10))
    for x,w in [(-1.16,.31),(-.06,.36),(.397,.51),(.988,.58)]:
        box('Door gasket',(x,.346,.53),(w,.022,.96),graphite)
        box('Cabinet door',(x,.327,.53),(w-.012,.023,.948),silver,.009)
        box('Catch',(x,.307,.885),(.066,.025,.023),metal)
        if modern:
            for z in (.19,.78):
                box('Hinge',(x-w/2+.018,.308,z),(.015,.018,.085),metal)
            if x<.5:
                box('Access seam',(x,.313,.527),(w-.023,.007,.004),grey)
            if x==.397:
                box('Breaker surround',(x,.305,.74),(.32,.024,.316),metal)
                box('Smoked cover',(x,.288,.74),(.282,.014,.274),'312f31')
                for dx in (-.092,.092):
                    box('Clip',(x+dx,.277,.861),(.063,.012,.018),metal)
                box('ID plate',(x,.277,.748),(.094,.004,.022),'cbb984')
            continue
        for i in range(6):
            box('Vent',(x,.313,.21+.024*i),(w*.65,.01,.011),slate)
    box('Footrest',(-.65,.845,.11),(.56,.35,.065),black,.02)
    box('Apron',(0,.38,1.111),(2.70,.082,.065),silver,.012)
    support=box('Panel support',(-.528,1.035,1.157),(1.357,.336,.045),graphite,.014)
    backing=box('Panel backing',(-.528,1.122,1.233),(1.35,.14,.159),grey,.017)
    group('05 | Master controller')
    box('Lever',(-.795,.713,1.195),(.024,.032,.090),metal).rotation_euler.x=-.22
    append('Grip',T((-.795,.736,1.239)) @ scale(1.38,1.28,1.32))
    group('06 | Instrument panel')
    face=T((-.58,.978,1.278)) @ scale(.96,.96,.96)
    panel=append(series+'-Panel',face)
    bpy.context.view_layer.update()

    # Fit all three monitors flush before bending the housing and its hardware.
    for ob in list(panel):
        if ob.name.startswith(('Recess','Gasket','LCD','Shade')) and abs(ob.location.x+.667)<.015:
            copy=ob.copy()
            current.objects.link(copy)
            copy.matrix_world=T((.515*.96,0,0)) @ ob.matrix_world
            panel.append(copy)
    # Fold the entire visor at the same station as the right LCD.
    visor=[ob for ob in panel if ob.name.startswith(('Sun hood','Lip'))]
    # UVs belong to the flat display before folding, so the labels follow it.
    for screen in [o for o in panel if o.name.startswith('LCD')]:
        screen.data=screen.data.copy()
        mesh=screen.data
        uv=mesh.uv_layers.new(name='LCD coordinates')
        w=max(v.co.x for v in mesh.vertices)
        h=max(v.co.z for v in mesh.vertices)
        for loop in mesh.loops:
            v=mesh.vertices[loop.vertex_index].co
            uv.data[loop.index].uv=(.5+.5*v.x/w,.5+.5*v.z/h)
        mesh.uv_layers.active=uv
        uv.active_render=True
    visor.sort(key=lambda obj: obj.name != 'Sun hood')
    crown=box('Upper fascia',(-.528,1.068 if series=='E235' else 1.045,visor[0].location.z+.021),
              (1.348,.066,.082),graphite,.006)
    hood=next(ob for ob in visor if ob.name.startswith('Sun hood'))
    for ob in visor:
        ob.location.y-=.105
        ob.location.z+=.065
    top=box('Visor top',(hood.location.x,hood.location.y+.086,hood.location.z),
        (hood.dimensions.x,.173,.018),black,.006)
    lip=box('Visor return',(hood.location.x,hood.location.y+.125,hood.location.z-.019),
        (hood.dimensions.x,.087,.033),graphite,.004)

    if modern:
        # Lower ledge and vertical returns terminate the hood outside the LCDs.
        panel.append(box('Lower hood',(hood.location.x,.872,1.179),
                         (hood.dimensions.x,.083,.019),black,.006))
        for side in (-1,1):
            x=hood.location.x+side*(hood.dimensions.x/2-.009)
            cheek=box('Hood end',(x,.952,(hood.location.z+1.178)/2),
                      (.018,.17,hood.location.z-1.178),graphite,.006)
            for v in cheek.data.vertices:
                v.co.y+=.085*v.co.z/(hood.location.z-1.178)
            cheek.data.update()
            panel.append(cheek)
    fold_panel(panel+[support,backing,crown,top,lip])
    screens=sorted([o for o in current.objects if o.name.startswith('LCD')],key=lambda o:o.location.x)
    assert len(screens)==3,len(screens)
    for ob,label in zip(screens,['Speed','Service','Status']):
        ob.name='LCD '+label
        tex=bpy.data.images.load(str(Path(__file__).resolve().parent/'Displays'/(series+'-LCD'+str(screens.index(ob))+'.png')))
        tex.pack()
        mat=bpy.data.materials.new(label+' display')
        mat.use_nodes=True
        n=mat.node_tree.nodes
        link=mat.node_tree.links.new
        uv=n.new('ShaderNodeTexCoord')
        sep=n.new('ShaderNodeSeparateXYZ')
        xy=n.new('ShaderNodeCombineXYZ')
        link(uv.outputs['UV'],sep.inputs[0])
        link(sep.outputs['X'],xy.inputs['X'])
        link(sep.outputs['Y'],xy.inputs['Y'])
        image=n.new('ShaderNodeTexImage')
        image.image=tex
        link(xy.outputs[0],image.inputs['Vector'])
        emission=n.new('ShaderNodeEmission')
        link(image.outputs[0],emission.inputs[0])
        link(emission.outputs[0],n.get('Material Output').inputs['Surface'])
        ob.data=ob.data.copy()
        ob.data.materials.clear()
        ob.data.materials.append(mat)
    group('07 | Seats')
    for x,y,z in [(-.65,-.066,.591),(.86,-.345,.49)]:
        box('Seat pedestal',(x,y,z/2),(.14,.18,z),grey,.021)
        box('Floor plate',(x,y,.028),(.39,.38,.055),metal)
        box('Seat pan',(x,y,z),(.478,.445,.064),slate,.022)
        box('Upholstery',(x,y,z+.069),(.465,.435,.107),blue,.046)
        box('Seat back',(x,y-.208,z+.313),(.471,.095,.448),blue,.043).rotation_euler.x=.11
        for side in [-1,1]:
            box('Seat frame',(x+side*.237,y-.182,z+.143),(.026,.063,.31),metal)
            box('Armrest',(x+side*.237,y-.05,z+.275),(.045,.31,.045),graphite,.016)
    if modern:
        box('Backrest trim',(-.65,-.315,1.089),(.291,.018,.047),graphite,.008)
        box('Backrest plate',(-.65,-.326,1.089),(.081,.006,.028),metal)
    group('08 | Cameras')
    driver=cam('Driver',(-.65,0,1.60),(-.65,1,1.39),16)
    s.camera=cam('Overview',(0,-1.03,1.55),(0,1.4,1.18),13)
    s.camera.data.clip_start=.255
    s.render.filepath=str(assets/(series+'Interior.png'))
    assert all(tex.packed_file for tex in bpy.data.images if tex.source=='FILE')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(series+'-Cab.blend')),compress=True)
    bpy.ops.render.render(write_still=True)
    s.camera=driver
    s.render.filepath=str(assets/(series+'-Driver.png'))
    bpy.ops.render.render(write_still=True)
slate='536375'
for series in ('E235','E233','E231'):
    if '--' not in sys.argv or series in sys.argv[sys.argv.index('--')+1:]:
        build(series)
