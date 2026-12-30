"""Test Tokyo rail pairs and platform edges in the exported JT and JO meshes."""
from pathlib import Path
import struct
import numpy as np

ROOT = Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')

def check(pack, pos, faces):
    path = ROOT / (pack + '.m3pack')
    with path.open('rb') as f:
        tag, n, count, bins = struct.unpack('<4sIII', f.read(16))
        pose = np.fromfile(f, '<f4', n*8).reshape(n,8)
        f.seek(n*(12 if tag==b'KW01' else 4),1)
        offsets = np.fromfile(f, '<u4', bins+1)
        mesh = np.memmap(path,'<u4','r',offset=f.tell(),shape=(count,4))
    tile=pos//100
    raw=mesh[offsets[tile-1]:offsets[tile+2]]
    kind=raw[:,3]>>24
    p=pose[pos]
    xyz=raw.view('<f4')[:,[0,2,1]]-p[[0,1,4]]
    nearby=abs(xyz[:,:2]@p[2:4])<3
    x=xyz[:,0]*p[3]-xyz[:,1]*p[2]
    for labels,left,right,height,gauge in faces:
        surface=x[nearby & (kind==11) & (abs(xyz[:,2]-height-1.10)<.05)]
        rails=x[nearby & (kind==15) & (abs(xyz[:,2]-height)<.2)]
        for edge,sign in [(left,-1),(right,1)]:
            assert np.any(abs(surface-edge)<.08),(labels,edge)
            center=edge+sign*1.7
            for rail in (center-gauge,center+gauge):
                assert np.any(abs(rails-rail)<.08),(labels,rail)
        print(pack,pos,labels,'OK')

check('Kawasaki',28460,[
    ('1/2',-40.7,-31.3,8.5,.567),
    ("3/4",-31.5,-24.5,0,.567),("5/6",-13,-7,0,.567),
    ('7/8',1.68,11.12,0,.567),('9/10',18.68,28.12,0,.567),
    ('20/21',36.7,46.1,0,.751),('22/23',53.7,63.1,0,.751),
    ('14/15',70.7,80.1,0,.751),('16/17',87.7,101.3,0,.751),
    ('18/19',108.9,118.3,0,.751)])
check('YokosukaTokyo',31290,[('4/3',1.7,8.5,0,.567),('2/1',16.2,23,0,.567)])
for start,stop,end in [(28300,46145-17541,28630),(31133,49133-17690,31463)]:
    assert start<=stop-301 and end>=stop+5
