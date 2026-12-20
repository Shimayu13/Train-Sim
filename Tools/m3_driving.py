"""Resample the modelled Yokosuka up road by its own arc length."""
from pathlib import Path
import struct
import numpy as np
from m3_alignment import alignment,up
from m3_survey import sample,n

base=np.array([sample(s) for s in range(-50,n-50)])
offset,lift,_=alignment(base[:,:2],stations=True)
xy=base[:,:2]+base[:,[3,2]]*[1,-1]*offset[up][:,None]
z=np.array([sample(s,True)[0] for s in range(-50,n-50)])+lift
raw=np.column_stack((xy,z))
arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(raw,axis=0),axis=1))]
arc-=arc[50]
stop=arc[5400]
grid=np.arange(-50,int(arc[-1])+1)
assert arc[0]<-49 and 5300<stop<5400 and grid[-1]>stop+100
p=np.column_stack([np.interp(grid,arc,col) for col in raw.T])
if arc[0]>-50:
    p[0]=2*p[1]-p[2]
delta=np.gradient(p,axis=0)
delta/=np.linalg.norm(delta[:,:2],axis=1)[:,None]
heading=np.unwrap(np.arctan2(delta[:,0],delta[:,1]))
curve=np.gradient(heading)
# This road has no bank in m3_pack. Preserve its actual rail plane.
rows=np.column_stack((p[:,:2],delta[:,:2],p[:,2],delta[:,2],np.zeros(len(p)),curve))
assert np.isfinite(rows).all() and max(abs(rows[:,5]))<.06
assert max(abs(np.linalg.norm(np.diff(p,axis=0),axis=1)-1))<.003
assert np.linalg.norm(np.array([np.interp(stop,grid,c) for c in p.T])-raw[5400])<.02
out=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/YokosukaUp.bin')
out.write_bytes(struct.pack('<4sId',b'YU01',len(rows),stop)+rows.astype('<f4').tobytes())
print(stop,len(rows),delta[:,2].min(),delta[:,2].max(),abs(curve).max())
