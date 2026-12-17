"""H: infer frontage details from the G mesh. Coordinates are east, height, north."""
from pathlib import Path
import numpy as np
from m3_bins import append_bins

root=Path('Local/M3')
out=root/'Homes'
out.mkdir(exist_ok=True)
from m3_parcels import prepare
site=prepare(root/"Match/Ofuna.m3pack")
rng=np.random.default_rng(3228)
data=site.data
route=site.route
xyz=site.xyz
tag=site.tag
raw=site.raw
streams=site.streams
counts=site.counts
pos=site.pos
grid=site.grid
mask=site.mask
draw=site.draw
buildings=site.buildings
ground=site.ground
box=site.box
# A bottom edge gives a stable local frame even for houses with irregular roofs.
seen=set()
views=[]
for face in xyz[tag==23]:
    a,b,top=sorted(face,key=lambda v:v[1])
    if b[1]-a[1]>.06:continue
    delta=pos(b)-pos(a)
    w=abs(delta)
    if not 4.4<w<17:continue
    p=(pos(a)+pos(b))/2
    offset=p.real-np.interp(p.imag,route[:,1],route[:,0])
    if abs(offset)>90 or not 30<p.imag<5480:continue
    key=grid(p)
    if key in seen:continue
    seen.add(key)
    t=delta/w
    if buildings.getpixel(grid(p+.95j*t)):t=-t
    if not buildings.getpixel(grid(p-.95j*t)):continue
    def at(x,z):return p+t*(x+1j*z)
    def free(x1,x2,z1,z2):
        return all(not mask.getpixel(grid(at(x,z))) for x in np.arange(x1,x2+.01,.35)
                   for z in np.arange(z1,z2+.01,.35))
    if not free(-1.85,1.85,.65,1.75):continue
    y=ground(at(0,1))
    h=float(top[1])-y
    if not 2.45<h<10.9:continue
    def part(x,z,width,depth,level,height,color,k=30):
        box(at(x,z),t,width,depth,y+level,height,color,k)
    trim=int(rng.choice([0x625d54,0x454d54,0x938978]))
    floors=max(1,round(h/3))
    level=h/floors
    # Drip cap, projecting fascia, pipe and wall clips.
    part(0,.31,3.64,.69,level-.49,.085,trim)
    part(0,.65,3.68,.055,level-.54,.09,0xbab5a9)
    for x in (-1.46,1.46):part(x,.2,.075,.41,level-.64,.15,trim)
    counts['canopy']+=1
    x=w/2-.31
    if free(x-.16,x+.2,.55,.95):
        part(x,.103,.088,.088,-.07,h-.07,trim)
        part(x,.16,.11,.31,h-.21,.12,trim)
        part(x,.21,.105,.32,.05,.11,trim)
        for j in range(floors):part(x,.085,.135,.18,.55+level*j,.048,0xaba99d)
        counts['downpipe']+=1
    if floors>1 and rng.random()<.59:
        part(0,.59,3.5,1.24,level-.07,.16,0xc2bdb3)
        for x in (-1.68,1.68):part(x,.58,.08,1.17,level+.09,.99,0xaaa69d)
        part(0,1.16,3.44,.075,level+.08,.56,0xa29b90)
        for x in np.linspace(-1.55,1.55,11):part(x,1.16,.038,.038,level+.64,.42,trim)
        part(0,1.16,3.51,.09,level+1.04,.067,trim)
        counts['balcony']+=1
    if rng.random()<.44 and abs(ground(at(-1.25,.55))-y)<.09:
        part(-1.25,.48,1.02,.66,-.14,.23,0x969590)
        part(-1.25,.48,.87,.41,.09,.65,0xd3cfc1)
        part(-1.34,.696,.53,.026,.15,.52,0x525958)
        for j in range(6):part(-1.34,.72,.54,.025,.18+j*.083,.023,0xadaea5)
        counts['ac']+=1
    draw.polygon([grid(at(x,z)) for x,z in ((-1.88,0),(1.88,0),(1.88,1.55),(-1.88,1.55))],fill=5)
    # Stop short of the road. Leave a gate opposite the central approach.
    if w<5.7:continue
    road=next((d for d in np.arange(3.5,12,.5) if mask.getpixel(grid(at(0,d)))==3),None)
    depth=min(road-1 if road else 3.1,6.5)
    r=min(w*.45,4.6)
    if not free(-r,r,1.85,depth+.48):continue
    levels=[ground(at(x,z)) for x in (-r,0,r) for z in (2,depth)]
    if not np.isfinite(levels).all() or np.ptp(levels)>.29 or max(abs(v-y) for v in levels)>.35:continue
    for sign in (-1,1):
        span=r-.85
        center=sign*(r+.85)/2
        floor=ground(at(center,depth))-y
        part(center,depth,span,.18,floor-.24,.61,0x989790)
        part(center,depth,span,.21,floor+.37,.055,0xb5b3aa)
        if rng.random()<.55:
            for x in np.linspace(.99,r-.14,int(span/.48)+1):
                part(sign*x,depth,.53,.54,floor+.4,rng.uniform(.56,.91),int(rng.choice([0x486237,0x627840,0x526b35])),6)
            counts['hedge']+=1
        else:
            for x in (.92,r-.07):part(sign*x,depth,.1,.1,floor+.42,.65,trim)
            for j in range(4):part(center,depth,span,.055,floor+.51+.15*j,.096,trim)
        part(sign*.86,depth,.22,.29,floor-.18,1.38,0xb1aba1)
    part(.86,depth+.16,.36,.11, .86,.23,0x454744)
    counts['gate']+=1
    if floors>1:
        eye=at(3,depth+7)
        if not buildings.getpixel(grid(eye)):
            views.append((abs(p.imag-4200),eye.real,eye.imag,y+3,p.real,p.imag,y+2.3))
    draw.polygon([grid(at(x,z)) for x,z in ((-r,1.6),(r,1.6),(r,depth+.4),(-r,depth+.4))],fill=5)
