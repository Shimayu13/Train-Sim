"""Stage I. Estimated land uses on unoccupied H terrain, in metres."""
from pathlib import Path
import csv
import numpy as np
from scipy.spatial import cKDTree
from m3_parcels import prepare
from m3_bins import append_bins

root=Path('Local/M3')
import sys
refine='--grove' in sys.argv
out=root/('Grove' if refine else 'Lots')
out.mkdir(exist_ok=True)
s=prepare(root/'Homes/Ofuna.m3pack')
if refine:
    from m3_grove import Grove
    grove=Grove(s)
rng=np.random.default_rng(3229)
houses=cKDTree(s.xyz[s.tag==23][:,:,[0,2]].reshape(-1,2))
log=[]
gardens=[]
gravel=[]
def reserve(points):
    s.draw.polygon([s.grid(p) for p in points],fill=5)
def clear(points):
    # Rasterize a padded oriented footprint including its interior.
    from PIL import Image,ImageDraw
    pix=[s.grid(p) for p in points]
    x,y=np.min(pix,axis=0)
    u,v=np.max(pix,axis=0)
    if x<0 or y<0 or u>=s.mask.width or v>=s.mask.height:return False
    cut=s.mask.crop((x,y,u+1,v+1))
    if not cut.getbbox():return True
    stencil=Image.new('L',cut.size)
    ImageDraw.Draw(stencil).polygon([(a-x,b-y) for a,b in pix],fill=1)
    return not (np.asarray(stencil)*np.asarray(cut)).any()

def triangle(vertices,color,kind):
    for p,y in vertices:
        s.streams[0].extend(s.pack(p.real,y,p.imag,color|(kind<<24)))

def record(kind,p):
    log.append((kind,round(p.real,2),round(p.imag,2)))
    s.counts[kind]+=1

def frontage(a,b,inside,ha,hb):
    length=abs(b-a)
    if length<2.6:return
    p=(a+b)/2
    t=(b-a)/length
    if ((inside-p)/t).imag>0:t,ha,hb=-t,hb,ha
    if not 100<p.imag<4950 or abs(p.real-np.interp(p.imag,s.route[:,1],s.route[:,0]))>106:return
    near=houses.query([p.real,p.imag])[0]
    if near>48:return
    def at(x,z):return p+t*(x+1j*z)
    def footprint(w,d):
        return [at(x,z) for x,z in ((-w,.82),(w,.82),(w,d),(-w,d))]
    for w,d in [(4.2,7.5),(2.95,6.3),(1.95,4.9)]:
        area=footprint(w,d)
        if clear(area):break
    else:return
    pts=area+[at(0,d/2),at(0,1),at(0,d)]
    heights=s.terrain([(q.real,q.imag) for q in pts])
    if not np.isfinite(heights).all() or np.ptp(heights)>.48:return
    y=max(heights)+.034
    def block(x,z,width,depth,level,h,color,k=30):
        s.box(at(x,z),t,width,depth,y+level,h,color,k)
    def pad(c):block(0,d/2+.56,2*w-.42,d-1.52,-.58,.58,c,29)
    choice=rng.random()
    if choice<.32 and d>=6 and np.ptp(heights)<.14 and length>=3 and max(abs(y-ha),abs(y-hb))<.18:
        pad(0x898680)
        # Taper a single access ramp to the measured road edge.
        left,right=at(-1.42,0),at(1.42,0)
        lip=[(q,(ha+hb)/2+sign*(hb-ha)*1.42/length+.006) for q,sign in ((left,-1),(right,1))]
        rear=[(at(x,1.35),y+.005) for x in (-1.42,1.42)]
        triangle([*lip,rear[1]],0x898680,29)
        triangle([lip[0],*rear[::-1]],0x898680,29)
        bays=int((2*w-.45)/2.48)
        for i in range(bays+1):
            block((i-bays/2)*2.48,d/2+.46,.079,d-1.9,.005,.012,0xe4e0cf)
        for i in range(bays):
            for x in (-.73,.73):block((i+.5-bays/2)*2.48+x,d-1.13,.56,.18,0,.126,0xb8b5aa)
        kind='parking'
    elif choice<.71 and near<30:
        if any(abs(at(0,d/2)-other)<22 for other in gardens):return
        gardens.append(at(0,d/2))
        pad(0x8b7359)
        rows=int((2*w-.72)/.93)
        for j in range(rows):
            x=(j-(rows-1)/2)*.93
            block(x,d/2+.55,.67,d-2,-.01,.119,0x6c513d,29)
            if rng.random()<.21:continue
            color=int(rng.choice([0x598137,0x829a43,0x476b32,0x738541]))
            for z in np.arange(1.94,d-.72,.62):
                q=at(x+rng.uniform(-.07,.07),z)
                h=rng.uniform(.21,.49)
                for axis in (t,1j*t):
                    triangle([(q-.31*axis,y+.095),(q+.31*axis,y+.095),(q+.09*axis,y+h)],color,25)
        for x in (-w+.32,w-.32):block(x,d/2+.56,.095,d-1.58,0,.17,0x928a75)
        kind='garden'
    else:
        if any(abs(at(0,d/2)-other)<18 for other in gravel):return
        gravel.append(at(0,d/2))
        pad(0x999384)
        for j in range(13):
            x,z=rng.uniform(-w+.53,w-.53),rng.uniform(1.68,d-.61)
            block(x,z,.45,.32,.002,.009,0xa5a091,29)
        kind='gravel'
    if np.ptp(heights)>.125:
        # Support the pad on the low side, leaving the street edge open.
        idx=int(np.argmin([heights[0]+heights[3],heights[1]+heights[2],heights[2]+heights[3]]))
        if idx==2:block(0,d-.24,2*w-.25,.18,-.56,.72,0x89887f)
        else:block((2*idx-1)*(w-.21),d/2+.56,.18,d-1.36,-.56,.72,0x89887f)
        s.counts['retaining']+=1
    reserve(area)
    record(kind,at(0,d/2))

