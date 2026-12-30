"""Higashi-Totsuka. Use one station mesh on both sides of the JT 9450 cut."""
import json
from pathlib import Path
import numpy as np
from m4520_alignment import smooth

def freight(tracks):
    # Fair the OSM splice onto the north tangent, keeping the two roads paired.
    for key in ('FD','FU'):
        r=tracks[key]
        kernel=np.hanning(151)
        x=np.convolve(r[:,0],kernel/kernel.sum(),'same')
        f=np.clip(np.minimum(r[:,1]-8550,8810-r[:,1])/65,0,1)
        r[:,0]+=(x-r[:,0])*f*f*(3-2*f)
    for key,other in [('FU','FD'),('FD','YU')]:
        a,b=tracks[key][340:600],tracks[other][:700]
        gap=min(np.linalg.norm(b[:,:2]-v[:2],axis=1).min() for v in a)
        print('A5 spacing',key,other,gap)
        assert gap>3.78

def supports(model,entries,grid,station):
    from m46_kasama import lattice
    from m3_overhead import Overhead
    # Independent JT and lower JO/freight spans. Keep all wire anchors.
    for upper in (False,True):
        group=sorted(e for e in entries if e[2].startswith('T')==upper)
        if not group:continue
        top=max(e[1] for e in group)
        def beam(x,h,*args,**kw):model.beam(x,h+top,*args,**kw)
        frame=Overhead(lambda x,h,s:model.point(x,h+top,s),model.quad,beam,[])
        posts=[group[0][0]-2.68,group[-1][0]+2.68]
        if not upper:
            offsets={k:x for x,h,k,i in group}
            if 'FD' in offsets and 'YU' in offsets and offsets['YU']-offsets['FD']>6:
                posts.insert(1,(offsets['YU']+offsets['FD'])/2)
        for n,x in enumerate(posts):
            pt=frame.point(x,0,0)
            dist=np.sum((grid[:,:,:2]-pt[:2])**2,axis=2)
            near=grid[:,:,2][dist<8**2]
            base=min(-1.2,near.min()-pt[2]-.35) if near.size else -3.8
            beam(x,(base-.46)/2,-.34,.68,-.46-base,.34,0,11)
            if (n==0 and not upper) or (upper and n==1 and station<9450):
                lattice(frame,x,0,-.65,8.65)
            else:frame.mast(x,0,-.65,8.65)
            print('A5 footing',round(station),*pt[:2],pt[2]+base)
        for a,b in zip(posts,posts[1:]):frame.portal(a,b,0)
        for x,h,k,i in group:model.suspension(x,h+5.1,0,1 if i%2 else -1,7.2+top)

