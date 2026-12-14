"""Run in Blender after interior.py. World metres, Z up, Y forward."""
import bpy, struct
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
assets=root/'Packages/TrainSimKit/Sources/TrainSimGraphics/Resources'
for series in ('E233','E235','E231'):
    bpy.ops.wm.open_mainfile(filepath=str(root/'Local/Cab'/(series+'-Cab.blend')))
    graph=bpy.context.evaluated_depsgraph_get()
    vertices,indices={},[]
    ids={'LCD Speed':1,'LCD Service':2,'LCD Status':3}
    for src in bpy.context.scene.objects:
        if src.type not in ('MESH','CURVE') or src.hide_render: continue
        obj=src.evaluated_get(graph)
        matrix=obj.matrix_world
        if max((matrix@Vector(pt)).y for pt in obj.bound_box)<.03: continue
        kind=ids.get(src.name,0)
        if any(col.name.startswith('05 |') for col in src.users_collection): kind=4
        if src.name.startswith('Diffuser'): kind=5
        mesh=obj.to_mesh()
        mesh.calc_loop_triangles()
        normal=matrix.to_3x3().inverted().transposed()
        mat=src.active_material
        shader=mat.node_tree.nodes.get('Principled BSDF') if mat and mat.use_nodes else None
        rgb=shader.inputs['Base Color'].default_value[:3] if shader else (.12,.14,.16)
        color=bytes(round(255*max(0,min(1,c))**(1/2.2)) for c in rgb)
        uv=mesh.uv_layers.active
        corners=mesh.corner_normals
        cache={}
        for tri in mesh.loop_triangles:
            for i in tri.loops:
                if i not in cache:
                    pos=matrix@mesh.vertices[mesh.loops[i].vertex_index].co
                    n=(normal@corners[i].vector).normalized()
                    u,v=uv.data[i].uv if kind in (1,2,3) else (0,0)
                    key=struct.pack('<3f4b3sB2e',*pos,*(round(c*127) for c in n),0,color,kind,u,1-v)
                    cache[i]=vertices.setdefault(key,len(vertices))
                indices.append(cache[i])
        obj.to_mesh_clear()
    if {v[19] for v in vertices} != set(range(6)):
        raise ValueError(f'{series}: missing display, grip, light or shell')
    with (assets/(series+'.cabmesh')).open('wb') as f:
        f.write(struct.pack('<4sIII',b'CAB1',len(vertices),len(indices),24))
        f.write(b''.join(vertices))
        f.write(struct.pack('<%dI'%len(indices),*indices))
    print(series,len(vertices),len(indices),set(v[19] for v in vertices))
