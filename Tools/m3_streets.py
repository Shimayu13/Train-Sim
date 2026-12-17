"""Add GSI RdCL streets and estimated residential details to the D pack."""
import math, struct
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
from PIL import Image,ImageDraw
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree
from scipy.ndimage import minimum_filter1d, maximum_filter1d
from m3_rail import read

folder=Path('Local/M3')
out=folder/'Streets'
data=(out/'before/Ofuna.m3pack').read_bytes()
magic,n,c,g=struct.unpack_from('<4sIII',data)
assert magic==b'M3A4'
start=16+n*32
route=np.frombuffer(data,'<f4',n*4,16).reshape(-1,4)
raw=np.frombuffer(data,'<u4',(c+g)*4,start).reshape(-1,3,4)
tag=raw[:,0,3]>>24
assert not np.isin(tag,[29,30,31]).any()
xyz=raw.view('<f4')[:,:,:3]
counts=Counter()
rng=np.random.default_rng(3225)
# Local east/north in metres; complex multiplication rotates a street frame.
def pos(a):return complex(a[0],a[2])
def pt(p,h):return (p.real,h,p.imag)
def grid(p):return round((p.real+300)*2),round((p.imag+180)*2)
def axis(p):return round(p.imag)+180
def groups(mask):
    for face in xyz[mask]:
        yield [grid(pos(v)) for v in face]
mask=Image.new('L',(2600,12200))
pen=ImageDraw.Draw(mask)
for face in groups((tag>=128)|np.isin(tag,[1,7,23,24,27,26])):
    pen.polygon(face,fill=1)
# Preserve the full rail fan, including flyovers, even between widely separated roads.
rail=xyz[tag==15].reshape(-1,3)
rows=np.rint(rail[:,2]).astype(int)+180
west=np.full(6100,1.e5)
east=-west.copy()
np.minimum.at(west,rows,rail[:,0])
np.maximum.at(east,rows,rail[:,0])
west=minimum_filter1d(west,17)-4.5
east=maximum_filter1d(east,17)+4.5
for j,(a,b) in enumerate(zip(west,east)):
    if a<b:pen.rectangle((int(2*(a+300)),j*2,int(2*(b+300)),j*2+1),fill=1)
for face in groups(tag==28):pen.polygon(face,fill=1)
# Interpolate the actual emitted ground, excluding the strips on the railway embankment.
base=xyz[tag==2]
base=base[np.ptp(base[:,:,0],axis=1)>3].reshape(-1,3)
terrain=LinearNDInterpolator(base[:,[0,2]],base[:,1])
def height(p):
    return float(terrain(p.real,p.imag))
def clear(p,r=0):
    x,y=grid(p)
    k=math.ceil(2*r)
    if x<=k or y<=k or x+k>=mask.width or y+k>=mask.height:return False
    return not mask.crop((x-k,y-k,x+k+1,y+k+1)).getbbox()
def reserve(p,r):
    x,y=grid(p)
    k=math.ceil(2*r)
    pen.rectangle((x-k,y-k,x+k,y+k),fill=1)

streams=[bytearray(),bytearray()]
pack=struct.Struct('<fffI').pack
def tri(a,b,d,color,kind=30,cast=False):
    bits=color|(kind<<24)
    streams[int(cast)].extend(pack(*a,bits)+pack(*b,bits)+pack(*d,bits))
def quad(a,b,c,d,color,kind=30,cast=False):
    tri(a,b,c,color,kind,cast)
    tri(a,c,d,color,kind,cast)
def rect(p,t,w,l,y):
    return [pt(p+t*(x*w+1j*z*l)*.5,y) for x,z in ((-1,-1),(1,-1),(1,1),(-1,1))]
def block(p,t,w,l,y,h,color,kind=30,scale=1):
    lo,hi=rect(p,t,w,l,y),rect(p,t,w*scale,l*scale,y+h)
    cast=h>.34 or y>3
    quad(*hi,color,kind,cast)
    for i in range(4):quad(lo[i-1],lo[i],hi[i],hi[i-1],color,kind,cast)
