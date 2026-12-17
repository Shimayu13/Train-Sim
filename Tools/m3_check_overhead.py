"""Verify static equipment against the M3.2.2-B baseline in Local/M3/Overhead."""
from pathlib import Path
import struct
import numpy as np

def inspect(path):
    with path.open('rb') as f:
        magic,n,c,g=struct.unpack('<4sIII',f.read(16))
        assert magic==b'M3A4'
        route=f.read(32*n)
    verts=np.memmap(path,'<u4','r',offset=16+len(route),shape=(c+g,4))
    tags=verts[:,3]>>24
    lights=verts[tags==8].view('<f4')[:,:3]
    # Allow a small shift in depth from the convex lens profile.
    return route,tags,lights

root=Path('Local/M3/Overhead')
old,_,before=inspect(root/'before/Ofuna.m3pack')
new,tags,after=inspect(root/'Ofuna.m3pack')
assert old==new
for k in (19,20,21,22):
    mask=(tags==k).reshape(-1,3)
    assert mask.any() and (mask==mask[:,:1]).all()
    print(k,mask[:,0].sum(),'triangles')
def centres(points):
    # Lit lenses are separated by at least 29 cm. Deduplicate the tessellation.
    groups=[]
    for p in points:
        if not groups or np.linalg.norm(groups[-1][0]-p)>.26:
            groups.append([])
        groups[-1].append(p)
    return np.array([(np.min(a,axis=0)+np.max(a,axis=0))/2 for a in groups])
a,b=centres(before),centres(after)
assert a.shape==b.shape
assert np.max(np.linalg.norm(a-b,axis=1))<.03
print(len(a),'lit lenses')
