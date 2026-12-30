"""A2 north throat. Distances along JT in metres. Dimensions are estimates."""
import math


def extension(x,slope,t):
    d=t-1320
    return x+slope*d+.004*d*d


def crossing(beam,lateral,negishi,branch):
    # Protect both diverging tracks and their outside catenary masts. Allow
    # for skew over the full footing, not just the centre of a support.
    def road(r,t):
        x=lateral(r,1320)
        return extension(x,(x-lateral(r,1316))/4,t)
    x=branch(1320)
    gradient=(x-branch(1316))/4
    for s in (1326,1338,1350,1362,1374):
        deck=extension(x,gradient,s)
        limits=[]
        for r in negishi:
            a,b=road(r,s-1),road(r,s+1)
            limits.append((min(a,b),max(a,b),math.hypot(1,(b-a)/2)))
        left=min([deck-3]+[a-3.5*k for a,b,k in limits])
        right=max([deck+3]+[b+3.5*k for a,b,k in limits])
        for u in (left,right):
            for a,b,k in limits:
                gap=max(a-u,u-b)
                assert (gap-.65)/k>2.5,(s,u,a,b)
            beam(u,3.96,s-.56,1.16,8.86,s+.56,0x94918a)
            beam(u,8.18,s-.7,1.7,.42,s+.7,0x777c79)
        beam((left+right)/2,8.68,s-.64,right-left+1.8,.84,s+.64,0x507887)
        for dx in (-1,1):
            beam(deck+dx,9.13,s-.28,.46,.14,s+.28,0x494947)
        print('A2 span',s,round(left,2),round(right,2))


def trim(beam,x,y,t,u,v):
    # Drainage troughs, slab edge and expansion joints follow the grade.
    for side in (-1,1):
        for dx,dy,w,h,c in ((1.82,-.15,.19,.17,0x797b75),
                            (2.03,-1.08,.17,.12,0x555f60),
                            (2.0,.85,.19,.06,0x929c99)):
            beam(x+side*dx,y+dy,t,w,h,t+4,c,ex=u+side*dx,ey=v+dy)
        if t%24==0:
            beam(x+side*2.095,y-.65,t,.07,.94,t+.08,0x444d50)


def pier(beam,x,s,soffit):
    """RC pier with a widened head, footing and two bearings."""
    if soffit<.85:
        beam(x,(soffit-.4)/2,s-.54,1.52,soffit+.4,s+.54,0x888883)
        return
    beam(x,-.23,s-.86,1.98,.36,s+.86,0x6d706e)
    beam(x,(soffit-.75)/2,s-.55,1.36,soffit-.61,s+.55,0x98978e)
    for i in range(4):
        beam(x,soffit-.62+.12*i,s-.59,1.76+.47*i,.122,s+.59,0x8f8f88)
    beam(x,soffit-.19,s-.66,3.36,.16,s+.66,0x797f7c)
    for side in (-1,1):
        beam(x+side*.97,soffit-.055,s-.36,.55,.115,s+.36,0x454e51)


def girder(beam,left,right,s,deck,height):
    # Keep the existing clearance envelope. Split the box into web and flanges.
    mid=(left+right)/2
    w=right-left+1.65
    for x in (left,right):
        beam(x,(height-2.6)/2,s-.6,1.10,height-1.40,s+.6,0x97958e)
        beam(x,height-2.26,s-.64,1.62,.34,s+.64,0x828580)
        beam(x,-.27,s-.74,1.52,.36,s+.74,0x747771)
    beam(mid,height-1.66,s-.48,w,.79,s+.48,0x939486 if s<1400 else 0x436b82)
    for y in (-2.06,-1.26):
        beam(mid,height+y,s-.63,w+.08,.09,s+.63,0x72766f if s<1400 else 0x527e97)
    n=math.ceil(w/1.9)
    for i in range(n):
        beam(mid+w*((i+.5)/n-.5),height-1.66,s-.60,.072,.74,s+.60,0x81837c if s<1400 else 0x63899b)
    for side in (-1,1):
        beam(deck+side*.95,height-1.215,s-.3,.45,.12,s+.3,0x474c4e)


def normal_track(track,path):
    """Orient sleeper ends and rail heads perpendicular to the diverging road."""
    from m3_track import Track
    def point(x,y,t):
        a,b=track.point(path(t-.5)[0],0,t-.5),track.point(path(t+.5)[0],0,t+.5)
        dx,dz=b[0]-a[0],b[2]-a[2]
        c,h,z=track.point(path(t)[0],y,t)
        u=(x-path(t)[0])/math.hypot(dx,dz)
        return c+dz*u,h,z-dx*u
    return Track(point,track.quad)