def roads():
    seen=set()
    for path in sorted(folder.rglob('*.pbf')):
        name=path.stem
        if name!='rail' and not name[-5:].isdigit():continue
        y=25879 if name=='rail' else int(name[-5:])
        x=int(name[:5]) if '-' in name else 58168
        for line,props in read(path,y,x,b'RdCL',True):
            if props.get('vt_code') not in (2701,2711) or props.get('vt_lvorder',0):continue
            rank=props.get('vt_rnkwidth',b'')
            width=7.2 if rank.startswith((b'5.5',b'13',b'19')) else 4.1 if rank.startswith(b'3m-') else 2.25
            pts=[]
            for v in line:
                p=complex(*v)
                if not pts:pts.append(p);continue
                a=pts[-1]
                if abs(p-a)<.1:continue
                steps=math.ceil(abs(p-a)/4)
                pts.extend(a+(p-a)*j/steps for j in range(1,steps+1))
            if len(pts)<2:continue
            tangents=[(b-a)/abs(b-a) for a,b in zip(pts,pts[1:])]
            normals=[]
            for a,b in zip(tangents[:1]+tangents,tangents+tangents[-1:]):
                normals.append(1j*(a+b)/max(1.3,1+(a.conjugate()*b).real))
            for a,b,u,v in zip(pts,pts[1:],normals,normals[1:]):
                mid=(a+b)/2
                if not 60<mid.imag<5410:continue
                dx=mid.real-np.interp(mid.imag,route[:,1],route[:,0])
                if abs(dx)>150 or west[axis(mid)]<mid.real<east[axis(mid)]:continue
                key=tuple(sorted((grid(a),grid(b))))
                if key in seen:continue
                seen.add(key)
                if not clear(mid,.3) or not clear(a) or not clear(b):continue
                yield a,b,u,v,width/2

sections=list(roads())
banks=[p+d*q*r for a,b,u,v,r in sections for p,q in ((a,u),(b,v)) for d in (-1,1)]
samples=terrain([(p.real,p.imag) for p in banks]).reshape(-1,4)
# The D mesh and a fresh Delaunay interpolation can choose opposite diagonals.
# Sample emitted terrain faces under each strip, then share the required lift
# between touching ends so a crest cannot expose grass through the asphalt.
faces=xyz[tag==2].astype(float)
faces=faces[(np.ptp(faces[:,:,0],axis=1)>3)&(np.ptp(faces[:,:,0],axis=1)<30)]
tree=cKDTree(faces.mean(axis=1)[:,[0,2]])
def ground_at(points):
    xy=np.column_stack((points.real,points.imag))
    tri=faces[tree.query(xy,k=8)[1]]
    a,b,d=tri[:,:,0],tri[:,:,1]-tri[:,:,0],tri[:,:,2]-tri[:,:,0]
    det=b[:,:,0]*d[:,:,2]-b[:,:,2]*d[:,:,0]
    det[abs(det)<1.e-8]=np.nan
    x=xy[:,0,None]-a[:,:,0]
    z=xy[:,1,None]-a[:,:,2]
    u=(x*d[:,:,2]-z*d[:,:,0])/det
    v=(z*b[:,:,0]-x*b[:,:,2])/det
    return np.where((u>=-1.e-5)&(v>=-1.e-5)&(u+v<=1.00001),
                    a[:,:,1]+u*b[:,:,1]+v*d[:,:,1],-np.inf).max(axis=1)
ends=np.array(banks).reshape(-1,4)
lift=np.zeros(len(sections))
for along in (0,.33,.67,1):
    for across in (0,.25,.5,.75,1):
        weights=np.array([(1-along)*(1-across),(1-along)*across,along*(1-across),along*across])
        lift=np.maximum(lift,ground_at(ends@weights)-samples@weights)
junction=defaultdict(float)
for (a,b,*_),extra in zip(sections,lift):
    for p in (a,b):junction[grid(p)]=max(junction[grid(p)],min(.42,extra))
