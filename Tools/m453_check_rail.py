"""Verify saved E.2 through E.4 tracks and overhead equipment in Blender."""
from pathlib import Path
import sys
import bpy
import numpy as np

root=Path(__file__).resolve().parents[1]/'Local/M453'
version="E4" if "--e4" in sys.argv else "E3" if "--e3" in sys.argv else "E2"
for path,count in [('E2/Totsuka-HigashiTotsuka',0),('C/E2/HigashiTotsuka-Hodogaya',3),
                   ('D/E2/Hodogaya-Yokohama',5),('E/E2/Yokohama',5)]:
    path=path.replace("E2",version)
    bpy.ops.wm.open_mainfile(filepath=str(root/(path+'.blend')))
    scene=bpy.context.scene
    assert scene['M3_finish']==version
    objects=scene.objects
    if version=='E4':
        line=objects['E4 • line equipment'].data
        from collections import Counter
        totals=Counter(line.materials[f.material_index].name for f in line.polygons)
        print('Equipment',path,totals,flush=True)
        assert all(totals[k] for k in ('duct','drain','silt','cable','clamp','grass','dry','olive'))
        assert totals['cable']==16*totals['silt'] and totals['drain']==7*totals['silt']
        for k in ('steel','clip','oxide','clamp','cement','duct','drain','beam'):
            assert bpy.data.materials[k].node_tree.nodes.get('E4 weather')

    if version in ('E3','E4'):
        bed=objects['Intertrack formation'].data
        assert len(bed.polygons)>0 and bed.attributes.get('M_distance')
        assert all(bed.materials[f.material_index].name=='formation' and f.normal.z>.5 for f in bed.polygons)
        print('Formation',path,len(bed.polygons),flush=True)
    tracks=[o for o in objects if o.name.endswith(' • track')]
    assert tracks and sum(o.name.startswith('yard') for o in tracks)==count
    for obj in tracks:
        mesh=obj.data
        indices=np.empty(len(mesh.polygons),dtype=np.int32)
        mesh.polygons.foreach_get('material_index',indices)
        used={mesh.materials[i].name for i in np.unique(indices)}
        assert {'pad','clip','tie','crown','oxide','ballast'}<=used,(obj.name,used)
        if version in ('E3','E4'):
            assert {'tie2','tie3','tie4','tieSide','tieEnd','shoulder'}<=used,(obj.name,used)
            dist=np.empty(len(mesh.loops),'f')
            mesh.attributes['M_distance'].data.foreach_get('value',dist)
            for name in ('tie','tie2','tie3','tie4','ballast','shoulder'):
                values=dist.reshape(-1,4)[indices==mesh.materials.find(name)]
                assert len(values) and np.isfinite(values).all()
                if name=='shoulder':assert (values==4).all()
                else:assert (values[:,0]<0).all() and (values[:,1]>0).all()
        key=obj.name.split(' • ')[0]
        wire=objects[key+' • contact']
        assert len(wire.data.polygons)>0
        if key.startswith('yard') or (key=='YU' and count==5):
            print(path,key,wire.get('shared_anchors'),wire.get('portal_supports'),flush=True)
            assert wire['portal_supports']>0 and wire['shared_anchors']>0
    if count==0:
        for key in ('YD','TU','YU'):
            assert len(objects[key+' • portals'].data.polygons)>0
    if count==5:
        assert sum(' • stop' in o.name for o in objects)==4
    print('PASS',path,flush=True)
