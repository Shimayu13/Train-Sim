"""Bake supplied Blender 5.3 formations into per-car M3V1 triangle streams."""
from pathlib import Path
import sys, collections
import bpy
import numpy as np


source=Path(sys.argv[1]); series=sys.argv[2]
out=Path('Local/M3/Passing')/series
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
# Both studio scenes measure +Y from the southern cab. Double-deck cars
# are 20.5 m apart. The pair of intermediate cabs has a distinct joint.
from m3_commuter import PROFILES
centres,green,cabs=PROFILES[series]
owner_indices={}
if series=='235-1000':
    owners=bpy.data.collections['横須賀・総武快速線 ｜ J-12 + F-12']
    owner_indices={o.name:i for i,o in enumerate(sorted((o for o in owners.objects if o.type=='EMPTY' and o.instance_collection),key=lambda o:o.matrix_world.translation.y))}
    assert len(owner_indices)==len(centres)
bounds=[(x+y)/2 for x,y in zip(centres,centres[1:])]
cars=collections.defaultdict(list)
def paint(m):
    if not m:return 0x48494a
    name=m.name.lower()
    bs=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if m.node_tree else None
    rgb=m.diffuse_color[:3]
    tag=0
    if bs:
        b=bs.inputs
        rgb=b['Base Color'].default_value[:3]
        if b['Base Color'].is_linked and min(rgb)>.75:rgb=(.075,.08,.083)
        if b['Metallic'].default_value>.55:tag=13
        if 'emerald tint' in name or 'glass' in name or 'ガラス' in name or '日射調整' in name:
            tag=14
            if max(rgb)>.15:rgb=(.032,.068,.076)
        if b['Emission Strength'].default_value>.42:
            em=b['Emission Color'].default_value[:3]
            if max(em)>.04:rgb=em
            tag=8 if any(k in name for k in ('beam','前照灯','尾灯','headlight')) else 9
    def encode(c):
        return min(255,round(255*(12.92*c if c<.0031308 else 1.055*c**(1/2.4)-.055)))
    return tag<<24 | sum(encode(x)<<i for x,i in zip(rgb,(16,8,0)))
palette={m.name:paint(m) for m in bpy.data.materials}
stats=collections.Counter()
from bisect import bisect
graph=bpy.context.evaluated_depsgraph_get()
excluded={o.name for c in bpy.data.collections if c.name.startswith('00  |') or c.name in ('撮影軌道','撮影用 | 反射の映り込み','道床 砕石') for o in c.objects}
for number,inst in enumerate(graph.object_instances):
    if number%5000==0:print(number,stats,flush=True)
    obj=inst.object
    if obj.type not in ('MESH','CURVE','FONT') or obj.hide_render or not inst.show_self:continue
    if obj.original.name in excluded:continue
    mat=np.array(inst.matrix_world)[:3]
    box=np.array(obj.bound_box)@mat[:,:3].T+mat[:,3]
    lo,hi=box.min(0),box.max(0)
    x,y,z=(lo+hi)*.5
    if owner_indices:
        index=owner_indices.get(inst.parent.original.name) if inst.parent else None
        if index is None: continue
    else:
        index=bisect(bounds,y)
    half=10.25 if index in green else 10.
    dist=abs(y-centres[index])
    if dist>half+.12 or max(abs(lo[0]),abs(hi[0]))>1.69 or lo[2]<-.07 or hi[2]>5.65 or hi[1]-lo[1]>20.55:continue
    edge=max(abs(lo[0]),abs(hi[0]))
    cab=index in cabs and dist>8.85
    if edge<1.335 and lo[2]>.97 and hi[2]<3.36 and not cab:continue
    if index in green and edge<1.3 and lo[2]>.38 and hi[2]<3.6:continue
    span=np.sort(hi-lo)
    if span[-1]<(.048 if cab else .105) or span[-2]<.006:continue
    if any(w in obj.name for w in ('Printed service','座席','案内装置','内張り','つり革','中吊り','階段と手摺')):continue
    mesh=obj.data if obj.type=='MESH' else obj.to_mesh()
    if not mesh:continue
    try:
        v=np.empty((len(mesh.vertices),3),'f')
        mesh.vertices.foreach_get('co',v.ravel())
        v=v@mat[:,:3].T+mat[:,3]
        f=np.empty((len(mesh.loop_triangles),3),np.int32)
        mesh.loop_triangles.foreach_get('vertices',f.ravel())
        idx=np.empty(len(f),np.int32)
        mesh.loop_triangles.foreach_get('material_index',idx)
        for j in np.unique(idx):
            color=palette.get(obj.material_slots[j].name,0x444748) if j<len(obj.material_slots) else 0x444748
            local=f[idx==j]
            stats['source']+=len(local)
            tri=v[local]
            tri=tri.reshape(-1,3,3)
            # Keep just this car's portion of batched fittings.
            tri=tri[abs(tri[:,:,1].mean(axis=1)-centres[index])<half+.04]
            if not len(tri):continue
            coords=tri.reshape(-1,3)
            data=np.empty((len(coords),4),'<f4')
            data[:,0]=-coords[:,0]
            data[:,1]=coords[:,2]
            data[:,2]=np.clip(centres[index]-coords[:,1],-half,half)
            data.view('<u4')[:,3]=color
            cars[index].append(data)
            stats['out']+=len(tri)
    finally:
        if obj.type!='MESH':obj.to_mesh_clear()
for i in range(len(centres)):
    data=np.concatenate(cars[i])
    print(i+1,len(data)//3,data[:,:3].min(0),data[:,:3].max(0),collections.Counter(data.view('<u4')[:,3]>>24))
    data.tofile(out/f'{i+1:02}.raw')
print(stats)
