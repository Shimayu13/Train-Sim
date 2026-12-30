"""Kasama. Estimated sections from cab 37:23–38:18 and side 1:58–2:18."""
import math


def bent(h,x,s,top):
    # Haunches flare in the longitudinal direction, visible from the JR lines.
    beam=h.beam
    for side in (-1,1):
        u=x+side*1.16
        beam(u,(top-1.04)/2,s-.44,.82,top-.24,s+.44,0xc1c0b7)
        beam(u,-.23,s-.65,1.14,.38,s+.65,0x84847e)
        for sign in (-1,1):
            beam(u,top-.47,s+sign*.40,.84,.68,s+sign*1.37,0xb2b2aa,ey=top-.14)
    beam(x,top-.18,s-.51,3.84,.36,s+.51,0xaaa9a2)


def parapet(beam,x,u,a,b,s):
    for side in (-1,1):
        p,q=x+side*2.04,u+side*2.04
        def strip(y,w,height,color):
            beam(p,a+y,s,w,height,s+4,color,ex=q,ey=b+y)
        strip(-.08,.21,.34,0x8c9091)
        if 1040<=s<1140:
            strip(.85,.095,1.55,0x858d90)
            strip(.84,.12,.053,0x51595b)
            height=1.64
        else:
            height=1.04
            strip(.54,.046,.045,0x858b89)
            strip(.29,.038,.036,0x767f80)
        strip(height,.065,.064,0xa2a7a5)
        for f in (0,.5):
            beam(p+(q-p)*f,a+(b-a)*f+height/2,s+4*f,.08,height,s+4*f+.08,0x636e70)


def lattice(h,x,s,base,height):
    h.columns.append((x,base+height/2,s-.17,.34,height,s+.17))
    for i in (-1,1):
        for j in (-1,1):
            h.beam(x+i*.14,base+height/2,s+j*.14-.025,.05,height,s+j*.14+.025,0x766e63,kind=19)
    n=round(height/.51)
    for i in range(n):
        dx=.14*(-1)**i
        for z in (s-.14,s+.14):
            h.brace(x-dx,base+i*height/n,x+dx,base+(i+1)*height/n,z,.041)
    h.beam(x,base+.18,s-.24,.48,.36,s+.24,0x878681,kind=11)


def arm(h,x,y,s,wire):
    # Triangular cantilever with insulated stay on the high-level single road.
    h.brace(x,y+5.61,wire-.17,y+6.38,s,.061)
    h.brace(x,y+6.64,wire-.41,y+6.38,s,.04)
    for i in range(3):
        h.beam(x+.27+i*.064,y+6.38,s-.073,.033,.147,s+.073,0xe3e3d8,kind=20)


def drop(h,x,s,side):
    # V hanger between truss and registration arm.
    for sign in (-1,1):
        h.brace(x+sign*.47,7.2,x,6.46,s,.036)
    h.brace(x-side*.84,6.3,x-side*.98,7.2,s,.037)


def spans(beam,paths,height):
    dz=height-10.4
    for t in range(1326,1400,12):
        deck=paths[2](t)
        bounds=[]
        for path in paths[:2]:
            a,b=path(t-1),path(t+1)
            k=math.hypot(1,(b-a)/2)
            bounds.append((min(a,b)-3.65*k,max(a,b)+3.65*k))
        l=min(deck-3,*(a for a,b in bounds))
        r=max(deck+3,*(b for a,b in bounds))
        for x in (l,r):
            beam(x,3.96+dz/2,t-.6,1.25,8.86+dz,t+.6,0xa5a397)
            beam(x,8.13+dz,t-.7,1.84,.35,t+.7,0x868782)
        mid=(l+r)/2
        beam(mid,8.65+dz,t-.49,r-l+1.7,.80,t+.49,0x87897f)
        for y in (8.25,9.05):
            beam(mid,y+dz,t-.62,r-l+1.8,.084,t+.62,0x737872)
        for sign in (-1,1):
            beam(deck+sign,9.12+dz,t-.31,.53,.18,t+.31,0x525356)
        print('KASAMA portal',t,l,r)


def fork(track,h,lateral,negishi,branch,height=10.4):
    from m46_bridges import normal_track
    # Continue the same OSM-derived offsets and tangent as the approach.
    paths=[lambda t,r=r:lateral(r,t) for r in negishi]+[branch]
    spans(h.beam,paths,height)
    for j,centre in enumerate(paths):
        y=height if j==2 else 0.
        def path(t): return centre(t),y,0.
        road=normal_track(track,path)
        for t in range(1320,1400,2):
            x,u=centre(t),centre(t+2)
            length=math.hypot(2,u-x)
            width=length/2
            road.rails(path,t,t+2)
            road.bed(path,t,t+2)
            n=round(length/.65)
            for i in range(n): road.sleeper(path,t+2*i/n)
            w=4.25*width
            h.beam(x,y-.78,t,w,1.02,t+2,0x818789,ex=u,
                   ew=4.25*math.hypot(1,(centre(t+4)-u)/2))
            for z in (5.36,6.30):
                h.beam(x,y+z,t,.028,.025,t+2,0x454240,ex=u)
            if j==2 and t%4==0: parapet(h.beam,x,centre(t+4),y,y,t)
            if (t-1320)%16==0:
                side=1 if j==1 else -1
                if j<2 and hasattr(h,'below'):
                    if j==0:
                        cx=branch(t)
                        h.below(t,min(x-.45,cx-1.1),max(paths[1](t)+.45,cx+1.1),
                                cx,height,1.29,posts=False)
                    h.suspension(x,5.36,t,side,6.71)
                    continue
                dx=side*2.35*width
                h.mast(x+dx,t,y-.4,7.12,.108)
                h.beam(x+dx/2,y+6.38,t,abs(dx)+.28,.12,t+.2,0x777e7d,kind=19)
                h.suspension(x,y+5.36,t,side,6.38+y)