roads=s.xyz[(s.tag==29)&((s.raw[:,0,3]&0xffffff)==0x55575a)]
for i in rng.permutation(len(roads)//2):
    a,b,c=map(s.pos,roads[2*i])
    d=s.pos(roads[2*i+1,2])
    if not np.array_equal(roads[2*i,[0,2]],roads[2*i+1,:2]):continue
    ha,hb,hc=roads[2*i,:,1]
    hd=roads[2*i+1,2,1]
    frontage(b,c,a,hb,hc)
    frontage(a,d,b,ha,hd)

# Scattered irregular patches, with tufts concentrated at their margins.
for z in np.arange(150,4930,3.8):
    for side in (-1,1):
        p=complex(np.interp(z,s.route[:,1],s.route[:,0])+side*rng.uniform(16,94),z+rng.uniform(-2,2))
        r=rng.uniform(1.25,3.8)
        corners=[p+r*q for q in (-1-1j,1-1j,1+1j,-1+1j)]
        if not clear(corners):continue
        t=np.exp(1j*rng.uniform(0,6.28))
        ring=[p+t*r*rng.uniform(.62,.98)*complex(np.cos(a),.64*np.sin(a)) for a in np.arange(12)*np.pi/6]
        hs=s.terrain([(q.real,q.imag) for q in [p]+ring])
        if not np.isfinite(hs).all() or np.ptp(hs)>.78:continue
        color=int(rng.choice([0x919352,0x788446,0xa49261,0x7b873d]))
        for i,q in enumerate(ring):
            # Scatter blades through the interior without a flat polygon border.
            factor=rng.uniform(.23,.96)
            q=p+factor*(q-p)
            if rng.random()<.19:continue
            for j in range(5):
                axis=t*np.exp(1j*j*1.23)
                base=q+axis*.085
                y=hs[0]*(1-factor)+hs[i+1]*factor
                blade=rng.uniform(.18,.63)
                if refine:continue
                triangle([(base-.08*axis,y-.04),(base+.08*axis,y-.04),(base+.18*axis,y+blade)],
                         color if j%2 else 0x808442,25)
        shrubs=[]
        if r>1.9 and rng.random()<.52:
            for j in range(int(r*1.4)):
                center=p+t*rng.uniform(-.36,.36)*r
                y=s.ground(center)
                if not np.isfinite(y):continue
                h=rng.uniform(.56,min(2.35,r*.78))
                col=int(rng.choice([0x506333,0x657838,0x778347]))
                if refine:
                    shrubs.append((center,y,h))
                    # Preserve the stage I random sequence for all subsequent plots.
                    rng.uniform(.74,1,18)
                    continue
                # Two offset, tapering rings give each crown a broken silhouette.
                prev=None
                for level,radius in ((-.12,.36),(.52,.69),(1,.18)):
                    ring2=[(center+h*radius*rng.uniform(.74,1)*t*np.exp(1j*j*np.pi/3),y+level*h) for j in range(6)]
                    if prev:
                        for j in range(6):
                            triangle([prev[j-1],prev[j],ring2[j]],col,6)
                            triangle([prev[j-1],ring2[j],ring2[j-1]],col,6)
                    prev=ring2
                for j in range(1,5):triangle([prev[0],prev[j],prev[j+1]],col,6)
                s.counts['shrub']+=1
        if refine:grove.patch(p,r,t,shrubs)
        reserve(corners)
        record('weeds',p)
if refine:
    with (out/'plants.csv').open('w',newline='') as f:
        csv.writer(f).writerows([('form','east','north','height_m'),*grove.records])
append_bins(s.data,s.route,s.streams,out)
with (out/'lots.csv').open('w',newline='') as f:
    csv.writer(f).writerows([('type','east','north'),*log])
print(s.counts,sum(map(len,s.streams))/1e6,'MB')
