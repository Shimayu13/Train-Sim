"""Check inserted vertices against both driving paths and the source bin table."""
import json,struct
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
root=Path('Local/M3')
out=root/'Margin'
extra=np.load(out/'extra.npy')
xyz=extra.view('<f4')[:,[0,2,1]]
assert np.isfinite(xyz).all()
for name,rows in json.loads((root/'tracks.json').read_text()).items():
    path=np.array(rows)
    _,i=cKDTree(path[:,:2]).query(xyz[:,:2])
    d=xyz-path[i,:3]
    lateral=np.abs(d[:,0]*path[i,4]-d[:,1]*path[i,3])
    print(name,lateral.min(),np.sum(lateral<1.46))
    assert np.all(lateral>=1.46)
old=(root/'Skyline/Ofuna.m3pack').read_bytes()
new=(out/'Ofuna.m3pack').read_bytes()
assert len(new)==len(old)+extra.nbytes
offset=16+32*struct.unpack_from('<I',old,4)[0]
assert old[16:offset]==new[16:offset]
def bins(data):
    return np.frombuffer(data,'<u4',118,len(data)-472).astype(int)*16+offset
for a,b,c in zip(bins(old),bins(old)[1:],bins(new)):
    assert old[a:b]==new[c:c+b-a]
