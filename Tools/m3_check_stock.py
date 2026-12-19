"""Run after m3_pack.py to validate exported rolling stock and route assignment."""
from pathlib import Path
import struct
import numpy as np
from m3_traffic import vehicle,snapshot
from m3_stock import consist,spacing,IMPORTED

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
            assert meshes[r[1]]==vehicle(name) and np.isclose(r[5],spacing(series,i))
assert len([r for r in runs if r[0]==1])==9
assert all(sum(r[0]==i for r in runs)==4 for i in range(4,n))
for time in (0,141,244,377,600000):
    assert np.isfinite(snapshot(file,time).view('<f4')[:,:,:3]).all()
print('OK',n,'paths',m,'meshes',k,'instances')

# Imported commuter exteriors use exact car order and metre-scale geometry.
from m3_commuter import PROFILES,members
for family,(centres,green,cabs) in PROFILES.items():
    count=len(centres)
    roles=list(consist(family,count))
    assert roles==members(family,count) and len(set(roles))==count
    for role in roles:
        raw=np.frombuffer(vehicle(role),'<u4').reshape(-1,4)
        xyz=raw.view('<f4')[:,:3]
        width,height,length=np.ptp(xyz,axis=0)
        assert len(raw)%3==0 and np.isfinite(xyz).all()
        assert 2.75<width<3.4 and 3.25<height<5.8 and 18.5<length<20.6,(role,width,height,length)
        assert len(np.unique(raw[:,3]))>=4,role
assert list(consist('235-1000',11))==['235-1000:05lead']+members('235-1000',15)[5:]
for family in IMPORTED:
    for n in (10,15):
        names=list(consist(family,n))
        for i,name in enumerate(names):
            assert name==family+(':'+'10tail' if i==9 and n==10 else f':{i+1:02}')
            a=np.frombuffer(vehicle(name),'<u4').reshape(-1,4)
            xyz=a.view('<f4')[:,:3]
            width,height,length=np.ptp(xyz,axis=0)
            assert 2.85<width<3.4 and 3.6<height<5.8 and 19<length<20.6
            assert bool(np.any(a[:,3]==0x08fff8dc))==(i==0)
            assert bool(np.any(a[:,3]==0x08ff2010))==(i==n-1)
    assert np.isclose(spacing(family,4)-spacing(family,3),20.5)
print('OK Shonan lights and commuter formations')

for family in IMPORTED:
    for i in range(1,16):
        data=np.frombuffer(vehicle(f'{family}:{i:02}'),'<u4').reshape(-1,4)
        x,y,z=data.view('<f4')[:,:3].T
        color=data[:,3]
        assert not np.any(color==0x0d839f9f)
        for sign in (-1,1):
            side=x*sign>1.36
            assert not np.any(side & (y>2.9) & (color==0xe76b1d))
            assert np.any(side & (y>3) & (color==0x1f8341))
            for ink,level in [(0x1f8341,1.39),(0xe76b1d,1.635)]:
                assert np.any(side & (color==ink) & (abs(y-level)<.003))
print('OK both sides of all 30 cars: glass classification and Shonan belts')

from m3_stock_finish import LIME,FOREST,BLUE,CREAM
for series,count in [('233-1000',10),('233-6000',8),('235-1000',15),('235-1000',11)]:
    for i,name in enumerate(consist(series,count)):
        data=np.frombuffer(vehicle(name),'<u4').reshape(-1,4)
        x,y,z=data.view('<f4')[:,:3].T
        color=data[:,3]
        assert np.any(color==0x08fff8dc)==(i==0),name
        assert np.any(color==0x08ff2010)==(i==count-1),name
        for sign in (-1,1):
            side=x*sign>1.36
            assert np.any(side & (color==0x0e324a4e)),name
            if series=='233-1000':
                assert np.any(side & (color==0x0091d0)),name
                continue
            lower,upper,height=(FOREST,LIME,1.515) if series=='233-6000' else (BLUE,CREAM,1.58)
            if series=='235-1000':
                for ink in (CREAM,BLUE):
                    assert np.any(side & (color==ink) & (abs(y-3.088)<.001)),(name,sign,ink)
            if name in ('235-1000:08','235-1000:09'):
                waist=side & (abs(z)<5.43) & np.isin(color,[BLUE,CREAM])
                for lo,hi,ink in [(2.02,2.227,BLUE),(2.227,2.492,CREAM),(2.492,2.70,BLUE)]:
                    band=waist & (y>lo+.001) & (y<hi-.001)
                    assert band.any() and np.all(color[band]==ink),(name,sign,lo)
            for ink in (lower,upper):
                assert np.any(side & (color==ink) & (abs(y-height)<.001)),(name,sign,ink)
print('OK commuter cab lights, windows and both belt edges')
