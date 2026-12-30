"""Check approach alignment against both installed camera paths."""
import numpy as np
from m46_apply import read,res
from m3_alignment import alignment,up

line=np.frombuffer(read(res/'Ofuna.m3pack')[0],'<f4').reshape(2,-1,4)[0]
offsets=alignment(line[:,:2])[0]
x=offsets[up]
# Bridge approach should open gradually without a second tight reverse bend.
slope=np.diff(x[5050:5120])
assert np.all((-0.032<slope)&(slope<-.024)),(slope.min(),slope.max())
target=line[:,:2]+line[:,[3,2]]*[1,-1]*x[:,None]
for road in ('YokosukaUp','YokohamaUp'):
    path=np.fromfile(res/(road+'.bin'),'<f4',offset=16).reshape(-1,8)
    errors=[]
    for i in range(4952,5223):
        a=path[i-4:i+5]
        row=a[np.argmin(np.linalg.norm(a[:,:2]-target[i],axis=1))]
        errors.append(abs((row[:2]-target[i])@[row[3],-row[2]]))
    print(road,'peak lateral error (m)',max(errors))
    assert max(errors)<.025

# Intersect the two running surfaces of each Negishi track with its own
# normal plane. A cross-section parallel to JT masks gauge compression.
from m3_alignment import negishi
for name in ('Ofuna','Yokohama'):
    _,data,bins=read(res/(name+'.m3pack'))
    tri=data[bins[1,10]:bins[1,15]].view('<f4').reshape(-1,3,4)
    tri=tri[tri[:,0,3].view('<u4')==0x0fc5c5c0][:,:,[0,2]]
    assert len(tri)
    for r in negishi:
        pos=line[:,:2]+line[:,[3,2]]*[1,-1]*offsets[r][:,None]
        for t in range(1102,1320,2):
            i=t+50
            tangent=pos[i+1]-pos[i-1]
            tangent/=np.linalg.norm(tangent)
            delta=tri-pos[i]
            along=delta@tangent
            mask=(along.min(1)<=0)&(along.max(1)>=0)
            x=delta[mask]@[tangent[1],-tangent[0]]
            for sign in (-1,1):
                assert np.min(abs(x-.567*sign))<.034,(name,r,t)
    print(name,'218 Negishi rail sections')
