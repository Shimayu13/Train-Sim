"""G-to-H checks. Keep the original route and all triangles in each draw bin."""
from pathlib import Path
import struct
import numpy as np
from scipy.spatial import cKDTree

out=Path('Local/M3/Homes')
def read(path):
    with path.open('rb') as f:
        magic,n,c,g=struct.unpack('<4sIII',f.read(16))
        assert magic==b'M3A4'
        route=f.read(32*n)
    assert path.stat().st_size==16+32*n+16*(c+g)+472
    table=np.fromfile(path,'<u4',118,offset=path.stat().st_size-472).reshape(2,59)
    assert table[:,0].tolist()==[0,c] and table[:,-1].tolist()==[c,c+g]
    assert (table[:,1:]>=table[:,:-1]).all() and (table%3==0).all()
    return route,np.memmap(path,'<u4','r',offset=16+len(route),shape=(c+g,4)),table

before,a,old=read(out.parent/'Match/Ofuna.m3pack')
after,b,new=read(out/'Ofuna.m3pack')
assert before==after
extra=[]
for src,dst in zip(old,new):
    for l,r,x,y in zip(src,src[1:],dst,dst[1:]):
        end=x+(r-l)
        assert end<=y and np.array_equal(a[l:r],b[x:end])
        extra.append(b[end:y])
rows=np.concatenate(extra)
tags=(rows[:,3]>>24).reshape(-1,3)
assert set(tags.ravel())=={6,29,30}
assert (tags==tags[:,:1]).all()
positions=rows.view('<f4')[:,:3]
assert np.isfinite(positions).all()
rail=a[a[:,3]>>24==15].view('<f4')[:,[0,2]]
distance=cKDTree(rail).query(positions[:,[0,2]])[0]
print('minimum sampled track distance',distance.min(),'m')
assert distance.min()>1.55
print(len(tags),'added triangles, all 116 draw ranges preserved')
