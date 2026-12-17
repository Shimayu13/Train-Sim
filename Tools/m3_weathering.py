"""M: non-destructive material pass on the daylight scene. All distances in m."""
import numpy as np
from pathlib import Path

def local_distance(k,xyz,rgb):
    """One signed lateral coordinate per corner, or relative height for columns."""
    faces=xyz.reshape(-1,3,3)
    result=np.full((len(faces),3),4.,dtype='f')
    codes=rgb[::3]
    if k in (10,17):
        active=np.isin(codes,[0x867970] if k==10 else [0x9d978e,0xa59e93,0x99938a,0xada69a])
        edges=np.linalg.norm(np.diff(faces[active,:,:2],axis=1),axis=2)
        first=abs(edges[:,0]-2.46)<.01 if k==10 else edges[:,1]<1
        assert np.all(abs(np.where(first,edges[:,0],edges[:,1])-(2.46 if k==10 else 2.24))<.01)
        result[active]=np.where(first[:,None],[-1,1,1],[-1,1,-1])*(1.23 if k==10 else 1.12)
    elif k==11:
        active=np.isin(codes,[0x99958b,0x929088,0x8d8b83,0x76756f])
        heights=faces[active,:,2]
        result[active]=np.where(np.ptp(heights,axis=1)[:,None]>.4,heights-heights.min(axis=1)[:,None],4.)
    return result.ravel()

def apply(scene):
    for k,name in [(10,'Ballast'),(11,'Station concrete'),(16,'Rail web and foot'),(17,'Concrete sleepers'),(18,'Rail pads'),(19,'Galvanized fittings')]:
        mesh=scene.objects[name].data
        tree=mesh.materials[0].node_tree
        if tree.nodes.get('M wear'):continue
        shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        original=shader.inputs['Base Color'].links[0].from_socket
        link=tree.links.new
        def node(kind,x,y):
            n=tree.nodes.new('ShaderNode'+kind)
            n.location=(x,y)
            return n
        def setvalue(slot,v):
            if isinstance(v,(float,int,tuple)):slot.default_value=v
            else:link(v,slot)
        def math(op,a,b,x,y):
            n=node('Math',x,y)
            n.operation=op
            setvalue(n.inputs[0],a)
            setvalue(n.inputs[1],b)
            return n.outputs[0]
        def smooth(a,lo,hi,x,y):
            n=node('MapRange',x,y)
            n.interpolation_type='SMOOTHSTEP'
            link(a,n.inputs[0])
            n.inputs[1].default_value=lo
            n.inputs[2].default_value=hi
            return n.outputs[0]
        coord=node('TexCoord',-2240,-1100).outputs['Object']
        def noise(scale,z,y):
            v=node('VectorMath',-1960,y)
            v.operation='MULTIPLY'
            v.inputs[1].default_value=(1,1,z)
            link(coord,v.inputs[0])
            n=node('TexNoise',-1710,y)
            link(v.outputs[0],n.inputs[0])
            n.inputs['Scale'].default_value=scale
            n.inputs['Detail'].default_value=3
            return n.outputs[0]
        color=original
        def stain(mask,tint,x,y):
            nonlocal color
            n=node('MixRGB',x,y)
            n.blend_type='MULTIPLY'
            link(mask,n.inputs[0])
            link(color,n.inputs[1])
            n.inputs[2].default_value=(*tint,1)
            color=n.outputs[0]
        if k in (10,11,17):
            verts=np.empty(len(mesh.vertices)*3,'f')
            indices=np.empty(len(mesh.loops),'i')
            paint=np.empty((len(mesh.loops),4),'f')
            mesh.vertices.foreach_get('co',verts)
            mesh.loops.foreach_get('vertex_index',indices)
            mesh.color_attributes['Paint'].data.foreach_get('color_srgb',paint.ravel())
            rgb=np.rint(paint[:,:3]*255).astype('i') @ [65536,256,1]
            values=local_distance(k,verts.reshape(-1,3)[indices],rgb)
            print('WEAR',name,int((values<4).sum()//3),flush=True)
            attr=mesh.attributes.new('M_distance','FLOAT','CORNER')
            attr.data.foreach_set('value',values)
            n=node('Attribute',-1680,-750)
            n.attribute_name='M_distance'
            d=math('ABSOLUTE',n.outputs['Fac'],0,-1420,-700)
        if k in (10,17):
            delta=math('SUBTRACT',d,.567,-1210,-720)
            rail=math('ABSOLUTE',delta,0,-1000,-720)
            band=smooth(rail,.39,.065,-740,-760)
            stain(band,(.69,.43,.28),-450,-780)
            oil=smooth(noise(.74,.22,-1280),.37,.68,-1190,-1200)
            center=smooth(d,.45,.065,-940,-1060)
            stain(math('MULTIPLY',oil,center,-650,-1130),(.26,.245,.22),-200,-800)
        elif k==11:
            streak=smooth(noise(7,.09,-1230),.46,.71,-1180,-1170)
            stain(streak,(.67,.63,.56),-720,-1030)
            stain(smooth(d,.69,.04,-970,-710),(.35,.31,.25),-420,-930)
        else:
            rust=smooth(noise(4 if k==16 else 9,.65,-1200),.34,.67,-1180,-1100)
            stain(rust,{16:(.51,.31,.24),18:(.45,.37,.29),19:(.86,.67,.54)}[k],-650,-1000)
        ao=node('AmbientOcclusion',-230,-1380)
        ao.samples=4
        ao.inputs['Distance'].default_value=.19 if k!=11 else .38
        mix=node('MixRGB',70,-980)
        mix.name='M wear'
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=.67
        link(color,mix.inputs[1])
        link(ao.outputs['AO'],mix.inputs[2])
        link(mix.outputs[0],shader.inputs['Base Color'])

if __name__=='__main__':
    import bpy
    scene=bpy.context.scene
    apply(scene)
    out=Path('Local/M3/Weathering').resolve()
    out.mkdir(parents=True,exist_ok=True)
    scene.camera=scene.objects['Tokaido']
    scene.render.filepath=str(out/'Tokaido.png')
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Ofuna-Weathering.blend'))