sites=[]
for (a,b,u,v,r),hs in zip(sections,samples):
    if not np.isfinite(hs).all() or np.ptp(hs)>2.65:continue
    if any(not clear(p+q*d*r) for p,q in ((a,u),(b,v)) for d in (-1,1)):continue
    hs=hs+np.repeat([junction[grid(a)],junction[grid(b)]],2)
    def strip(x,z,dy,color,kind=29):
        def edge(p,q,i,w):
            y=hs[i]+(hs[i+1]-hs[i])*(w/r+1)*.5
            return pt(p+q*w,y+.054+dy)
        quad(edge(a,u,0,x),edge(a,u,0,z),edge(b,v,2,z),edge(b,v,2,x),color,kind)
    def skirt(w,dy,color):
        def lip(p,q,i):
            h=hs[i]+(hs[i+1]-hs[i])*(w/r+1)*.5+.054+dy
            return pt(p+q*w,h),pt(p+q*w,h-.64)
        a0,a1=lip(a,u,0)
        b0,b1=lip(b,v,2)
        quad(a0,b0,b1,a1,color)
    strip(-r,r,0,0x55575a)
    for side in (-1,1):
        w=r*side
        skirt(w,0,0x565454)
        if r>=2:strip(w-side*.31,w-side*.215,.014,0xdcdace,30)
        if r>3 and all(clear(p+q*(w+side*.73),.65) for p,q in ((a,u),(b,v))):
            skirt(w+side*1.35,.105,0x827f78)
            strip(w,w+side*1.35,.105,0x979593,30)
            strip(w,w+side*.14,.13,0xcac6ba,30)
            quad(pt(a+u*w,hs[int(side>0)]+.054),pt(b+v*w,hs[2+int(side>0)]+.054),
                 pt(b+v*w,hs[2+int(side>0)]+.185),pt(a+u*w,hs[int(side>0)]+.185),0xb9b7ae)
    if r>3 and counts['roads']%2==0:strip(-.064,.064,.017,0xe7e3d3,30)
    sites.append((a,b,r))
    counts['roads']+=1
print('street segments',len(sites),flush=True)
# Reserve the pavement and utilities separately from the rail clearance.
for a,b,r in sites:
    pen.line((grid(a),grid(b)),fill=1,width=round(4*(r+(1.35 if r>3 else 0))))
def car(p,t,y):
    paint=int(rng.choice([0xe3e2dd,0x474d57,0xc3c5c3,0x4d6480,0x742c2d,0x283036]))
    block(p,t,1.74,4.08,y+.19,.55,paint)
    block(p+.18j*t,t,1.69,2.98,y+.74,.69,0x354552,31,.78)
    block(p+.18j*t,t,1.37,2.38,y+1.43,.087,paint)
    for sign in (-1,1):
        block(p+sign*.77*t+.18j*t,t,.085,.112,y+.71,.72,0x242932)
        block(p+t*sign*2.055j,t,.62,.035,y+.33,.17,0xf0ebde)
        block(p+t*(sign*.906-.83j),t,.19,.235,y+.83,.102,paint)
        block(p+t*(sign*.875+.29j),t,.025,.225,y+.61,.048,0xb9b9b6)
        for end in (-1,1):
            wheel=p+t*(sign*.815+end*1.31j)
            for r,w,col in ((.306,.19,0x242529),(.164,.203,0xa9aaa7)):
                def rim(i,d):
                    angle=i*math.pi/5
                    return pt(wheel+t*(sign*w*d+1j*r*math.cos(angle)),y+.305+r*math.sin(angle))
                for i in range(10):
                    tri(pt(wheel+t*sign*w*.5,y+.305),rim(i,.5),rim(i+1,.5),col)
                    if r>.2:quad(rim(i,.5),rim(i+1,.5),rim(i+1,-.5),rim(i,-.5),col)
            block(p+t*(sign*.60+end*2.043j),t,.38,.036,y+.49,.155,0xffeee2 if end<0 else 0xab2923)
    block(p-t*2.049j,t,.72,.021,y+.54,.14,0x303638)
    counts['cars']+=1

def fence(p,t,length,y):
    block(p,t,length,.145,y-.21,.59,0x99978d)
    for x in np.linspace(-length/2,length/2,5):
        block(p+x*t,t,.075,.09,y+.38,.94,0x60696a)
    for h in (.48,.73,1,1.32):block(p,t,length,.047,y+h,.044,0x656d6c)
    counts['fences']+=1

