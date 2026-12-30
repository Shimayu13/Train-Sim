"""Export only A4 replacement meshes with the M3A4 vertex layout."""
import bpy,sys,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from route_sections import verify_piers
root=Path('Local/M453')
roads='--crossings' in sys.argv
station='--station' in sys.argv
piers='--piers' in sys.argv
detail='--detail' in sys.argv
stage=Path('Local/M46/Roads' if roads else 'Local/M46/A5' if station else 'Local/M46/A4c' if piers else 'Local/M46/A4b' if detail else 'Local/M46/A4')
name='Totsuka-HigashiTotsuka.blend'
t=np.loadtxt(root/'tokaido.csv',delimiter=',',skiprows=1)
axis=t[:,2]+.65*t[:,1]
mode=sys.argv[-1]
north_side='--north' in sys.argv
if north_side:
    name='HigashiTotsuka-Hodogaya.blend'
    root=root/'C'
bpy.ops.wm.open_mainfile(filepath=str(((root/'E4' if mode=='old' else stage)/name).resolve()))
# A4 updated the YD rails but left the original bed triangles installed.
legacy=detail and mode=='old'
for channel in (0,1):
    with (stage/f'{mode}{channel}.bin').open('ab' if north_side else 'wb') as f:
        for obj in list(bpy.context.scene.objects):
            if obj.type!='MESH' or obj.hide_render:continue
            if roads:
                if not (obj.name in ('National Route 1','Terrain • DEM5A','A4 civil','TU • portals','A4 footbridges')
                        or obj.name.endswith(' • bridges')):continue
            elif station:
                if not (obj.name.startswith('Higashi-Totsuka') or obj.name=='TU • portals'
                        or (north_side and obj.name in ('FU • track','FD • track','FU • contact','FD • contact'))):continue
            elif piers:
                if obj.name!='YD • bridges':continue
            elif detail:
                if obj.name not in ('TU • portals','OSM buildings','A4 civil','A4 ground',
                                    'Intertrack formation','Totsuka continuous lower formation'):continue
            elif not (obj.name.endswith(' • portals') or obj.name in
                    ('YD • bridges','YD • track','YD • contact','A4 scenery')):continue
            if channel!=int(obj.name.endswith((' • track',' • contact')) or obj.name.startswith('Terrain') or obj.name in ('A4 ground','Intertrack formation')):continue
            mesh=obj.data
            if legacy and obj.name in ('Totsuka continuous lower formation','Intertrack formation'):
                with bpy.data.libraries.load(str((stage/'baseline.blend').resolve())) as (src,dst):
                    dst.meshes=[obj.name]
                mesh=dst.meshes[0]
            v=np.empty((len(mesh.vertices),3),'f')
            mesh.vertices.foreach_get('co',v.ravel())
            if obj.name=='YD • bridges':verify_piers(v,json.loads(mesh['support_checks']))
            size=len(mesh.loop_triangles)
            ix=np.empty((size,3),'i')
            mesh.loop_triangles.foreach_get('vertices',ix.ravel())
            ids=np.empty(size,'i')
            mesh.loop_triangles.foreach_get('material_index',ids)
            def code(m):
                rgb=np.rint(np.array(m.diffuse_color[:3])**(1/2.2)*255).astype(int)
                return int(m.get('M3_surface',0))<<24|int(rgb@[65536,256,1])
            a=np.empty((size,3,4),'<u4')
            a.view('<f4')[:,:,:3]=v[:,[0,2,1]][ix]
            a[:,:,3]=np.array([code(m) for m in mesh.materials],'<u4')[ids,None]
            if obj.name=='OSM buildings':
                from m46_a4_detail import facade
                facade(a,mesh,v,ix,mode=='new')
            north=(a.view('<f4')[:,:,2]+.65*a.view('<f4')[:,:,0]).mean(axis=1)
            lo,hi=((9500,9950) if north_side else (9250,9500)) if station else (5400,9500)
            if roads:lo,hi=5350,9500
            a[(north>=axis[lo])&(north<axis[hi])].tofile(f)
            print(obj.name,size)
