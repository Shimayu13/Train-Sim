"""Shared half-metre occupancy grid and building primitives."""
import struct
from collections import Counter
import numpy as np
from PIL import Image,ImageDraw
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import minimum_filter1d,maximum_filter1d

from types import SimpleNamespace

def prepare(source):
    data=source.read_bytes()
    magic,n,c,g=struct.unpack_from('<4sIII',data)
    assert magic==b'M3A4'
    route=np.frombuffer(data,'<f4',4*n,16).reshape(-1,4)
    raw=np.frombuffer(data,'<u4',4*(c+g),16+32*n).reshape(-1,3,4)
    tag=raw[:,0,3]>>24
    xyz=raw.view('<f4')[:,:,:3]
    streams=[bytearray(),bytearray()]
    counts=Counter()

    def pos(v):return complex(v[0],v[2])
    def grid(p):return round((p.real+300)*2),round((p.imag+180)*2)
    mask=Image.new('L',(2600,12200))
    draw=ImageDraw.Draw(mask)
    def mark(faces,code):
        for face in faces:draw.polygon([grid(pos(v)) for v in face],fill=code)
    mark(xyz[(tag>=128)|np.isin(tag,[1,7,23,24,27])],1)
    buildings=mask.copy()
    mark(xyz[np.isin(tag,[6,25,26,28,30,31])],2)
    mark(xyz[tag==29],3)
    rail=xyz[tag==15].reshape(-1,3)
    rows=np.rint(rail[:,2]).astype(int)+180
    west=np.full(6100,1.e5)
    east=-west.copy()
    np.minimum.at(west,rows,rail[:,0])
    np.maximum.at(east,rows,rail[:,0])
    for j,(lo,hi) in enumerate(zip(minimum_filter1d(west,17),maximum_filter1d(east,17))):
        if lo<hi:draw.rectangle((int(2*(lo+295)),2*j,int(2*(hi+305)),2*j+1),fill=4)
    base=xyz[tag==2]
    base=base[np.ptp(base[:,:,0],axis=1)>3].reshape(-1,3)
    terrain=LinearNDInterpolator(base[:,[0,2]],base[:,1])
    def ground(p):return float(terrain(p.real,p.imag))
    pack=struct.Struct('<fffI').pack
    def box(p,t,w,d,y,h,col,k=30):
        corners=[p+t*(x*w+1j*z*d)*.5 for x,z in ((-1,-1),(1,-1),(1,1),(-1,1))]
        v=[pack(q.real,level,q.imag,col|(k<<24)) for level in (y,y+h) for q in corners]
        streams[int(h>.32 or y>2)].extend(b''.join(v[i] for i in
            (0,1,2,0,2,3,4,6,5,4,7,6,0,4,5,0,5,1,1,5,6,1,6,2,2,6,7,2,7,3,3,7,4,3,4,0)))

    return SimpleNamespace(data=data,route=route,xyz=xyz,tag=tag,raw=raw,streams=streams,counts=counts,pos=pos,grid=grid,mask=mask,draw=draw,buildings=buildings,terrain=terrain,ground=ground,pack=pack,box=box)
