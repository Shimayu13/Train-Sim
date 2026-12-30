"""Totsuka north. Local distances start at JT 5350 m, not JO odometry."""
import numpy as np
from m46_kasama import lattice

def transition(path):
    # Ease the YD reverse curve and grade changes without moving either join.
    p=path.copy()
    j=np.arange(len(p))
    w=np.clip(np.minimum(j-80,1020-j)/100,0,1)
    w=w*w*(3-2*w)
    for col,sigma in enumerate((12,12,17)):
        weights=np.exp(-.5*(np.arange(-3*sigma,3*sigma+1)/sigma)**2)
        q=np.convolve(path[:,col],weights/weights.sum(),'same')
        p[:,col]+=w*(q-path[:,col])
    assert np.max(np.linalg.norm(p-path,axis=1))<.3
    return p

def support(model,master,j,entries,left,right,tracks,center,u):
    beam=model.beam
    top=max(e[1] for e in entries)
    if master=='TU' and 420<=j<580:
        # Find the deck on the normal section, not at the corresponding YD kilometre.
        deck=tracks['YD'][j]
        x=(deck-center)@u
        bottom=deck[2]-center[2]-1.69
        cap=min(bottom-.20,6.58)
        assert cap>6.1+top
        for edge in (left,right):
            if abs(edge-x)>2.25:
                model.mast(edge,0,-1.2,cap+1.35)
        a,b=min(left,x-1.24),max(right,x+1.24)
        beam((a+b)/2,cap+.09,-.11,b-a,.18,.11,0,19)
        for sign in (-1,1):
            beam(x+sign, (bottom+cap)/2,-.09,.12,bottom-cap,.09,0,19)
            beam(x+sign,bottom-.04,-.16,.39,.09,.16,0,19)
        print('A4 hanger',j,cap,bottom)
        return cap
    if master=='TU' and 3660<=j<4100:
        offsets={key:x for x,h,key,k in entries}
        gap=offsets['YU']-offsets['FD']
        if gap>6.4:
            middle=(offsets['YU']+offsets['FD'])/2+.92
            assert min(middle-offsets['FD'],offsets['YU']-middle)>2.25
            for x in (left,middle,right):model.mast(x,0,-1.2,9.4+top)
            for a,b in ((left,middle),(middle,right)):
                beam((a+b)/2,7.36+top,-.125,b-a,.32,.125,0,19)
                for x,side in ((a,1),(b,-1)):
                    model.brace(x,6.25+top,x+side,7.2+top,0,.09)
            print('A4 freight portal',j,round(gap,2))
            return 7.2+top
    old=any(a<=j<b for a,b in ((0,385),(610,855),(1080,1320),(1680,1980),
                               (2350,2640),(3070,3300),(3720,3870)))
    for x in (left,right):
        if old:lattice(model,x,0,-1.2,9.4+top)
        else:model.mast(x,0,-1.2,9.4+top)
    if old or right-left>26:
        # Translate the truss as a unit above the highest road.
        from m3_overhead import Overhead
        Overhead(lambda x,h,s:model.point(x,h+top,s),model.quad,
                 lambda x,h,*args,**kw:beam(x,h+top,*args,**kw),[]).portal(left,right,0)
    else:
        for z,h,w in ((7.23,.07,.15),(7.45,.37,.09),(7.67,.07,.15)):
            beam((left+right)/2,z+top,-w,right-left,h,w,0,19)
        for x,sign in ((left,1),(right,-1)):
            model.brace(x,6.17+top,x+sign*1.12,7.2+top,0,.085)
    return 7.2+top

def scenery(ctx):
    strip,box,finish=ctx['strip'],ctx['box'],ctx['finish']
    tracks=ctx['tracks']
    # Inspection walk, parapet uprights and girder lips on the descending line.
    deck=tracks['YD'][112:1010:2]
    for sign in (-1,1):
        strip(deck,.24,-.35,'cement',sign*1.96,.16)
        strip(deck,.08,-1.58,'steel',sign*1.72,.13)
        for z in (.48,.86):strip(deck,.034,z,'steel',sign*1.78,.064)
        for p in (deck+ctx['normals'](deck)*sign*1.78)[::2]:
            box(p-[0,0,.42],.044,1.34,'steel')
    # Trackside fences stop at the openings and platform approach.
    for key,sign,ranges in [('FU',-1,[(219,545),(576,960),(1090,1300),(1600,2010),
                                     (2180,2620),(2910,3290),(3460,3820)]),
                            ('TD',1,[(1120,1300),(1620,1930),(2290,2570),(2950,3380)])]:
        for a,b in ranges:
            r=tracks[key][a:b:2]
            fence=r+ctx['normals'](r)*sign*3.65
            strip(fence,.12,-.14,'cement',depth=.95)
            for h in (.12,.65,1.18):strip(fence,.026,h,'steel',depth=.05)
            for v in fence[::2]:box(v-[0,0,.19],.038,1.45,'steel')
    finish('A4 scenery')
