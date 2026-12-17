"""K: extend the Kashio valley backdrop using local DEM5A and BldA tiles."""
from pathlib import Path
from collections import Counter
import struct,csv,math
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt, map_coordinates, gaussian_filter
from scipy.interpolate import RegularGridInterpolator
from m3_bins import append_bins
from m3_rail import read

root=Path('Local/M3')
out=root/'Skyline'
out.mkdir(exist_ok=True)
data=(root/'Grove/Ofuna.m3pack').read_bytes()
magic,n,c,g=struct.unpack_from('<4sIII',data)
assert magic==b'M3A4'
route=np.frombuffer(data,'<f4',n*4,16).reshape(-1,4)
raw=np.frombuffer(data,'<u4',(c+g)*4,16+32*n).reshape(-1,3,4)
tag=raw[:,0,3]>>24
xyz=raw.view('<f4')[:,:,:3]
rng=np.random.default_rng(3231)
counts=Counter()
log=[]
streams=[bytearray(),bytearray()]
pack=struct.Struct('<fffI').pack
def tri(a,b,d,color,k):
    for p in (a,b,d):streams[0].extend(pack(*p,color|(k<<24)))
def quad(a,b,d,e,color,k):
    tri(a,b,d,color,k)
    tri(a,d,e,color,k)
def center(z):return np.interp(z,route[:,1],route[:,0])
def pixel(x,z):return round(x+500),round(z+200)
mask=Image.new('L',(2100,6200))
pen=ImageDraw.Draw(mask)
for face in xyz[(tag>=128)|np.isin(tag,[7,23,24,26,27,29])]:
    pen.polygon([pixel(float(x),float(z)) for x,y,z in face],fill=1)
# Interpolate voids from the nearest available sample, never read across a tile edge.
dem=np.vstack([np.genfromtxt(root/f'dem-{i}.txt',delimiter=',') for i in range(6467,6470)])
invalid=~np.isfinite(dem)
dem=dem[tuple(distance_transform_edt(invalid,return_distances=False,return_indices=True))]
xs=np.arange(-400,1521,16)
zs=np.arange(-128,5857,16)
xx,zz=np.meshgrid(xs,zs)
u=((139.531+xx/90900+180)/360*16384-14542)*256-.5
v=((1-np.arcsinh(np.tan(np.radians(35.354+zz/110950)))/np.pi)*8192-6467)*256-.5
elevation=map_coordinates(dem,[v,u],order=1,mode='nearest')-10.77
offset=abs(xx-center(zz))
# Blend in beyond the near buildings. J already contains part of the distant relief.
blend=np.clip((offset-275)/95,0,1)
height=np.maximum(-.65,elevation)-6*(1-blend)
for i,j in zip(*np.where((offset[:-1,:-1]>265)&(offset[:-1,:-1]<980))):
    pts=[(xs[b],height[a,b],zs[a]) for a,b in ((i,j),(i+1,j),(i+1,j+1),(i,j+1))]
    quad(*pts,0x526a50,30)
    counts['terrain']+=1
# Retain the original ground levels nearer the line for foundations and vegetation.
ground=xyz[tag==2].reshape(-1,3)
from scipy.interpolate import LinearNDInterpolator
near=LinearNDInterpolator(ground[:,[0,2]],ground[:,1],fill_value=-.68)
surface=np.maximum(height,near(xx,zz))
surface=np.maximum(surface,-.68)
level=RegularGridInterpolator((zs,xs),surface)
def available(x,z,r):
    a,b=pixel(x,z)
    return not mask.crop((a-r,b-r,a+r+1,b+r+1)).getbbox()
def building(x,z,w,d,t,base,top,color):
    a=complex(x,z)
    ring=[a+t*complex(i*w,j*d)*.5 for i,j in ((-1,-1),(-1,1),(1,1),(1,-1))]
    lo=[(q.real,base,q.imag) for q in ring]
    hi=[(q.real,top,q.imag) for q in ring]
    for j in range(4):quad(lo[j-1],lo[j],hi[j],hi[j-1],color,1)
    quad(*hi,0x777b7c,27)
