"""O scenic corrections. Distances relative to the driving origin, not surveyed chainages."""
from pathlib import Path
import math
import random
import numpy as np

def portal(beam,deck,height,s,roads,framed=False):
    # Enclose the deck with the nearest two supports outside lower track envelopes.
    # Search over the full length of the footing, including the diverging pair.
    def seat(sign):
        for step in range(240):
            x=deck+sign*(2.85+.25*step)
            if all(abs(x-c)>2.48 for c in roads):
                return x
        raise ValueError(('pier',s))
    l,r=seat(-1),seat(1)
    if framed:
        from m46_bridges import girder
        return girder(beam,l,r,s,deck,height)
    for x in (l,r):
        beam(x,(height-2.1)/2,s-.6,1.04,height-.9,s+.6,0x97958e)
        beam(x,height-2.1,s-.76,1.6,.46,s+.76,0x777e7c)
    beam((l+r)/2,height-1.61,s-.72,r-l+1.65,.84,s+.72,0x447a9d)
    print('PORTAL',s,round(deck,2),round(l,2),round(r,2))

def ofuna(beam,track,offsets,roads,negishi,sections,m4=False,a1=False,structure=False):
    rear=-316 if m4 else -120
    # Projected stair feet for OSM ways 153480435,433,441,440,443 and opposite flights.
    beam(24,-.6,rear,80,.56,-40,0x817766,kind=10)
    for j,section in enumerate(sections):
        if a1:
            from m46_ofuna import rear_island
            rear_island(beam,section,j,rear,structure)
            continue
        cx,w=section(-40)
        for s in range(rear,-40,4):
            beam(cx,.33,s,w,1.52,s+4,0xaca9a3,kind=11)
            for side in (-1,1):
                beam(cx+side*(w/2-.56),1.112,s,.36,.045,s+4,0xe6ad24)
                beam(cx+side*(w/2-.22),1.112,s,.086,.04,s+4,0xc94934)
                beam(cx+side*(w/2-.65),4.78,s,1.45,.18,s+4,0xc1c6c1)
            if s%12==0 and s not in (-108,-96,-84,-72):
                beam(cx,2.91,s,.33,3.62,s+.35,0xc3c1b8)
            if s>=-64 or (m4 and s< -112):beam(cx,4.78,s,w-2.7,.18,s+4,0xc1c6c1)
        for foot,end in [((-65,-65,-66,-66,-66)[j],(-78,-79,-79,-79,-80)[j]),
                         ((-107,-109,-111,-110,-109)[j],(-95,-96,-96,-94,-95)[j])]:
            for i in range(40):
                a=foot+(end-foot)*i/40
                b=a+(end-foot)/40
                h=1.1+(i+1)*.16
                beam(cx,h-.1,min(a,b),2.18,.2,max(a,b),0xb1b1a9)
                for side in (-1,1):
                    beam(cx+side*1.1,h+.27,min(a,b),.087,1.34,max(a,b),0x979c9b)
        for t in (-93,-82):beam(cx,3.94,t,.8,7.1,t+.85,0x9e9d97)
    if a1:
        beam(24,7.28,-218,74,.44,-202,0x969899)
        beam(24,11.2,-218,74,.24,-202,0xb5b7bb)
        for x in (-13,60.8):
            beam(x,9.29,-218,.2,3.58,-202,0x84979e)
    beam(24,7.28,-96,74,.44,-78,0x969899)
    beam(24,11.2,-96,74,.24,-78,0xb5b7bb)
    for r in roads+negishi:
        x=float(offsets[r][10])
        path=lambda t:(x,0.,0.)
        for s in range(rear,-40,4):
            track.rails(path,s,s+4)
            track.bed(path,s,s+4)
            for k in range(6):track.sleeper(path,s+k*2/3)
        beam(x,5.36,rear,.025,.025,-40,0x353433)

def woods(land,point,vertex,ground,casters,ring=False):
    # GSI DEM5A right-hand slope. Leave the low-lying residential strip open.
    from types import SimpleNamespace
    from m3_grove import Grove,direction
    from PIL import Image,ImageDraw
    # Reserve the footprints of mapped walls, roofs and streets from stage N.
    mask=Image.new("1",(900,950))
    draw=ImageDraw.Draw(mask)
    data=Path("Local/M3/Margin/Ofuna.m3pack")
    import struct
    with data.open("rb") as f:
        _,n,c,g=struct.unpack("<4sIII",f.read(16))
    raw=np.memmap(data,"<u4","r",offset=16+32*n,shape=((c+g)//3,3,4))
    tag=raw[:,0,3]>>24
    xyz=raw.view("<f4")[:,:,:3]
    for face in xyz[(xyz[:,0,2]>1430)&(xyz[:,0,2]<2400)&
                    ((tag>=128)|np.isin(tag,[1,7,23,24,27,29]))]:
        draw.polygon([(round(x+350),round(z-1450)) for x,_,z in face],fill=1)
    grove=Grove(SimpleNamespace(streams=[ground,casters],pack=vertex.pack))
    rng=random.Random(322015)
    count=0
    for t in range(1640,2230,8):
        for x in range(43,240,8):
            a,grade,b=point(x+rng.uniform(-3,3),0,t+rng.uniform(-3,3))
            y=float(land.surface(a,b))
            if y<grade+7 or rng.random()<.16+.14*math.sin(t*.048+x*.02):continue
            i,j=round(a+350),round(b-1450)
            if mask.crop((i-4,j-4,i+5,j+5)).getbbox():continue
            h=rng.uniform(7,14)
            base=complex(a,b)
            joint=(base,y+.52*h)
            grove.branch((base,y-2),joint,.24)
            for k in range(4):
                angle=k*2.4+rng.uniform(-.35,.35)
                tip=(base+direction(angle)*k*.84,y+h*(.79-k*.09))
                grove.branch(joint,tip,.13)
                grove.crown(*tip,rng.uniform(2.6,3.9),h*.31,angle,0x526738)
            count+=1
    print('SLOPE',count)
    if ring:
        from m46_ring import understory
        understory(land,point,grove,mask)

def divergence(track,beam,lateral,negishi,branch,overhead,portals=False,framed=False):
    # Continue away from the mains to the edge of the visible embankment.
    for j,r in enumerate((*negishi,None)):
        x0=branch(1320) if r is None else lateral(r,1320)
        slope=(x0-(branch(1316) if r is None else lateral(r,1316)))/4
        def path(t):
            d=t-1320
            return (x0+slope*d+.004*d*d,10.4 if r is None else 0,0)
        road=track
        if framed:
            from m46_bridges import normal_track
            road=normal_track(track,path)
        for t in range(1320,1376,2):
            x,h,_=path(t)
            xx=path(t+2)[0]
            road.rails(path,t,t+2)
            road.bed(path,t,t+2)
            length=math.hypot(2,xx-x)
            for i in range(round(length/.65)):road.sleeper(path,t+2*i/round(length/.65))
            beam(x,h-.78,t,4.25,1.02,t+2,0x818789,ex=xx)
            for y in (5.36,6.3):beam(x,h+y,t,.028,.025,t+2,0x454240,ex=xx)
            if t%12==0:
                side=1 if j==1 else -1
                overhead.mast(x+2.25*side,t,h-.4,7.12,.108)
                beam(x+side,6.38+h,t,2.55,.12,t+.2,0x777e7d,kind=19)
                if r is None and not portals:beam(x,4.36,t,1.34,9.62,t+1.4,0x878882,ex=path(t+1.4)[0])
