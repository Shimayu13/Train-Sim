"""Keihin station taper and Yokohama North Route deck checks."""
import numpy as np
from m4532_check import main, routes, poly, w
from m4530_stations import edges
from m4532_bridges import JK_DECK, JK_SPAN
from m4513_geometry import crossings

for a,b,x,width in [(1295,1510,13.9,8),(1295,1510,30,8),(3514,3729,13.6,7),(6808,7023,-11,8)]:
    center,span=edges(routes,a,b,x,width)
    assert span.min()>3.7 and np.ptp(span)>.2
    assert np.max(abs(np.diff(span[:,0])))<.15
    for k,sign in enumerate((-1,1)):
        if a==1295 and (x<20)!=(k==0):
            continue
        edge=center[:,0]+sign*span[:,0]/2
        assert np.max(abs(edge+sign*1.76-routes[k][3][a:b+1]))<.01
    print(a,x,span[[0,100,-1],0].round(2))
roads=[round(next(crossings(main,poly(w[key][0]),4200,4700))[0]) for key in ('352724043','352724044')]
assert abs(min(roads)-JK_DECK)<=2
for _,_,path,_ in routes:
    start,end=JK_SPAN[:2]
    assert abs(path[start,2]-main[start,2])<.05
    step=np.diff(path[start:end],axis=0)
    assert np.max(abs(step[:,2])/np.linalg.norm(step[:,:2],axis=1))<.035
    print('rise at highway',path[JK_DECK,2]-main[JK_DECK,2])

# The adjacent JO down road retains its stationing and stays clear of JK.
import struct
from pathlib import Path
with Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/NorthTraffic.bin').open('rb') as f:
    assert f.read(4)==b'NT01'
    for _ in range(6):
        xyz=np.fromfile(f,'<f',3*struct.unpack('<I',f.read(4))[0]).reshape(-1,3)
from m4532_check import project
j,x=project(xyz[:,[0,2]])
i=np.arange(6500,7300)
spacing=routes[0][3][i]-np.interp(i,j,x)
print('Tsurumi JO-JK minimum',spacing.min())
assert spacing.min()>3.45
