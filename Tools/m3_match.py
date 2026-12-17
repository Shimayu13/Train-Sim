"""E -> F. Audit GSI BldA footprint coverage, then add non-overlapping scenery."""
from pathlib import Path
from collections import Counter
import math,struct,csv
import numpy as np
from PIL import Image,ImageDraw
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree
from m3_rail import read
from m3_bridges import plans

folder=Path('Local/M3')
out=folder/'Match'
data=(out/'before/Ofuna.m3pack').read_bytes()
magic,n,c,g=struct.unpack_from('<4sIII',data)
assert magic==b'M3A4'
route=np.frombuffer(data,'<f4',4*n,16).reshape(-1,4)
profile=np.frombuffer(data,'<f4',4*n,16+16*n).reshape(-1,4)
offset=16+32*n
raw=np.frombuffer(data,'<u4',4*(c+g),offset).reshape(-1,3,4)
xyz=raw.view('<f4')[:,:,:3]
tags=raw[:,0,3]>>24
streams=[bytearray(),bytearray()]
vertex=struct.Struct('<fffI').pack
def tri(a,b,d,color,k=30,cast=True):
    for p in (a,b,d):streams[int(cast)].extend(vertex(*p,color|(k<<24)))
def quad(a,b,d,e,color,k=30,cast=True):
    tri(a,b,d,color,k,cast)
    tri(a,d,e,color,k,cast)
def point(x,h,s):
    i=math.floor(s)+50
    u=s+50-i
    e,z,a,b=route[i]*(1-u)+route[i+1]*u
    return float(e+x*b),float(h+profile[i,0]),float(z-x*a)
def grid(x,z):return round((x+350)*2),round((z+190)*2)
def drawmask(mask,ids):
    pen=ImageDraw.Draw(mask)
    for a,b,d in xyz[ids]:
        pen.polygon([grid(float(p[0]),float(p[2])) for p in (a,b,d)],fill=1)
building=Image.new('L',(2600,12200))
drawmask(building,(tags>=128)|np.isin(tags,[7,23,24,27]))
occupied=building.copy()
drawmask(occupied,np.isin(tags,[26,29,30,31,28]))
pen=ImageDraw.Draw(occupied)
for _,width,_,_,knots in plans:
    pen.line([grid(*point(x,0,t)[::2]) for x,t in knots],fill=1,width=int(2*width+5))
rail=xyz[tags==15].reshape(-1,3)
from scipy.ndimage import maximum_filter1d,minimum_filter1d
rows=np.rint(rail[:,2]).astype(int)+190
lo=np.full(6100,1e5)
hi=-lo.copy()
np.minimum.at(lo,rows,rail[:,0])
np.maximum.at(hi,rows,rail[:,0])
for j,(a,b) in enumerate(zip(minimum_filter1d(lo,19),maximum_filter1d(hi,19))):
    if a<b:pen.rectangle((int((a+344)*2),2*j,int((b+356)*2),2*j+1),fill=1)
ground=xyz[tags==2]
base=ground[np.ptp(ground[:,:,0],axis=1)>3].reshape(-1,3)
terrain=LinearNDInterpolator(base[:,[0,2]],base[:,1])
def station(x,z):
    i=int(np.interp(z,route[:,1],np.arange(n)))
    e,h,a,b=route[i]
    return i-50+(x-e)*a+(z-h)*b,(x-e)*b-(z-h)*a
def pixmask(poly):
    pts=[grid(*p) for p in poly]
    x,y=map(min,zip(*pts))
    w,h=map(max,zip(*pts))
    box=x,y,w+1,h+1
    im=Image.new('L',(w-x+1,h-y+1))
    ImageDraw.Draw(im).polygon([(a-x,b-y) for a,b in pts],fill=1)
    return box,np.asarray(im).astype(bool),pts
def face(a,b,y,h,style,phase):
    bays=max(1,round(math.dist(a,b)/3.18))
    rows=max(1,round(h/3.1))
    pts=[(a[0],y,a[1]),(b[0],y,b[1]),(b[0],y+h,b[1]),(a[0],y+h,a[1])]
    for i in (0,1,2,0,2,3):
        u=(phase+(bays if i in (1,2) else 0))*32
        v=rows*64 if i>1 else 0
        streams[1].extend(vertex(*pts[i],(style<<24)|(v<<12)|u))
def fill(poly,y,h,style,phase):
    # Convex roofs only. Extend the lower skirt into gently sloped terrain.
    roof=[(x,y+h,z) for x,z in poly]
    for j in range(2,len(roof)):tri(roof[0],roof[j-1],roof[j],(0x5c6874,0x78605a,0x73797c)[phase%3],27)
    for j,a in enumerate(poly):
        b=poly[j-1]
        face(a,b,y,h,style,phase)
        quad((a[0],y,a[1]),(b[0],y,b[1]),(b[0],y-2,b[1]),(a[0],y-2,a[1]),0x86827d)
