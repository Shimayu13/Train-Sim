"""Run in Blender. Keep each triangle's original CityGML ring and UV indices."""
import gzip, re, struct, json
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
root=Path('Local/M4529')
roads=[]
for name in ['Kawasaki','YokosukaTokyo']:
    with open('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/'+name+'.m3pack','rb') as f:
        _,n,_,_=struct.unpack('<4sIII',f.read(16))
        roads.append(np.fromfile(f,'<f4',n*8).reshape(n,8)[::60,:2])
road=np.concatenate(roads)
near={tuple(v+d) for v in (road//100).astype(int) for d in np.ndindex(13,13)}
models=[]
textures=[]
uvs=[]
names={}
seen=set()
for path in sorted(root.glob('*/*_bldg_*.gml.gz')):
    data=gzip.open(path).read() if path.resolve().suffix=='.gz' else path.read_bytes()
    if b'lod2Solid' not in data: continue
    images={}
    for block in data.split(b'<app:imageURI>')[1:]:
        name=block.split(b'<',1)[0].decode().strip().removeprefix('./')
        for ring,raw in re.findall(rb'<app:textureCoordinates\s+ring="#?([^"]+)"[^>]*>([^<]+)',block):
            images[ring]=(name,raw)
    for b in data.split(b'<bldg:Building ')[1:]:
        if b'lod2Solid' not in b:continue
        uid=b.split(b'"',2)[1]
        if uid in seen:continue
        faces=[]
        for surface in b.split(b'<bldg:lod2MultiSurface>')[1:]:
            for polygon in surface.split(b'</bldg:lod2MultiSurface>',1)[0].split(b'<gml:Polygon')[1:]:
                rings=[]
                uv=[]
                key=None
                for ring,pos in re.findall(rb'<gml:LinearRing([^>]*)>\s*<gml:posList[^>]*>([^<]+)',polygon.split(b'</gml:Polygon>',1)[0]):
                    xyz=np.fromstring(pos,sep=' ').reshape(-1,3)[:-1]
                    if len(xyz)<3:continue
                    pts=np.column_stack(((xyz[:,1]-139.531)*90900,(xyz[:,0]-35.354)*110950,xyz[:,2]))
                    if not faces and not rings and tuple((pts[0,:2]//100).astype(int)+6) not in near:break
                    rings.append(pts)
                    match=re.search(rb'gml:id="([^"]+)"',ring)
                    if match and match[1] in images:
                        name,raw=images[match[1]]
                        if key is None:key=(path.parent.name,name)
                        t=np.fromstring(raw,sep=' ').reshape(-1,2)
                        if len(t)>=len(pts) and key==(path.parent.name,name):uv.append(t[:len(pts)])
                if not rings:continue
                origin=rings[0][0]
                ix=tessellate_polygon([[Vector(v) for v in ring-origin] for ring in rings])
                if not ix:continue
                ix=np.asarray(ix)
                faces.append(np.concatenate(rings)[ix])
                if len(uv)==len(rings):
                    textures.extend([names.setdefault(key,len(names))]*len(ix))
                    uvs.append(np.concatenate(uv)[ix])
                else:
                    textures.extend([-1]*len(ix))
                    uvs.append(np.zeros((len(ix),3,2),'f'))
        if faces:
            models.append(np.concatenate(faces).astype('f'))
            seen.add(uid)
    print(path,len(models),len(names),flush=True)
np.savez(root/'city.npz',faces=np.concatenate(models),ends=np.cumsum(list(map(len,models))),
         tex=np.array(textures,'i'),uv=np.concatenate(uvs).astype('f'))
(root/'sources.json').write_text(json.dumps(list(names)))