def patch(p,t,w,l):
    pts=[p+t*(u*w+1j*v*l) for u in np.linspace(-.5,.5,6) for v in np.linspace(-.5,.5,5)]
    if not all(clear(q,.45) for q in pts):return None
    ys=terrain([(q.real,q.imag) for q in pts])
    if not np.isfinite(ys).all() or np.ptp(ys)>.25:return None
    pen.polygon([grid(complex(x,z)) for x,_,z in rect(p,t,w+.8,l+.8,0)],fill=1)
    return max(ys)+.058

poles=[]
for a,b,r in sites:
    if abs(a-b)<2:continue
    t=(b-a)/abs(b-a)
    mid=(a+b)/2
    edge=r+(1.35 if r>3 else 0)
    side=int(rng.choice([-1,1]))
    if r>=2 and rng.random()<.27:
        p=mid+side*1j*t*(edge+3.75)
        y=patch(p,t,8.2,5.9)
        if y is not None:
            block(p,t,8.2,5.9,y-.38,.38,0x686968,29)
            # Short sloping driveway from the parking apron to the road edge.
            entrance=mid+t*side*1j*(edge-.12)
            street_y=height(entrance)+(.172 if r>3 else .061)+(junction[grid(a)]+junction[grid(b)])*.5
            rear=p-t*side*2.95j
            quad(pt(entrance-3.7*t,street_y),pt(entrance+3.7*t,street_y),
                 pt(rear+3.7*t,y),pt(rear-3.7*t,y),0x868481,29)
            for x in (-3.75,-1.25,1.25,3.75):
                quad(*rect(p+t*x,t,.095,5.24,y+.013),0xebe8d9)
            for x in (-2.5,0,2.5):
                block(p+t*(x+2.14j*side),t,1.32,.17,y,.11,0xb8b6ac)
                if rng.random()<.63:car(p+t*x,t*side,y+.012)
            fence(p+t*side*2.87j,t,8.1,y)
            counts['parking']+=1
            continue
    p=mid+t*side*1j*(edge+.85)
    if rng.random()<.48 and clear(p,.45) and all(abs(p-q)>19 for q,_,_ in poles):
        y=height(p)
        if not math.isfinite(y):continue
        block(p,t,.224,.224,y-.25,8.1,0x8b8980,30,.64)
        block(p,t,.105,1.65,y+7.31,.091,0x494d4d)
        for i in (-1,0,1):block(p+t*.65j*i,t,.087,.087,y+7.40,.16,0xc4c6bd)
        if len(poles)%3==0:
            block(p-.57j*side*t,t,.075,1.18,y+5.51,.09,0x727775)
            block(p-1.14j*side*t,t,.21,.55,y+5.42,.13,0xd6d8cb)
            counts['lights']+=1
        reserve(p,.38)
        poles.append((p,t,y))
    elif rng.random()<.11:
        y=patch(p,t,5,.29)
        if y is not None:fence(p,t,5,y)
counts['poles']=len(poles)
for i,(p,t,y) in enumerate(poles):
    for q,u,h in poles[:i]:
        if abs(p-q)>43 or abs(y-h)>3:continue
        if abs(((q-p)/t).imag)>4 or abs(((q-p)/u).imag)>4:continue
        if not all(clear(p+(q-p)*j/20) for j in range(1,20)):continue
        if (u/t).real<0:u=-u
        for k in (-1,0,1):
            prev=None
            for f in np.linspace(0,1,7):
                m=p+f*(q-p)+.65j*k*(t+f*(u-t))
                z=y+7.56+f*(h-y)-1.75*f*(1-f)
                row=pt(m,z-.016),pt(m,z+.016)
                if prev:quad(*prev,row[1],row[0],0x323537)
                prev=row
        counts['cables']+=1
        break

# Only fit eaves to rectangular, flat roof groups above a residential wall.
walls=xyz[tag==23]
houses={tuple(v) for v in walls.reshape(-1,3)}
roofs=xyz[tag==27]
neighbors=defaultdict(list)
for i,face in enumerate(roofs):
    for v in face:neighbors[tuple(v)].append(i)
