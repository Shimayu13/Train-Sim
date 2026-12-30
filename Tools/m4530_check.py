"""Check continuity at both Yokohama seams and clearance along the Keikyu curve."""
import json
from pathlib import Path
import numpy as np
import m4530_stations as scene

r=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
road=np.fromfile(r/'Kawasaki.m3pack','<f4',28701*8,offset=16).reshape(-1,8)
main=road[:,[0,1,4]].astype(float)
n,w=json.load(open('Local/M455/map.json'))
def project(xy):
    j=np.searchsorted(road[:,1]+.65*road[:,0],xy[:,1]+.65*xy[:,0]).clip(0,len(road)-1)
    for _ in range(3):
        j=(j+np.rint(((xy-road[j,:2])*road[j,2:4]).sum(1)).astype(int)).clip(0,len(road)-1)
    return j,((xy-road[j,:2])*road[j,2:4][:,::-1]*[1,-1]).sum(1)

rows=[]
scene.keikyu(main,w,lambda ids:np.array([n[k] for k in ids]),project,lambda p,*args,**opts:rows.append(p))
ends=json.loads(Path('Local/M453/E/station.json').read_text())['routes']
for label,p in zip(('KK2','KK1'),rows):
    v=np.diff(np.vstack([ends[label][-2],p]),axis=0)
    assert np.linalg.norm(p[0]-ends[label][-1])<1e-4
    assert np.max(np.linalg.norm(v,axis=1))<1.1
    assert np.min(np.linalg.norm(v,axis=1))>.85
    print(label,'join change',np.linalg.norm(v[0]-v[1]))
gap=min(np.linalg.norm(rows[1]-pt,axis=1).min() for pt in rows[0])
print('KK minimum gap',gap)
assert gap>3.6
