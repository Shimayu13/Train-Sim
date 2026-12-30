"""Map CityGML appearance rings onto the existing LOD2 tessellation."""
from pathlib import Path
import gzip,re,json,sys
root=Path('Local/M456')
cache=Path('Local/M4514')
cache.mkdir(exist_ok=True)
dest=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
if 'fetch' in sys.argv:
    import subprocess,struct,zipfile,zlib,concurrent.futures
    from m456_sources import URLS as urls
    def fetch(item):
        i,(ward,name)=item
        out=cache/f'{i}.jpg'
        with zipfile.ZipFile(root/ward/'index.zip') as f:
            m=f.getinfo('udx/bldg/'+name)
        if out.exists() and zlib.crc32(out.read_bytes())==m.CRC:return
        raw=subprocess.check_output(['curl','-fsSL','--retry','2','-r',f'{m.header_offset}-{m.header_offset+m.compress_size+1023}',urls[ward]])
        j=30+sum(struct.unpack_from('<HH',raw,26))
        b=raw[j:j+m.compress_size]
        if m.compress_type==8:b=zlib.decompress(b,-15)
        assert zlib.crc32(b)==m.CRC
        out.write_bytes(b)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(fetch,enumerate(json.loads((cache/'photos.json').read_text()))))
elif 'atlas' in sys.argv:
    import bpy,numpy as np
    out=bpy.data.images.new('Plateau',4096,4096,alpha=False)
    pixels=np.ones((4096,4096,4),'f')
    for i in range(len(json.loads((cache/'photos.json').read_text()))):
        im=bpy.data.images.load(str((cache/f'{i}.jpg').resolve()))
        im.scale(1024,1024)
        y,x=divmod(i,4)
        pixels[y*1024:(y+1)*1024,x*1024:(x+1)*1024]=np.array(im.pixels[:],'f').reshape(1024,1024,4)
        bpy.data.images.remove(im)
    out.pixels.foreach_set(pixels.ravel())
    out.filepath_raw=str((dest/'Plateau.png').resolve())
    out.file_format='PNG'
    out.save()
else:
    import numpy as np

    with (dest/'Kawasaki.m3pack').open('rb') as f:
        f.seek(16); road=np.fromfile(f,'<f4',28701*8).reshape(-1,8)
    city=np.load(root/'city.npz')
    faces=city['faces']
    centers=faces.mean(1)
    j=np.searchsorted(road[:,1]+.65*road[:,0],centers[:,1]+.65*centers[:,0]).clip(0,len(road)-1)
    for _ in range(4):
        j=(j+np.rint(((centers[:,:2]-road[j,:2])*road[j,2:4]).sum(1)).astype(int)).clip(0,len(road)-1)
    dist=np.linalg.norm(centers[:,:2]-road[j,:2],axis=1)
    keep=(j>18000)&(dist<160)&(dist>28)
    lookup={tuple(v):i for i in np.flatnonzero(keep) for v in faces[i]}
    triangles={}
    for k in np.flatnonzero(keep):triangles.setdefault(tuple(faces[k,0]),[]).append(k)
    candidates={}
    tiles={p.name.removesuffix('.gz'):p for p in sorted(root.glob('*/*_bldg_*.gml*'),reverse=True)}
    for path in tiles.values():
        s=gzip.open(path).read() if path.suffix=='.gz' else path.read_bytes()
        rings={}
        for id,pos in re.findall(rb'<gml:LinearRing gml:id="([^"]+)">\s*<gml:posList>([^<]+)',s):
            xyz=np.fromstring(pos,sep=' ').reshape(-1,3)[:-1]
            if not len(xyz):continue
            v=np.array([(xyz[0,1]-139.531)*90900,(xyz[0,0]-35.354)*110950,xyz[0,2]],'f')
            if tuple(v) in lookup:rings[id]=xyz
        for block in s.split(b'<app:imageURI>')[1:]:
            name=block.split(b'<',1)[0].decode()
            if not name.endswith('.jpg'):continue
            coords={}
            for id,raw in re.findall(rb'<app:textureCoordinates ring="#([^"]+)">([^<]+)',block):
                if id not in rings:continue
                xyz=rings[id]
                uv=np.fromstring(raw,sep=' ').reshape(-1,2)[:-1]
                pts=np.column_stack(((xyz[:,1]-139.531)*90900,(xyz[:,0]-35.354)*110950,xyz[:,2])).astype('f')
                if len(uv)==len(pts):
                    for v,t in zip(pts,uv):coords.setdefault(tuple(v),[]).append(t)
            if len(coords)>6:candidates[path.parent.name,name]=coords
        print(path,len(candidates),flush=True)
    # Select nearby large groups. At polygon seams choose the compact UV triangle.
    from itertools import product
    choice=[]
    for key,coords in candidates.items():
        inds=[lookup[v] for v in coords if v in lookup]
        if not inds:continue
        d=np.median(dist[inds])
        choice.append((len(inds)**.45/(d+10),key))
    images=[]; mapping={}
    for _,key in sorted(choice,reverse=True):
        coords=candidates[key];i=len(images)
        matches={}
        for k in (idx for v in coords for idx in triangles.get(v,[])):
            if not all(tuple(v) in coords for v in faces[k]):continue
            uv=min(product(*(coords[tuple(v)] for v in faces[k])),key=lambda t:np.ptp(t,axis=0).sum())
            matches[k]=(np.clip(uv,.001,.999)+[i%4,i//4])/4
        if len(matches)<3:continue
        images.append(key);mapping.update(matches)
        if len(images)==16:break
    print(len(images),len(mapping))
    (cache/'photos.json').write_text(json.dumps(images))
    np.savez(cache/'uv.npz',ids=list(mapping),uv=list(mapping.values()))
