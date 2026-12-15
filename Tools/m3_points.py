"""Export both up tracks to Blender without requiring numpy in Blender."""
import json
from pathlib import Path
import numpy as np
from m3_survey import sample,n
from m3_alignment import alignment,up

line=np.array([sample(i) for i in range(-50,n-50)])
profile=np.array([sample(i,True) for i in range(-50,n-50)])
offset,lift,_=alignment(line[:,:2])
main=np.column_stack((line[:,:2],profile[:,0]))
right=line[:,[3,2]]*[1,-1]
right/=np.linalg.norm(right,axis=1)[:,None]
yu=main+np.column_stack((right*offset[up][:,None],lift))
tracks={}
for name,p in [('T',main),('Y',yu)]:
    delta=np.gradient(p,axis=0)
    speed=np.linalg.norm(delta[:,:2],axis=1)
    delta/=speed[:,None]
    bank=np.zeros(n)
    curvature=np.gradient(np.unwrap(np.arctan2(delta[:,0],delta[:,1])))/speed
    if name=='T':
        delta[:,:2]=line[:,2:]
        delta[:,2],bank,curvature=profile[:,1:].T
    tracks[name]=np.column_stack((p,delta,bank,curvature)).tolist()
Path('Local/M3/tracks.json').write_text(json.dumps(tracks,allow_nan=False))

# Keep the signed offsets separate from absolute lateral stationing.
from m3_osm import survey
osm=survey(line[:,:2])
s=slice(50,5401)
residuals=np.column_stack((osm['main'],offset[up]-(osm['yu']-osm['main'])))[s]
assert np.isfinite(residuals).all()
np.savetxt('Local/M3/residuals.csv',np.column_stack((np.arange(5351),residuals)),
           delimiter=',',header='m,main_osm_offset_m,yu_relative_error_m',comments='',fmt=['%d','%.4f','%.4f'])
for name,col in zip(('T','Y'),residuals.T):
    i=abs(col).argmax()
    print(name,'maximum absolute offset',i,round(abs(col[i]),2))
