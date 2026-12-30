"""Adapter for mixed polygon scenery. M3 surface IDs and dimensions are shared."""
import sys
from pathlib import Path
import bpy
import numpy as np
from m3_surface import surface_material,setup_render
from m3_weathering import apply_material

resources=Path(__file__).resolve().parents[1]/'Packages/TrainSimKit/Sources/TrainSimGraphics/Resources'
codes=dict(ground=2,river=26,road=29,roof=27,wall=0,tan=0,gray=0,tree=6,
           leaf=6,steel=19,tie=17,ballast=10,cement=11,beam=19,wire=21,edge=12,glass=31,
           crown=15,oxide=16,homes=23,urban=24)
special=dict(crown='c5c3bd',oxide='98614b',homes='d5cfc1',urban='a0a7ac')

e4='--e4' in sys.argv
e3=e4 or '--e3' in sys.argv
detailed=e3 or '--e2' in sys.argv
if detailed:
    codes.update(ceramic=20,pad=18,clip=19)
    special.update(ceramic='d6dbce',pad='4b4038',clip='716052',ballast='867970')

if e3:
    codes.update(shoulder=10,formation=10,tie2=17,tie3=17,tie4=17,tieSide=17,tieEnd=17)
    special.update(shoulder='73675f',formation='645d54',tie='9d978e',tie2='a59e93',
                   tie3='99938a',tie4='ada69a',tieSide='625b54',tieEnd='726d66')

if e4:
    from m453_margin import age
    special.update(duct='91867a',drain='817e72',silt='413b30',cable='353639',
                   clamp='82786d',grass='6d7934',olive='85843a',dry='b29a5c')
    codes.update(duct=11,drain=11,clamp=19)

def materials_for(colors):
    colors.update(special)
    result=[]
    for name,value in colors.items():
        mat=bpy.data.materials.new(name)
        mat.diffuse_color=tuple((c/255)**2.2 for c in bytes.fromhex(value))+(1,)
        k=codes.get(name,30)
        mat['M3_surface']=k
        surface_material(k,mat,resources)
        if k in (10,11,16,17,18,19):apply_material(k,mat.node_tree)
        if e4 and name in ('steel','clip','oxide','clamp','cement','duct','drain','beam'):
            age(mat)
        result.append(mat)
    return result

def corners(mesh,colors,buildings=None):
    # The M3 pack has single-material triangle meshes. Here the same attributes
    # are generated per loop, retaining n-gons, sharp edges and shared vertices.
    keys=list(colors)
    n=len(mesh.polygons)
    ids=np.empty(n,'i')
    mesh.polygons.foreach_get('material_index',ids)
    track=mesh.name.endswith('• track')
    if e3 and mesh.name=='Intertrack formation':
        attr=mesh.attributes.new('M_distance','FLOAT','CORNER')
        attr.data.foreach_set('value',np.full(len(mesh.loops),4,'f'))
        return
    if not (track or buildings or keys.index('edge') in ids or keys.index('cement') in ids):return
    normals=np.empty((n,3),'f')
    mesh.polygons.foreach_get('normal',normals.ravel())
    up=np.abs(normals[:,2])
    if track:
        if e3:
            # Slabs have one top followed by four vertical faces.
            ties=np.flatnonzero(ids==keys.index('tie')).reshape(-1,5)
            rng=np.random.default_rng(sum(mesh.name.encode('utf8')))
            ids[ties[:,0]]=rng.choice([keys.index(k) for k in ('tie','tie2','tie3','tie4')],len(ties))
            ids[ties[:,[1,3]]]=keys.index('tieSide')
            ids[ties[:,[2,4]]]=keys.index('tieEnd')
        rail=ids==keys.index('steel')
        ids[rail]=np.where(up[rail]>.8,keys.index('crown'),keys.index('oxide'))
    mesh.polygons.foreach_set('material_index',ids)
    size=np.empty(n,'i')
    mesh.polygons.foreach_get('loop_total',size)
    idx=np.repeat(np.arange(n),size)
    if track:
        distance=np.full(len(idx),4,'f')
        extra=.184 if mesh.name.startswith('KK') else 0
        dims=[('tie',1.12+extra),('ballast',1.23+extra)] if detailed else [('tie',1.18),('ballast',1.73)]
        if e3:dims.extend((k,1.12+extra) for k in ('tie2','tie3','tie4'))
        for key,half in dims:
            mask=(ids==keys.index(key))&(up>.8)&(size==4)
            distance[mask[idx]]=np.tile([-half,half,half,-half],mask.sum())
        mesh.attributes.new('M_distance','FLOAT','CORNER').data.foreach_set('value',distance)
        return
    v=np.empty((len(mesh.vertices),3),'f')
    vi=np.empty(len(idx),'i')
    mesh.vertices.foreach_get('co',v.ravel())
    mesh.loops.foreach_get('vertex_index',vi)
    p=v[vi]
    if buildings:
        from m3_landscape import wall_uv
        owners=np.repeat(np.arange(len(buildings)),buildings)
        assert len(owners)==n
        starts=np.cumsum(size)-size
        offsets=starts[np.cumsum(buildings)-buildings]
        base=np.minimum.reduceat(p[:,2],offsets)
        heights=np.maximum.reduceat(p[:,2],offsets)-base
        # Pass one corner per row to the same metre-based mapping as M3.
        packed,_=wall_uv(p[:,None,:],normals[idx],owners[idx],base,heights)
        packed=packed.ravel()
        uv=np.column_stack((packed&4095,(packed>>12)&4095))/256
        mesh.uv_layers.new().data.foreach_set('uv',uv.astype('f').ravel())
        walls=(up<.35)&(heights[owners]>2.3)
        ids[walls]=np.where(heights[owners[walls]]<10.8,keys.index('homes'),keys.index('urban'))
        mesh.polygons.foreach_set('material_index',ids)
        return
    if keys.index('cement') in ids:
        low=np.minimum.reduceat(p[:,2],np.cumsum(size)-size)
        distance=np.where(up[idx]<.35,p[:,2]-low[idx],4).astype('f')
        mesh.attributes.new('M_distance','FLOAT','CORNER').data.foreach_set('value',distance)
    if keys.index('edge') in ids:
        mesh.uv_layers.new().data.foreach_set('uv',(p[:,:2]/.06).astype('f').ravel())

def prepare(scene,root):
    setup_render(scene)
    if e3:scene.cycles.samples=10
    scene['M3_finish']='E4' if e4 else 'E3' if e3 else 'E2' if detailed else 'E1'
    dest=root/scene['M3_finish']
    dest.mkdir(exist_ok=True)
    return dest

def render(scene,name):
    # Optional review subset. Cameras are still saved for every viewpoint.
    chosen=[v.partition('=')[2] for v in sys.argv if v.startswith('--views=')]
    if not chosen or name in chosen[-1].split(','):
        bpy.ops.render.render(write_still=True)
