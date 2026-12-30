"""Decode delivered photo triangles, check their atlas bounds and source coverage."""
from pathlib import Path
import json, struct
import numpy as np
from PIL import Image

root=Path('Local/M4529')
resources=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
with Image.open(resources/'Plateau.png') as atlas:
    assert atlas.size==(8192,8192)
    atlas.verify()
layout=np.load(root/'layout.npz')
city=np.load(root/'city.npz')
ends,tex=city['ends'],city['tex']
sources=json.loads((root/'sources.json').read_text())
packed=np.load(root/'packed.npy')
used=set()
all_faces=set()
def rows(a):
    return np.sort(np.ascontiguousarray(a).view('V12').ravel())
for name,line in [('Kawasaki','jt'),('YokosukaTokyo','jo')]:
    selected=np.load(root/(line+'.npy'))
    selected=selected[tex[selected]>=0]
    all_faces.update(selected)
    keys=tex[selected]
    used.update(keys)
    expected=packed[selected]
    lo=layout['offset'][keys]
    hi=lo+layout['sizes'][keys,None]
    for k,shift in enumerate([0,12]):
        tags=expected>>24
        page=np.where(tags==37,0,tags-44)
        coord=((expected>>shift)&4095)+((page>>k)&1)*4096
        assert ((coord>=lo[:,k,None]+4)&(coord<hi[:,k,None]-4)).all()
    path=resources/(name+'.m3pack')
    with path.open('rb') as f:
        tag,n,c,b=struct.unpack('<4sIII',f.read(16))
    words=np.memmap(path,'<u4','r',offset=16+n*(44 if tag==b'KW01' else 36)+4*(b+1),shape=(c//3,3,4))[:,:,3]
    tags=words[:,0]>>24
    candidates=words[(tags==37)|((tags>=45)&(tags<=47))]
    fixed=candidates[((candidates>>24)==(candidates[:,:1]>>24)).all(1)]
    mapped=fixed[(fixed!=fixed[:,:1]).any(1)]
    print(name,'expected',len(selected),'actual',len(mapped),'images',len(set(keys)),flush=True)
    if line=='jo':
        from m4521_stations import shinagawa_tiles
        from m4524_profile import P,U
        shared=shinagawa_tiles(resources/'Kawasaki.m3pack',P,U)
        copied=np.concatenate([a for group in shared.values() for a in group])[:,:,3]
        tag=copied[:,0]>>24
        photo=((tag==37)|((tag>=45)&(tag<=47)))&((copied>>24)==tag[:,None]).all(1)&(copied!=copied[:,:1]).any(1)
        print('Shinagawa shared',photo.sum())
        expected=np.concatenate([expected,copied[photo]])
    assert np.array_equal(rows(mapped),rows(expected))
assert sorted(sources[i] for i in used)==sorted(json.loads((root/'photos.json').read_text()))
print('buildings',len(set(ends.searchsorted(list(all_faces),side='right'))),'images',len(used))
