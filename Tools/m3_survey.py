"""Audit the built M3A4 route against GSI DEM5A z14. No Blender required."""
import math
import struct
from pathlib import Path
from statistics import median

folder=Path('Local/M3')
data=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/Ofuna.m3pack').read_bytes()
magic,n=struct.unpack_from('<4sI',data)
assert magic==b'M3A4'
def sample(s,profile=False):
    return struct.unpack_from('<4f',data,16+16*(s+50+profile*n))

def tile(s):
    x,y,_,_=sample(s)
    lon,lat=139.531+x/90900,35.354+y/110950
    return ((lon+180)/360*16384,(1-math.asinh(math.tan(math.radians(lat)))/math.pi)*8192)

def survey():
    tiles={}
    def ground(s):
        x,y=tile(s)
        key=int(x),int(y)
        if key not in tiles:
            assert key[0]==14542
            tiles[key]=[row.split(',') for row in (folder/f'dem-{key[1]}.txt').read_text().splitlines()]
        v=tiles[key][int(y*256)%256][int(x*256)%256].strip()
        return None if v=='e' else float(v)
    print('s(m),DEM5A(m),model(m),grade(permille),Rmin(m) within 100m')
    for s in [*range(0,5350,200),5350]:
        h=[ground(i) for i in range(s-40,s+51,5)]
        z,g,_,_=sample(s,True)
        k=max(abs(sample(i,True)[3]) for i in range(max(s-100,0),min(s+100,5350)+1))
        print(s,median(v for v in h if v!=None),round(10.32+z,2),round(g*1000,2),round(1/max(k,1e-9)),sep=',')

if __name__=='__main__':
    survey()
