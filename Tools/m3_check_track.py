"""Check the shipped track pack, optionally against a baseline path."""
from pathlib import Path
import struct
import sys
import numpy as np
from m3_track import Track, HALF_SPACING, RAIL, CROWN, PLATE, CONCRETE, OXIDE, BALLAST

for bank in (-.1,0,.1):
    faces=[]
    track=Track(lambda x,y,t:(x,y,t),lambda *args:faces.append(args))
    path=lambda t:(0,0,bank)
    track.rails(path,0,2)
    track.bed(path,0,2)
    track.sleeper(path,0)
    def heights(kind):
        return [y-x*bank for *points,color,k in faces if k==kind for x,y,t in points]
    assert abs(max(heights(CROWN)))<1e-8
    assert max(heights(BALLAST))<max(heights(CONCRETE))<max(heights(PLATE))
    assert abs(2*HALF_SPACING+2*RAIL[5][0]-1.067)<1e-8

pack=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/Ofuna.m3pack')
with pack.open('rb') as f:
    magic,n,c,g=struct.unpack('<4sIII',f.read(16))
    assert magic==b'M3A4'
    route=f.read(32*n)
if len(sys.argv)>1:
    with open(sys.argv[1],'rb') as old:
        assert old.read(8)==struct.pack('<4sI',magic,n)
        old.seek(16)
        assert route==old.read(32*n)
assert pack.stat().st_size==16+len(route)+16*(c+g)+118*4
verts=np.memmap(pack,'<u4','r',offset=16+len(route),shape=(c+g,4))
assert np.isfinite(verts.view('<f4')[:,:3]).all()
tags=verts[:,3]>>24
for k in (BALLAST,CROWN,OXIDE,CONCRETE,PLATE):
    mask=tags.reshape(-1,3)==k
    assert mask.any() and (mask[:,0]==mask[:,1]).all() and (mask[:,1]==mask[:,2]).all()
    print(k,mask[:,0].sum(),'triangles')
table=np.fromfile(pack,'<u4',offset=pack.stat().st_size-118*4).reshape(2,59)
assert table[:,0].tolist()==[0,c] and table[:,-1].tolist()==[c,c+g]
assert (table[:,1:]>=table[:,:-1]).all() and (table%3==0).all()