for path in sorted(root.rglob('*.pbf')):
    name=path.stem
    if name!='rail' and not name[-5:].isdigit():continue
    ty=25879 if name=='rail' else int(name[-5:])
    tx=int(name[:5]) if '-' in name else 58168
    for poly in read(path,ty,tx,b'BldA'):
        if len(poly)<3:continue
        q=np.array([complex(*p) for p in poly])
        x,z=q.mean().real,q.mean().imag
        if not (0<z<5780 and -370<x<1470 and 215<abs(x-center(z))<740):continue
        sides=np.roll(q,-1)-q
        area=-.5*(q.conjugate()*sides).imag.sum()
        if not 48<area<2600:continue
        t=sides[np.argmax(abs(sides))]
        t/=abs(t)
        local=q/t
        w,d=np.ptp(local.real),np.ptp(local.imag)
        if min(w,d)<4 or max(w,d)>65 or area<.62*w*d:continue
        mid=t*complex(local.real.min()+w/2,local.imag.min()+d/2)
        x,z=mid.real,mid.imag
        r=math.ceil(math.hypot(w,d)/2)
        if x-r<xs[0] or x+r>xs[-1] or z+r>zs[-1] or not available(x,z,r):continue
        h=level([(b,a) for a,b in poly])
        if np.ptp(h)>5:continue
        floors=int(rng.integers(2,4) if area<145 else rng.integers(3,6) if area<420 else rng.integers(4,10))
        roof=h.mean()+3.1*floors
        building(x,z,.94*w,.94*d,t,h.min()-3,roof,int(rng.choice([0xc6beb0,0xb1b6ba,0xd2d1c9,0xac9e90,0x999996])))
        if floors>4:building(x,z,w*.28,d*.4,t,roof-.2,roof+2.75,0x9d9e99)
        a,b=pixel(x,z)
        pen.rectangle((a-r,b-r,a+r,b+r),fill=1)
        log.append(('building',round(x,1),round(z,1),floors))
        counts['building']+=1

# The correlated field breaks up woodland edges. Avoid the low river plain.
density=gaussian_filter(rng.normal(size=xx.shape),2.6)
for i,j in zip(*np.where((offset>225)&(offset<920)&(surface>7)&(density>-.075))):
    x,z=xs[j],zs[i]
    if x<-375 or x>1490 or z<0 or z>5830:continue
    if not available(float(x),float(z),10):continue
    h=surface[i,j]
    if h<16 and density[i,j]<.075:continue
    log.append(('wood',x,z,''))
    counts['wood']+=1
    hue=int(rng.choice([0x546b39,0x455e39,0x667f46,0x627640,0x4b6540]))
    for _ in range(2):
        px,pz=x+rng.uniform(-8,8),z+rng.uniform(-8,8)
        radius=rng.uniform(5.3,9.4)
        y=h+rng.uniform(1,5)
        ring=[(px+radius*math.cos(a),y+rng.uniform(-1,1),pz+radius*math.sin(a)) for a in np.arange(5)*math.tau/5]
        upper=[(px+.62*(a-px),y+radius*.61+(b-y)*.54,pz+.62*(d-pz)) for a,b,d in ring]
        peak=(px+rng.uniform(-1,1),y+radius*.78,pz)
        for k in range(5):
            quad(ring[k],ring[k-1],upper[k-1],upper[k],hue,6)
            tri(upper[k],upper[k-1],peak,hue,6)
            tri(ring[k-1],ring[k],(px,h-8,pz),0x3c5335,6)
        counts['crowns']+=1
append_bins(data,route,streams,out)
with (out/'skyline.csv').open('w',newline='') as f:
    csv.writer(f).writerows([('type','east','north','estimated_floors'),*log])
print(counts,len(streams[0])/1e6,'MB')