seen=set()
for i,face in enumerate(roofs):
    if i in seen or not any(tuple(v) in houses for v in face):continue
    if abs(face[0,0]-np.interp(face[0,2],route[:,1],route[:,0]))>100:continue
    stack=[i]
    group=[]
    while stack:
        idx=stack.pop()
        if idx in seen:continue
        seen.add(idx)
        group.append(roofs[idx])
        for v in roofs[idx]:stack.extend(neighbors[tuple(v)])
    vertices=np.array(group)
    if np.ptp(vertices[:,:,1])>.06:continue
    y=float(vertices[0,0,1])
    poly=vertices[:,:,0].astype(float)+1j*vertices[:,:,2]
    area=abs(((poly[:,1]-poly[:,0]).conjugate()*(poly[:,2]-poly[:,0])).imag).sum()/2
    if not 22<area<210:continue
    edges=(np.roll(poly,1,axis=1)-poly).flatten()
    best=None
    for e in edges:
        if abs(e)<1:continue
        t=e/abs(e)
        local=poly/t
        w,l=np.ptp(local.real),np.ptp(local.imag)
        if best is None or w*l<best[0]:
            best=(w*l,t,w,l,t*(local.real.min()+w/2+1j*(local.imag.min()+l/2)))
    if not best or area/best[0]<.975 or area/best[0]>1.01:continue
    _,t,w,l,p=best
    if w<l:t*=1j;w,l=l,w
    if l<3 or w>20 or y-height(p)<2.3:continue
    rise=min(2,l*.205)
    color=int(rng.choice([0x635857,0x474c53,0x586778,0x6f554a]))
    def top(x,z,h):return pt(p+t*(x+z*1j),y+h)
    for s in (-1,1):
        a,b=w/2+.23,s*(l/2+.22)
        quad(top(-a,0,rise),top(a,0,rise),top(a,b,.02),top(-a,b,.02),color,30,True)
        tri(top(s*w/2,-l/2,0),top(s*w/2,l/2,0),top(s*w/2,0,rise),0xcec7b8,30,True)
        block(p+1j*b*t,t,2*a,.095,y-.092,.12,0x494b4b)
    block(p,t,w+.54,.16,y+rise-.045,.094,0x43494e)
    counts['gable']+=1
    # Small balconies and outdoor AC only on a free frontage.
    for s in (-1,1):
        center=p+1j*t*s*(l/2+.68)
        if not all(clear(center+t*dx,.26) for dx in (-1.6,0,1.6)):continue
        base=height(center)
        if not math.isfinite(base):continue
        if y-base>5.5:
            block(center,t,3.74,1.42,y-2.86,.17,0xacaaa2)
            block(center+1j*t*s*.65,t,3.74,.095,y-2.7,.78,0x908b83)
            for dx in (-1.82,1.82):block(center+t*dx,t,.085,1.36,y-2.7,.78,0xaaa79e)
            counts['balcony']+=1
        # Hedges follow the free edge of the frontage.
        hedge=center+1j*t*s*2.2
        if all(clear(hedge+t*dx,.6) for dx in (-2,-1,0,1,2)):
            for k in range(6):
                q=hedge+t*(k*.72-1.8)
                h0=height(q)
                block(q,t,.79,.61,h0-.18,rng.uniform(.79,1.13),int(rng.choice([0x4a632d,0x5e733d,0x687e45])),6,.86)
                reserve(q,.4)
            counts['hedges']+=1
        block(center,t,.86,.41,base,.68,0xd9d7c9)
        for j in range(6):block(center+.213j*s*t,t,.58,.025,base+.1+.083*j,.036,0x747779)
        counts['ac']+=1
        break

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
        parts.extend((data[start+16*int(a):start+16*int(b)],added[bins==i].tobytes()))
        total+=sum(map(len,parts[-2:]))//16
        bounds.append(total)
with (out/'Ofuna.m3pack').open('wb') as f:
    f.write(struct.pack('<4sIII',magic,n,bounds[58],total-bounds[58]))
    f.write(data[16:start])
    for item in parts:f.write(item)
    f.write(np.array(bounds,dtype='<u4').tobytes())
cars=np.frombuffer(streams[1],'<u4').reshape(-1,4)
cars=cars[cars[:,3]>>24==31].view('<f4').reshape(-1,30,4)[:,:,:3].mean(axis=1)
np.savetxt(out/'parked.txt',cars,fmt='%.2f')
print(counts, 'added MB',sum(map(len,streams))/1e6)