def platform(ctx):
    rows,prism,finish=ctx['rows'],ctx['prism'],ctx['finish']
    paths=json.loads((Path(__file__).resolve().parents[1]/'Local/M453/C/scene.json').read_text())['tracks']
    up=np.array(paths['YU'])[90:416]
    down=smooth('YD',np.array(paths['YD']))
    u=ctx['normals'](up)
    width=np.array([np.linalg.norm(down[:,:2]-v[:2],axis=1).min() for v in up])-3.3
    print('A5 widths',width[0],width.max(),width[-1])
    assert width.min()>4.4
    mid=up+u*(1.65+width[:,None]/2)
    def block(i,x,z,w,d,h,c):
        v=mid[i]+x*u[i]
        t=np.array([-u[i,1],u[i,0],0])
        prism([(v+a*w*u[i]+b*d*t)[:2] for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))],
              v[2]+z,v[2]+z+h,c)
    def band(x,z,y,h,c,part=slice(None)):
        def point(a,b):return mid+u*np.asarray(a).reshape(-1,1)+[0,0,b]
        rows(np.stack([point(x,z),point(y,h)],1)[part],c)
    w=width/2
    band(-w,1.1,w,1.1,'cement')
    band(-w,.83,w,.83,'gray')
    for side in (-1,1):
        e=w*side
        def rim(a,b,z,h,c):band(e-side*a,z,e-side*b,h,c)
        rim(0,0,.83,1.1,'cement')
        rim(.05,.05,.70,.83,'cement')
        rim(.05,.32,.70,.70,'cement')
        rim(.36,.36,-1.3,.83,'cement')
        rim(.02,.58,1.109,1.109,'wall')
        rim(.045,.145,1.12,1.12,'warning')
        rim(.62,.94,1.12,1.12,'edge')
        for i in range(1,325,3):
            block(i,side*(w[i]-.31),1.11,.15,.018,.008,'roof')
        for i in range(3,325,6):
            block(i,side*(w[i]-.26),-.81,.13,.19,1.65,'cement')
        for part in (slice(4,143),slice(196,322)):
            lip=side*(w-.18)
            band(0,4.94,lip,5.28,'roof',part)
            band(0,4.8,lip,5.14,'gray',part)
            band(lip,5.02,lip,5.31,'wall',part)
            band(lip-side*.62,4.88,lip-side*.78,4.88,'lightPanel',part)
            band(lip-side*.7,4.88,lip-side*.7,5.11,'steel',part)
        for i in range(7,322,10):
            if 142<i<196:continue
            x=side*(w[i]-1.77)
            block(i,x,1.1,.135,.14,3.79,'wall')
            block(i,x,2.85,.145,.15,.21,'warning')
            block(i,x,1.11,.17,.18,.33,'steel')
            block(i,side*w[i]/2,4.65,w[i]/2,.085,.22,'steel')
            if i%30==7:block(i,x-side*.52,4.03,.45,.09,.52,'beam')
    for i in (0,325):
        block(i,0,-.8,w[i],.07,1.9,'cement')
        for x in np.linspace(.35-w[i],w[i]-.35,7):block(i,x,1.1,.035,.035,1.1,'steel')
        for h in (1.6,2.17):block(i,0,h,w[i]-.32,.04,.045,'steel')
    finish('Higashi-Totsuka • island')
    return mid

def concourse(ctx,mid):
    prism,box,finish=ctx['prism'],ctx['box'],ctx['finish']
    tracks=ctx['tracks']
    def rect(x,y,z,a,b,h,c):
        prism([(x-a,y-b),(x+a,y-b),(x+a,y+b),(x-a,y+b)],z,z+h,c)
    # OSM station footprint 225813527, spanning the east and west exits.
    z=mid[160,2]
    rect(2340,8486,z+7,28,28,.65,'cement')
    rect(2340,8486,z+7.65,27,26,4.2,'wall')
    rect(2340,8486,z+11.85,28.5,27.5,.45,'roof')
    for sign in [-1,1]:
        for x in range(2315,2367,3):
            rect(x,8486+sign*26,z+8.5,1.36,.1,2.45,'glass')
        rect(2340+sign*39,8466,z+7,11,4,.55,'cement')
        rect(2340+sign*39,8466,z+11,11,4,.25,'gray')
        for i in range(38):
            j=169+sign*(24-i//3)
            v=mid[j]
            rect(v[0],8486+sign*(24-.3*i),v[2]+1.1+(z+7.5-v[2]-1.1)*i/37,1.28,.155,.18,'cement')
        for i in range(18,len(mid)-18,12):
            v=mid[i]
            if 120<i<211:continue
            rect(v[0]+sign*.84,v[1],v[2]+1.5,.27,1,.12,'beam')
            for dy in [-.8,.8]:box(v+[sign*.84,dy,1.1],.065,.4,'steel')
    # White supports under the concourse, between the freight and JO roads.
    for j in range(147,196,12):
        v=mid[j]-ctx['normals'](mid)[j]*(2.9+np.linalg.norm(mid[j]-tracks['YU'][np.argmin(abs(tracks['YU'][:,1]-mid[j,1]))]))
        rect(v[0],v[1],z-1,.38,.38,8.05,'cement')
    for y in range(8462,8515,12):
        for x in (2313,2339,2367):
            if min(np.linalg.norm(q[:,:2]-[x,y],axis=1).min() for q in tracks.values())>2.7:
                rect(x,y,z-3,.52,.52,10.1,'cement')
    rect(2338,8480,z+1.1,1.3,1.45,6.6,'glass')
    for i in (40,103,239,298):
        x,y,h=mid[i]
        rect(x,y,h+3.3,1.35,.09,.75,'wall')
        rect(x,y,h+3.38,1.36,.1,.13,'beam')
        rect(x,y,h+4.05,.05,.05,1.1,'steel')
    finish('Higashi-Totsuka concourse, stairs, lift and furniture')
