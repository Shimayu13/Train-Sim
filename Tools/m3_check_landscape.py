"""Verify C-to-D continuity, scenery payloads and the shared material maps."""
import struct
from pathlib import Path
import numpy as np
from PIL import Image

root=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
def read(path):
    with Path(path).open('rb') as f:
        magic,n,c,g=struct.unpack('<4sIII',f.read(16))
        assert magic==b'M3A4'
        route=f.read(32*n)
    verts=np.memmap(path,'<u4','r',offset=16+32*n,shape=(c+g,4))
    return route,verts,verts[:,3]>>24

old,a,ta=read('Local/M3/Landscape/before/Ofuna.m3pack')
new,b,tb=read(root/'Ofuna.m3pack')
assert old==new
assert np.array_equal(a[ta==7,:3],b[tb==7,:3])  # Balcony tiles replace vertex paint.
for k in [8,10,*range(15,23)]:
    assert np.array_equal(a[ta==k],b[tb==k]),k
assert np.array_equal(a[ta>=128],b[tb>=128])
for k in range(23,29):
    m=(tb==k).reshape(-1,3)
    assert m.any() and (m==m[:,:1]).all()
    print(k,m[:,0].sum(),'triangles')
for name in ['HouseBays','CityBays','VergeSoil','CrownLeaves','LeafSpray']:
    with Image.open(root/(name+'.png')) as im:
        assert im.size==((1024,512) if name.endswith('Bays') else (512,512))
        if name=='LeafSpray': assert im.getchannel('A').getextrema()==(0,255)
        im.load()