# Use actual longitudinal edges of emitted street strips for driveway mouths.
for face in xyz[(tag==29)&((raw[:,0,3]&0xffffff)==0x55575a)]:
    a,b,d=face
    edge=pos(d)-pos(b)
    if abs(edge)<3.4 or abs(((pos(a)-pos(b))/edge).real)>.2:continue
    t=edge/abs(edge)
    p=(pos(d)+pos(b))/2
    if abs(p.real-np.interp(p.imag,route[:,1],route[:,0]))>85:continue
    if ((pos(a)-p)/t).imag>0:t=-t
    if not free(-1.58,1.58,.65,5.98):continue
    if not any(buildings.getpixel(grid(at(x,z))) for x in (-4,0,4) for z in (4,7,9)):continue
    y=float((d[1]+b[1])/2)
    if abs(d[1]-b[1])>.1:continue
    levels=[ground(at(x,z)) for x in (-1.5,0,1.5) for z in (1,3,5.8)]
    if not np.isfinite(levels).all() or min(levels)<y-.27 or max(levels)>y+.035:continue
    part(0,2.93,2.92,5.86,-.32,.38,0xaaa8a0,29)
    for x in (-1.32,1.32):part(x,2.95,.08,5.35,.061,.013,0xe5e2d8)
    for x in (-.8,.8):part(x,4.75,.59,.19,.06,.135,0x888883)
    part(0,5.72,2.93,.16,.06,.41,0x97958e)
    draw.polygon([grid(at(x,z)) for x,z in ((-1.6,0),(1.6,0),(1.6,6),(-1.6,6))],fill=5)
    counts['driveway']+=1
np.savetxt(out/'views.txt',sorted(views),fmt='%.4f')
append_bins(data,route,streams,out)
print(counts,sum(map(len,streams))/1e6,'MB')
