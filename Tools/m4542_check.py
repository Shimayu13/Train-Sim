"""Check mapped yard endpoints against the exported JK pair."""
from m4532_check import routes,main,right,project,poly,w
from m4542_tsurumi import layout
import numpy as np

roads=layout(w,poly,project,main,right,routes)
for k in (0,1):
    s,row=roads[k]
    j,cross=roads[k+2]
    assert (s[0],s[-1],j[0],j[-1])==(6473,6756,6713,6790)
    assert np.allclose(cross[-1],routes[k][2][6790])
    assert np.allclose(cross[0],roads[1-k][1][6713-6473])
    assert np.allclose(cross[6756-6713],row[-1])
    for route in routes:
        assert np.linalg.norm(row-route[2][s],axis=1).min()>3.45
assert np.allclose(roads[2][1][20],roads[3][1][20])
gap=np.linalg.norm(roads[0][1]-roads[1][1],axis=1)
print('Tsurumi spacing',gap.min(),gap.max())
assert gap.min()>3.45

# Verify actual railhead vertices in the delivered route, not just the source curves.
from north_geometry import HALF_SPACING,side
from pathlib import Path
import struct
pack=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/Kawasaki.m3pack')
with pack.open('rb') as f:
    _,n,count,b=struct.unpack('<4sIII',f.read(16))
    f.seek(16+n*44)
    table=np.fromfile(f,'<u4',b+1)
    f.seek(int(table[62])*16,1)
    vertices=np.fromfile(f,'<f4',int(table[70]-table[62])*4).reshape(-1,4)[:,[0,2,1]]
for s,row in roads:
    for k in range(10,len(row)-5,30):
        for sign in (-1,1):
            rail=row[k]+side(row)[k]*sign*HALF_SPACING
            # Traffic is resampled by arc length. Check lateral and vertical
            # errors independently of the sub-metre along-track phase.
            nearby=vertices[(abs(vertices-rail)<[.85,.85,.025]).all(1)]-rail
            assert np.any(abs(nearby@side(row)[k])<.06),(s[k],sign)
print("Tsurumi pack rails verified")
