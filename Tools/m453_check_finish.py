"""Reopen each E1 file and check the saved material bindings, including UVs."""
import bpy
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'Local/M453'
for path in ['E1/Totsuka-HigashiTotsuka','C/E1/HigashiTotsuka-Hodogaya','D/E1/Hodogaya-Yokohama','E/E1/Yokohama']:
    bpy.ops.wm.open_mainfile(filepath=str(root/(path+'.blend')))
    scene=bpy.context.scene
    assert scene.render.engine=='CYCLES' and scene.view_settings.view_transform=='AgX'
    assert scene['M3_finish']=='E1' and scene['Ofuna_hour']==12
    assert any(o.type=='LIGHT' and o.data.type=='SUN' for o in scene.objects)
    assert all(im.packed_file for im in bpy.data.images if im.source=='FILE' and im.filepath)
    for k in ['ballast','oxide','tie','cement','steel']:
        assert bpy.data.materials[k].node_tree.nodes.get('M wear')
    for obj in scene.objects:
        if obj.type!='MESH':continue
        mesh=obj.data
        if obj.name.endswith('• track'):
            assert mesh.attributes.get('M_distance')
            used={mesh.materials[f.material_index].name for f in mesh.polygons}
            assert {'crown','oxide','tie','ballast'}<=used
        if obj.name.startswith(('PLATEAU','OSM buildings')):
            assert mesh.uv_layers.active
    print('PASS',path,flush=True)
