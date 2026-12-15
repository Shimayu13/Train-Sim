"""Run after m3_pack.py to validate exported rolling stock and route assignment."""
from pathlib import Path
import struct
import numpy as np
from m3_traffic import vehicle,snapshot
from m3_stock import consist

file=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/OfunaTraffic.bin')
with file.open('rb') as f:
    magic,n,m,k=struct.unpack('<4sIII',f.read(16))
    assert magic==b'M3V1' and n==12
    def size():
        return struct.unpack('<I',f.read(4))[0]
    paths=[np.fromfile(f,'<f4',size()*3).reshape(-1,3) for _ in range(n)]
    for path in paths:
        step=np.linalg.norm(np.diff(path,axis=0),axis=1)
        assert max(abs(step-1))<.003
    meshes=[f.read(size()*16) for _ in range(m)]
    runs=[struct.unpack('<II4f',f.read(24)) for _ in range(k)]
    assert not f.read()
expected={0:[('233-3000',10),('231',15),('257-2000',9),('261',8),('233-3000',15),('231',10),('257-2000',14)],
          2:[('235-1000',11),('259',6),('235-1000',15),('259',12)],
          3:[('233-1000',10),('233-6000',8)]}
for track,formations in expected.items():
    seen=[r for r in runs if r[0]==track]
    assert len(seen)==sum(length for _,length in formations)
    for series,length in formations:
        group,seen=seen[:length],seen[length:]
        assert len(set(r[2:5] for r in group))==1
        for i,name in enumerate(consist(series,length)):
            r=group[i]
            assert meshes[r[1]]==vehicle(name) and r[5]==20*i
assert len([r for r in runs if r[0]==1])==9
assert all(sum(r[0]==i for r in runs)==4 for i in range(4,n))
for time in (0,141,244,377,600000):
    assert np.isfinite(snapshot(file,time).view('<f4')[:,:,:3]).all()
print('OK',n,'paths',m,'meshes',k,'instances')

# Cab geometry must remain linkable across liveries, including unlit LED segments.
def cab(code):
    data=np.frombuffer(vehicle(code+':front'),'<u4').reshape(-1,4)
    assert {8,13,14} <= set(data[:,3]>>24)
    assert np.isfinite(data[:,:3].view('<f4')).all()
    return data[:,:3]
ref=cab('233-3000')
for variant in ('233-1000','233-6000'):
    assert np.array_equal(ref,cab(variant))
for variant in ('231','235-1000'):
    assert not np.array_equal(ref,cab(variant))
print('OK shared E233 and dedicated E231/E235 fronts')

# Shell dimensions exclude proud gaskets, gutters and gangways.
for family in ('231','233-3000','233-6000','233-1000','235-1000'):
    raw=np.frombuffer(vehicle(family+':coach'),'<u4').reshape(-1,4)
    xyz=raw.view('<f4')[:,:3]
    wall=xyz[(raw[:,3]==0x0dbfc4c6) & (abs(xyz[:,2])==9.75)]
    assert np.allclose(np.ptp(wall,axis=0)[[0,2]],[2.95,19.5])
    door=xyz[raw[:,3]==0x0da6afb3]
    assert np.allclose(np.unique(door[:,2]),[-7.55,-6.25,-2.95,-1.65,1.65,2.95,6.25,7.55])
    gutter=xyz[(xyz[:,1]>3.5) & (abs(xyz[:,2])==9.75),0]
    assert bool(abs(gutter).max()>1.48)==(family!='235-1000')
print('OK wide shells, door spacing and eaves')
