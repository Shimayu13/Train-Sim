"""Check installed or staged Kasama geometry, including the former cut at 1376."""
import sys
from pathlib import Path
import numpy as np
from m46_apply import read,res
from m3_alignment import alignment,negishi

folder=Path('Local/M46/Kasama') if '--staged' in sys.argv else res
line=np.frombuffer(read(folder/'Ofuna.m3pack')[0],'<f4').reshape(2,-1,4)[0]
offsets=alignment(line[:,:2])[0]
for name in ('Ofuna','Yokohama'):
    route,mesh,bins=read(folder/(name+'.m3pack'))
    assert route==read(res/(name+'.m3pack'))[0]
    obj=mesh[bins[0,5]:bins[0,22]].view('<u4').reshape(-1,3,4)
    for rgb in (0xc1c0b7,0x939486,0x81837c,0x13766e63,0x858d90):
        assert np.any(obj[:,0,3]==rgb),(name,hex(rgb))
    ground=mesh[bins[1,11]:bins[1,16]].view('<u4').reshape(-1,3,4)
    crowns=ground[ground[:,0,3]==0x0fc5c5c0].view('<f4')[:,:,[0,2]]
    for r in negishi:
        p=line[:,:2]+line[:,[3,2]]*[1,-1]*offsets[r][:,None]
        for t in range(1320,1401,2):
            i=t+50
            tangent=p[i+1]-p[i-1]
            tangent/=np.linalg.norm(tangent)
            for side in (-1,1):
                target=p[i]+side*.567*tangent[::-1]*[1,-1]
                assert np.min(np.linalg.norm(crowns-target,axis=2))<.04,(name,t,r,side)
    print(name,'82 sections, both rails, RC bents, steel girders, lattice and screen present')
