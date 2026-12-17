"""E-to-F checks. Keep the original route and all triangles in each draw bin."""
from pathlib import Path
import struct
import numpy as np

out=Path('Local/M3/Match')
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

before,a,old=read(out/'before/Ofuna.m3pack')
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
print(len(tags),np.unique(tags))
assert set(tags.ravel())=={23,24,27,30,31}
assert np.isfinite(rows.view('<f4')[:,:3]).all()
assert len((out/'clearance.csv').read_text().splitlines())==1
import json
from PIL import Image
for line in 'TY':
    for m in (3590,4260,5000,5060,5120,5180,5250,5300,5330):
        name=f'{line}-{m}.0-cab'
        a,b=[directory/name for directory in (out/'before',out)]
        assert json.loads(Path(str(a)+'.json').read_text())==json.loads(Path(str(b)+'.json').read_text())
        for p in (a,b):
            with Image.open(str(p)+'.png') as im:
                assert im.size==(960,540)
                im.verify()
    for i in range(1,10 if line=='T' else 9):
        Image.open(out.parent/'Review'/f'{line}{i}.jpg').verify()
print('18 matched camera pairs, 17 references')
