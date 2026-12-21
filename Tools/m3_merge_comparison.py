"""Replay the rail-only changes in the finished N scene without replacing later scenery."""
from pathlib import Path
from collections import Counter
import struct
import numpy as np
out=Path('Local/M3/Comparison')
files=[out/'base.m3pack',out/'revised.m3pack',out.parent/'Margin/Ofuna.m3pack']
import sys
m4="--m4" in sys.argv
if m4:
    out=out.parent/'M4'
    files=[files[1],out/'stations.m3pack',files[0].parent/'Ofuna.m3pack']
if '--m45' in sys.argv:
    base=Path('Local/M3/M4')
    out=Path('Local/M45')
    files=[base/'stations.m3pack',out/'stations.m3pack',base/'Ofuna.m3pack']
def read(path):
    with path.open('rb') as f:
        magic,n,c,g=struct.unpack('<4sIII',f.read(16))
        route=f.read(32*n)
    assert magic==b'M3A4'
    bounds=np.fromfile(path,'<u4',118,offset=path.stat().st_size-472).reshape(2,59)//3
    return route,bounds,np.memmap(path,'V48','r',offset=16+32*n,shape=((c+g)//3,))
items=list(map(read,files))
route=items[2][0]
assert all(np.allclose(np.frombuffer(r,"<f4"),np.frombuffer(route,"<f4"),atol=1e-10,rtol=0) for r,_,_ in (items[::2] if m4 else items))
if m4:route=items[1][0]
table=[]
total=0
added=removed=0
with (out/'Ofuna.tmp').open('wb') as f:
    f.write(bytes(16)+route)
    for k in range(2):
        table.append(total)
        for i in range(58):
            a,b,c=[arr[t[k,i]:t[k,i+1]] for _,t,arr in items]
            if np.array_equal(a,b):
                f.write(c.tobytes())
            else:
                old,new=Counter(a.tolist()),Counter(b.tolist())
                keep=old&new
                drop,extra=old-keep,new-keep
                removed+=drop.total()
                added+=extra.total()
                def filter_rows():
                    for row in c.tolist():
                        if drop[row]:drop[row]-=1
                        else:yield row
                    for row in b.tolist():
                        if extra[row]:
                            extra[row]-=1
                            yield row
                f.write(b''.join(filter_rows()))
                # One ground quad from the O rail pass was already absent
                # from the full scenery. Check its exact bounds before skipping.
                if m4 and (k,i)==(1,49) and drop.total()==2:
                    xyz=np.frombuffer(b''.join(drop.elements()),'<f4').reshape(6,4)[:,:3]
                    assert np.allclose(xyz.min(0),[356.7834,3.26764,4907.399],atol=.001,rtol=0)
                    assert np.allclose(xyz.max(0),[357.0856,3.26824,4907.643],atol=.001,rtol=0)
                    removed-=2
                    drop.clear()
                assert not drop.total(),(k,i,drop.total(),removed)
            total=(f.tell()-16-len(route))//16
            table.append(total)
    f.write(np.array(table,'<u4').tobytes())
    f.seek(0)
    f.write(struct.pack('<4sIII',b'M3A4',len(route)//32,table[58],total-table[58]))
(out/'Ofuna.tmp').replace(out/'Ofuna.m3pack')
print('removed',removed,'added',added)