def audit():
    log=[]
    for path in sorted(folder.rglob('*.pbf')):
        name=path.stem
        if name!='rail' and not name[-5:].isdigit():continue
        ty=25879 if name=='rail' else int(name[-5:])
        tx=int(name[:5]) if '-' in name else 58168
        for poly,attr in read(path,ty,tx,b'BldA',True):
            if len(poly)<3:continue
            p=np.array(poly)
            x,z=p.mean(axis=0)
            s,dx=station(x,z)
            if not 0<=s<5550 or abs(dx)>205:continue
            q=np.roll(p,-1,axis=0)
            area=-.5*np.sum(p[:,0]*q[:,1]-p[:,1]*q[:,0])
            if area<18:continue
            box,mask,pts=pixmask(poly)
            overlap=np.asarray(building.crop(box))[mask].mean()
            row=[round(s),round(dx,1),round(area),round(overlap,3),'existing']
            log.append(row)
            if overlap>.1:continue
            if np.asarray(occupied.crop(box))[mask].any():
                row[-1]='reserved'
                continue
            vec=q-p
            turn=np.roll(vec,-1,axis=0)
            if area>2200 or np.max(vec[:,0]*turn[:,1]-vec[:,1]*turn[:,0])>.25:
                row[-1]='complex'
                continue
            if 4960<s<5410 and -53<dx<0:
                row[-1]='photo zone'
                continue
            heights=terrain(p)
            if not np.isfinite(heights).all() or np.ptp(heights)>1.9:
                row[-1]='slope'
                continue
            phase=int(abs(x*9+z*3))%8
            h=3.1*(1 if area<40 else 2 if area<180 else 3 if area<400 else 4)
            fill(poly,float(heights.max())+.04,h,23 if h<10 else 24,phase)
            pen.polygon(pts,fill=1)
            row[-1]='added'
    with (out/'coverage.csv').open('w') as f:
        csv.writer(f).writerows([['m','lateral','area_m2','roof_fraction','action'],*log])
    print(Counter(r[-1] for r in log))
audit()

# Heights below are relative to rail. Use the same skew as the existing crossing.
steel=0x70818a
pale=0xc3cacc
def bar(a,b,w,color=steel,k=30):
    x=np.array(point(*a))
    y=np.array(point(*b))
    f=y-x
    f/=np.linalg.norm(f)
    r=np.cross(f,[0,1,0] if abs(f[1])<.95 else [1,0,0])
    r*=w*.5/np.linalg.norm(r)
    u=np.cross(r,f)
    ring=[r+u,r-u,-r-u,-r+u]
    for i in range(4):
        p,q=ring[i-1],ring[i]
        quad(x+p,x+q,y+q,y+p,color,k)
def slab(x1,x2,y,z1,z2,color):
    quad(point(x1,y,z1),point(x2,y,z1),point(x2,y,z2),point(x1,y,z2),color)
def wall(x,y1,y2,z1,z2,color,k=30):
    quad(point(x,y1,z1),point(x,y2,z1),point(x,y2,z2),point(x,y1,z2),color,k)
def front(z,x1,x2,y1,y2,color):
    quad(point(x1,y1,z),point(x2,y1,z),point(x2,y2,z),point(x1,y2,z),color)
def crossing(x):
    return float(np.interp(x,[-43.6,-18,21],[5361,5369,5382]))
# Y7, Y8, T8, T9: shallow repeated arches, open sides and railing.
for bay in range(6):
    x0=-39+10*bay
    for j in range(12):
        x=x0+j*10/12
        b=x0+(j+1)*10/12
        y=12.06+.68*math.sin(j*math.pi/12)
        v=12.06+.68*math.sin((j+1)*math.pi/12)
        s,t=crossing(x),crossing(b)
        quad(point(x,y,s-2.41),point(b,v,t-2.41),point(b,v,t+2.41),point(x,y,s+2.41),0x9faeb1)
        for side in (-2.41,2.41):
            bar((x,y,s+side),(b,v,t+side),.15,0x557787)
        if j%3==0:
            bar((x,y,s-2.4),(x,y,s+2.4),.078)
            for side in (-2.25,2.25):
                bar((x,9.7,s+side),(x,y,s+side),.094,pale)
        if j%2==0:
            bar((x,7.7,s-2.35),(x,7.7,s+2.35),.14,0x495b65)
    for side in (-2.29,2.29):
        for h in (10.14,11.72):
            bar((x0,h,crossing(x0)+side),(x0+10,h,crossing(x0+10)+side),.084,pale)
        for j in range(25):
            a=x0+j*.4
            bar((a,9.75,crossing(a)+side),(a,10.15,crossing(a)+side),.032)
# Stair climbs toward the left edge of the bridge, outside the freight tracks.
for i in range(54):
    x=-42+i*.34
    y=-.35+(i+1)*9.35/54
    z=crossing(x)-4
    slab(x,x+.34,y,z-1.35,z+1.35,0xaab3b5)
    for side in (-1.3,1.3):
        a=z+side
        b=crossing(x+.34)-4+side
        for dy,w in ((-.21,.4),(1.04,.065),(.61,.038)):
            bar((x,y+dy,a),(x+.34,y+dy+.173,b),w)
        if i%3==0:bar((x,y,a),(x,y+1.04,a),.05)
