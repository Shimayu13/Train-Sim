"""Measure Shinagawa cross sections in the delivered mesh, including both views."""
from pathlib import Path
import struct
import numpy as np

root=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
def read(name):
    path=root/(name+'.m3pack')
    with path.open('rb') as f:
        tag,n,count,bins=struct.unpack('<4sIII',f.read(16))
        pose=np.fromfile(f,'<f4',8*n).reshape(n,8)
        f.seek((12 if tag==b'KW01' else 4)*n,1)
        offsets=np.fromfile(f,'<u4',bins+1)
        data=np.memmap(path,'<u4','r',offset=f.tell(),shape=(count,4))
    return pose,offsets,data

jt=read('Kawasaki')
jo=read('YokosukaTokyo')

def section(pack,i):
    pose,off,mesh=pack
    anchor=jt[0][i]
    tile=np.argmin(np.linalg.norm(pose[:,:2]-anchor[:2],axis=1))//100
    raw=mesh[off[tile-2]:off[tile+3]]
    xyz=raw.view('<f4')[:,[0,2,1]]-anchor[[0,1,4]]
    x=xyz[:,0]*anchor[3]-xyz[:,1]*anchor[2]
    d=xyz[:,:2]@anchor[2:4]
    kind=raw[:,3]>>24
    rails=x[(abs(d)<1.3)&(kind==15)&(abs(xyz[:,2])<.1)]
    edges=x[(abs(d)<1.3)&(kind==11)&(abs(xyz[:,2]-1.10)<.03)]
    return rails,edges

for i in (21660,21720,21780):
    rails,edges=section(jt,i)
    for label,center in [(1,-46.5),(3,-32.2),(4,-15.8),(5,-12),(6,0),(7,4),(8,15),(9,19)]:
        for sign in (-1,1):
            assert min(abs(rails-center-sign*.567))<.08,(i,label,sign)
        direction=1 if label in (3,5,7,9) else -1
        assert min(abs(edges-center-direction*1.7))<.08,(i,label)
    # Imported track 11/12 edges should coincide in world coordinates.
    shared=section(jo,i)
    for name,first,second in zip(('rails','edges'),(rails,edges),shared):
        west=first[(first>25)&(first<65)]
        assert len(west) and len(second)
        for x in np.unique(west):
            assert min(abs(second-x))<.1,(i,name,x)
    print(i,'west platforms and common station verified')
