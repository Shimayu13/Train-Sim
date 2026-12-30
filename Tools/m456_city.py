"""Triangulate 2025 PLATEAU LOD2 surfaces with Blender in local metres."""
from pathlib import Path
import xml.etree.ElementTree as ET
import gzip
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
root=Path('Local/M456')
tiles={p.name.removesuffix('.gz'):p for p in sorted(root.glob('*/*_bldg_*.gml*'),reverse=True)}
vertices=[]

for path in tiles.values():
    for _,b in ET.iterparse(gzip.open(path) if path.suffix==".gz" else path):
        if b.tag.endswith('}cityObjectMember'):
            b.clear()
        if not b.tag.endswith('}Building'):continue
        if b.find('.//{*}lod2Solid') is None:continue
        faces=[]
        for polygon in b.findall('.//{*}lod2MultiSurface//{*}Polygon'):
            rings=[]
            for pos in polygon.findall('.//{*}posList'):
                coords=np.fromstring(pos.text,sep=' ').reshape(-1,3)[:-1]
                if len(coords)<3:continue
                pts=np.column_stack(((coords[:,1]-139.531)*90900,(coords[:,0]-35.354)*110950,coords[:,2]))
                rings.append(pts)
            if not rings:continue
            allpts=np.concatenate(rings)
            origin=allpts[0]
            ix=tessellate_polygon([[Vector(v) for v in ring-origin] for ring in rings])
            if len(ix):faces.append(allpts[np.asarray(ix)])
        if faces:
            vertices.append(np.concatenate(faces))
    print(path,len(vertices),flush=True)
np.savez(root/'city.npz',faces=np.concatenate(vertices).astype('f'),ends=np.cumsum([len(v) for v in vertices]))
