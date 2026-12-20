"""Run once per studio .blend with bpy 5.3, before m3_repack_traffic.py."""
import re
import sys
from pathlib import Path
from bisect import bisect
import numpy as np
import bpy
from m3_stock import CENTRES
from m3_commuter import PROFILES
from m3_stock_finish import align_shell

source=Path(sys.argv[1])
series={'E231':'231','E233-3000':'233-3000','E233-Commuter':'233-1000',
        'E233-Commuter-2':'233-6000','E235':'235-1000'}[source.parent.name]
centres=PROFILES[series][0] if series in PROFILES else CENTRES
bounds=[(a+b)/2 for a,b in zip(centres,centres[1:])]
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
owners={}
if series=='235-1000':
    coll=bpy.data.collections['横須賀・総武快速線 ｜ J-12 + F-12']
    cars=sorted((o for o in coll.objects if o.type=='EMPTY' and o.instance_collection),
                key=lambda o:o.matrix_world.translation.y)
    assert len(cars)==len(centres)
    owners={o.name:i for i,o in enumerate(cars)}

def color(m):
    rgb=m.diffuse_color[:3]
    if m.node_tree:
        for n in m.node_tree.nodes:
            if n.type=='BSDF_PRINCIPLED':
                if n.inputs['Emission Strength'].default_value>.4:return 0x14fffade
                rgb=n.inputs['Base Color'].default_value[:3]
                break
    def encode(c):
        return max(0,min(255,round(255*(12.92*c if c<.0031308 else 1.055*c**(1/2.4)-.055))))
    return 0x14000000 | sum(encode(x)<<i for x,i in zip(rgb,(16,8,0)))

palette={m.name:color(m) for m in bpy.data.materials}
main=re.compile(r'Long cushion|Long backrest|Box (cushion|backrest|headrest|partition)|Seat partition|座席仕切り|階上|階下|階段と手摺|Vinyl floor|Low floor|Vestibule floor|^Floor\b|^Ceiling\b|Saloon cove|Light channel|座席下')
detail=re.compile(r'^Strap|吊革|Bent rail|^Armrest|Foot rail|Rack line|Poster rail|Luminaire end')
parts=[[[],[]] for _ in centres]
for inst in bpy.context.evaluated_depsgraph_get().object_instances:
    o=inst.object
    if o.type not in ('MESH','CURVE') or o.hide_render or not inst.show_self:continue
    level=0 if main.search(o.name) else 1 if detail.search(o.name) else None
    if level is None:continue
    matrix=np.array(inst.matrix_world)[:3]
    box=np.array(o.bound_box)@matrix[:,:3].T+matrix[:,3]
    lo,hi=box.min(0),box.max(0)
    y=(lo[1]+hi[1])*.5
    i=owners.get(inst.parent.original.name) if owners and inst.parent else bisect(bounds,y)
    if i is None or abs(y-centres[i])>10.25 or lo[2]<.32 or hi[2]>4.1:continue
    if level and (lo[2]<1.08 or max(abs(lo[0]),abs(hi[0]))>1.38):continue
    mesh=o.data if o.type=='MESH' else o.to_mesh()
    try:
        v=np.empty((len(mesh.vertices),3),'f')
        mesh.vertices.foreach_get('co',v.ravel())
        v=v@matrix[:,:3].T+matrix[:,3]
        v=np.column_stack((-v[:,0],v[:,2],centres[i]-v[:,1]))
        f=np.empty((len(mesh.loop_triangles),3),np.int32)
        mesh.loop_triangles.foreach_get('vertices',f.ravel())
        ids=np.empty(len(f),np.int32)
        mesh.loop_triangles.foreach_get('material_index',ids)
        colors=np.array([palette.get(s.name,0x14aeaca5) for s in o.material_slots] or [0x14aeaca5],'u4')
        if 'Ceiling diffuser' in o.name or 'Light channel' in o.name:colors[:]=0x14fffade
        # Weld bevels per object. Keep rail and strap cross sections at close range.
        step=.023 if level else .07
        _,idx,inv=np.unique(np.rint(v/step).astype('i4'),axis=0,return_index=True,return_inverse=True)
        faces=inv.reshape(-1)[f]
        a,b,c=faces.T
        keep=(a!=b)&(a!=c)&(b!=c)
        faces=faces[keep]
        data=np.empty((len(faces),3,4),'<f4')
        data[:,:,:3]=v[idx[faces]]
        data.view('<u4')[:,:,3]=colors[ids[keep],None]
        mask=(abs(data[:,:,0])<1.405).all(1)&(abs(data[:,:,2])<10.24).all(1)
        parts[i][level].append(data[mask].reshape(-1,4))
    finally:
        if o.type!='MESH':o.to_mesh_clear()
stock={}
for i,pair in enumerate(parts):
    for level,p in enumerate(pair):
        data=np.concatenate(p) if p else np.empty((0,4),'<f4')
        align_shell(series,i+1,data)
        print(series,i+1,level,len(data)//3,flush=True)
        stock[f'{i+1:02}-{level}']=data.view('<u4')
np.savez_compressed(Path(__file__).with_name(f'interior_{series}.npz'),**stock)
