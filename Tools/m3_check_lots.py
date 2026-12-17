"""H-to-I checks. Keep the original route and all triangles in each draw bin."""
from pathlib import Path
import struct
import numpy as np
from scipy.spatial import cKDTree

import sys
skyline='--skyline' in sys.argv
grove='--grove' in sys.argv
out=Path('Local/M3')/('Skyline' if skyline else 'Grove' if grove else 'Lots')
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

before,a,old=read(out.parent/('Grove' if skyline else 'Homes')/'Ofuna.m3pack')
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
assert set(tags.ravel())==({1,6,27,30} if skyline else {6,25,28,29,30} if grove else {6,25,29,30})
if grove:
    source=out.parent/'Lots'
    assert (out/'lots.csv').read_bytes()==(source/'lots.csv').read_bytes()
    old_route,prior,ibins=read(source/'Ofuna.m3pack')
    assert old_route==after
    # All stage I additions except coarse shrubs and grass must survive in order.
    for src,mid,dst in zip(old,ibins,new):
        for i in range(58):
            length=int(src[i+1]-src[i])
            prev=prior[mid[i]+length:mid[i+1]]
            now=b[dst[i]+length:dst[i+1]]
            prev=prev[~np.isin(prev[:,3]>>24,[6,25])]
            block=now.tobytes()
            cursor=0
            for tri in prev.reshape(-1,12):
                found=block.find(tri.tobytes(),cursor)
                assert found>=0 and found%48==0
                cursor=found+48
    assert set(rows[rows[:,3]>>24==28,3]&0xffffff)=={0,0xff0000,0xffff00,0xff00}
assert (tags==tags[:,:1]).all()
positions=rows.view('<f4')[:,:3]
assert np.isfinite(positions).all()
rail=a[a[:,3]>>24==15].view('<f4')[:,[0,2]]
# Deduplicate shared vertices, and prune queries beyond the safety threshold.
samples=np.unique(positions[:,[0,2]],axis=0) if skyline else positions[:,[0,2]]
distance=cKDTree(rail).query(samples,distance_upper_bound=200 if skyline else np.inf)[0]
print('minimum sampled track distance',distance.min(),'m')
assert distance.min()>1.55
print(len(tags),'added triangles, all 116 draw ranges preserved')

if skyline:
    assert np.array_equal(old[0],new[0])
    assert distance.min()>150
    area=np.linalg.norm(np.cross(*np.diff(positions.reshape(-1,3,3),axis=1).transpose(1,0,2)),axis=1)
    assert area.min()>0
    sys.exit(0)
import csv
with (out/'lots.csv').open() as f:
    placements=list(csv.DictReader(f))
for kind,minimum in [('garden',22),('gravel',18)]:
    pts=[(float(p['east']),float(p['north'])) for p in placements if p['type']==kind]
    assert len(pts)>1 and not cKDTree(pts).query_pairs(minimum-.015)
    print(kind,len(pts),'spacing OK')