slab(-24,-21,9,5361.6,5366.5,0x9fa9ae)
for x in (-36,-29,-23):
    bar((x,-4,crossing(x)-4),(x,(x+42)*.51-.72,crossing(x)-4),.54,0x9b9e9b)
# Y2–4: glazed upper frontage, gallery and stairs above the blue river girder.
def frontage(x,start,end,high,glazed):
    wall(x,-4,high,start,end,0x98acb8 if glazed else 0xa8b1bb)
    front(start,x-8,x,-4,high,0x909ca6)
    front(end,x-8,x,-4,high,0x8e9ca5)
    slab(x-8,x,high,start,end,0x717e87)
    wall(x-8,-4,high,start,end,0x849197)
    for t in np.arange(start,end,3):
        b=min(end,t+3)
        if glazed:
            wall(x+.04,7.5,high-.8,t,b,0x4e788a,31)
            wall(x+.04,2.1,5.74,t+.15,b-.15,0x425663,31)
            for s in (t,t+1,t+2):
                bar((x+.1,7.41,s),(x+.1,high-.68,s),.075,pale)
        else:
            if t>start and (t-start)%9==0:
                wall(x+.04,3.7,5.05,t+.27,t+1.84,0x364755,31)
                wall(x+.05,5.05,5.17,t+.18,t+1.96,pale)
            bar((x+.04,.04,t),(x+.04,high,t),.062,0x879099)
    for h in (high,high-.55,.7):
        bar((x,h,start),(x,h,end),.18,pale)
frontage(-30.6,5091,5188,17.9,True)
frontage(-29.6,5249,5299,7.4,False)
for z in range(5104,5188,4):
    slab(-30.6,-25,6.05,z,z+4,0x6b7e86)
    for h,w in ((5.78,.45),(6.48,.055),(7.16,.085)):
        bar((-25,h,z),(-25,h,z+4),w,0x546f80 if h<6 else pale)
    for j in range(8):
        bar((-25,6.03,z+j*.5),(-25,7.19,z+j*.5),.039,pale)
    if z%12==0:bar((-26,-4,z),(-26,5.92,z),.38)
for i in range(40):
    z=5091+i*.33
    h=.05+.15*i
    slab(-29.5,-26.3,h,z,z+.33,0xb1b6b9)
    for x in (-29.45,-26.35):
        for dy,w in ((-.16,.29),(1.04,.067)):
            bar((x,h+dy,z),(x,h+dy+.15,z+.33),w)
        if i%3==0:bar((x,h,z),(x,h+1.04,z),.052)
# An additional lattice at the lip of the station concourse seen in T4–5.
for j in range(28):
    a=-25+j*1.8
    h=7.52 if j%2 else 8.05
    bar((a,h,5189.48),(a+1.8,15.57-h,5189.48),.065,pale)

# DEM5A fades to flat ground around Totsuka in the older mesh. Restore only
# distant terrain, tapering to that mesh outside the mapped building envelope.
dem=np.vstack([np.genfromtxt(folder/f'dem-{i}.txt',delimiter=',') for i in range(6467,6470)])
prev=None
for z in range(4280,5860,16):
    row=[]
    center=np.interp(z,route[:,1],route[:,0])
    v=round(((1-np.arcsinh(np.tan(np.radians(35.354+z/110950)))/np.pi)*8192-6467)*256-.5)
    for x in range(-376,1130,16):
        u=round(((139.531+x/90900+180)/360*16384-14542)*256-.5)
        weight=np.clip((abs(x-center)-295)/85,0,1)*np.clip((z-4440)/180,0,1)
        h=max(0,np.nan_to_num(dem[v,u])-10.32)
        row.append((x,-.68+weight*h,z))
    if prev:
        for a,b,d,e in zip(prev,prev[1:],row[1:],row):
            if max(a[1],b[1],d[1],e[1])>-.67:quad(a,b,d,e,0x526a50,30,False)
    prev=row
# Keep original triangle order inside every 100 m range.
table=np.frombuffer(data,'<u4',118,len(data)-472).reshape(2,59)
parts=[]
bounds=[]
total=0
for original,extra in zip(table,streams[::-1]):
    added=np.frombuffer(extra,'<u4').reshape(-1,3,4)
    north=added.view('<f4')[:,:,2].mean(axis=1)
    bins=np.clip((np.interp(north,route[:,1],np.arange(n)-50)//100).astype(int),0,57)
    bounds.append(total)
    for i,(a,b) in enumerate(zip(original,original[1:])):
        parts.extend((data[offset+16*int(a):offset+16*int(b)],added[bins==i].tobytes()))
        total+=sum(map(len,parts[-2:]))//16
        bounds.append(total)
with (out/'Ofuna.m3pack').open('wb') as f:
    f.write(struct.pack('<4sIII',magic,n,bounds[58],total-bounds[58]))
    f.write(data[16:offset])
    for item in parts:f.write(item)
    f.write(np.array(bounds,dtype='<u4').tobytes())
