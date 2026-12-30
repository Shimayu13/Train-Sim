"""Totsuka YD viaduct. Approximate support stations from JT cab 1:11:26–1:11:45."""
import numpy as np
from m453_support import ground,index

def flyover(ctx,start,end):
    tracks=ctx['tracks']
    yd,tu=tracks['YD'],tracks['TU']
    floor=ground(ctx)
    strip,rows,add=ctx['strip'],ctx['rows'],ctx['add']
    deck=yd[start:end]
    cross=ctx['normals'](yd)
    jt=ctx['normals'](tu)
    tree=index(np.vstack([p for k,p in tracks.items() if k!='YD']))
    checks=ctx.setdefault('pier_checks',[])
    rng=np.random.default_rng(46043)
    strip(deck,1.76,-1.69,'beam')
    # Retaining walls end just inside the first and last open spans.
    for sign in (-1,1):
        for a,b in ((start,196),(873,end)):
            lip=yd[a:b]+cross[a:b]*sign*1.74-[0,0,1.64]
            toe=lip.copy()
            toe[:,2]=[min(p[2],floor(p)-.8) for p in lip]
            rows(np.stack([lip,toe],1)[:,::sign],'cement')
        strip(yd[195:874],.095,-1.53,'seam',sign*1.63,.18)

    def section(profile,half,mat,post=False):
        # Extrude a transverse section along the local tangent.
        vertices=[pt(x,y,z) for z in (-half,half) for x,y in profile]
        n=len(profile)
        faces=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        add(vertices,faces+[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))],mat)
        if post:
            for v in vertices:
                clearance=tree.find((*v[:2],0))[2]
                assert clearance>2.04,(s,v,clearance)
            checks.append(dict(station=s,corners=np.array(vertices).tolist()))

    def pt(x,h,z=0):
        return origin+axis*x+tangent*z+[0,0,h]
    def box(x,w,lo,hi,d,mat,post=False):
        a,b=x-w/2,x+w/2
        section([(a,lo),(b,lo),(b,hi),(a,hi)],d,mat,post)

    # Closely spaced twin RC columns, aligned with the curving high road.
    for s in [*range(195,448,12),*range(586,874,12)]:
        origin=yd[s].copy()
        cap=origin[2]-1.69
        origin[2]=0
        axis=cross[s]
        tangent=axis[[1,0,2]]*[-1,1,0]
        box(0,3.74,cap-.46,cap+.02,.71,'pierRC')
        for sign in (-1,1):
            x=sign*1.06
            base=min(floor(pt(x,0)),tu[s,2])-.83
            box(x,.86,base,cap-.45,.49,'pierRC',True)
            box(x,1.02,base,base+.47,.58,'cement')
            box(x,.92,cap-.76,cap-.69,.53,'seam')
            section([(x-.43,cap-1.1),(x+.43,cap-1.1),(x+.76,cap-.46),
                     (x-.76,cap-.46)],.5,'cement')
        if s%3==1:
            box(0,1.28,cap-1.04,cap-.5,.35,'cement')

    # The legs follow the two sides of JT, not the centre of the skew deck.
    for s,left,right in [(466,-3.63,11.0),(491,-3.63,9.65),(516,-3.8,8.62),
                         (541,-4.45,8.25),(566,-6.85,8.12)]:
        origin=tu[s].copy()
        origin[2]=0
        axis=jt[s]
        tangent=axis[[1,0,2]]*[-1,1,0]
        xdeck=(yd[s]-origin)@axis
        soffit=yd[s,2]-1.69
        bottom=soffit-.30
        top=bottom+1.42
        assert bottom-tu[s,2]>6.65
        box(xdeck,3.7,bottom,soffit+.02,.62,'seam')
        for x,sign in ((left,1),(right,-1)):
            base=min(floor(pt(x,0)),tu[s,2])-.8
            # A taper, curved inside knee and rounded outside shoulder.
            outline=[(-.38,base),(.38,base),(.62,bottom-.82)]
            for angle in np.linspace(np.pi,np.pi/2,9)[1:]:
                outline.append((1.44+.82*np.cos(angle),bottom-.82+.82*np.sin(angle)))
            outline.append((1.44,top))
            for angle in np.linspace(np.pi/2,np.pi,7):
                outline.append((-.06+.55*np.cos(angle),top-.55+.55*np.sin(angle)))
            section([(x+sign*u,h) for u,h in outline],.65,'portalIvory',True)
            box(x,1.1,base,base+.74,.76,'cement')
            end=xdeck-sign*1.75
            begin=x+sign*1.44
            assert (end-begin)*sign>0
            box((begin+end)/2,abs(end-begin),bottom,top,.65,'portalIvory')
            # Splice plates, bolt rows and narrow rust runs on both faces.
            for z in (-.662,.662):
                def plate(a,b,h,w,mat):
                    add([pt(a,b,z),pt(a+h,b,z),pt(a+h,b+w,z),pt(a,b+w,z)],[(0,1,2,3)],mat)
                for i in range(14):
                    a=x+rng.uniform(-.33,.33)
                    b=rng.uniform(base+.8,top-.7)
                    plate(a,b,rng.uniform(.025,.085),min(top-.48-b,rng.uniform(.18,1.1)),
                          'stain' if i%3 else 'rust')
                for a in np.arange(min(begin,end),max(begin,end)-.1,.21):
                    length=rng.uniform(.14,.97)
                    plate(a,top-length,.065,length,'stain')
            box(x,.99,bottom-1.79,bottom-1.28,.68,'portalBlue')
            for z in (-.69,.69):
                for dx in (-.35,-.12,.12,.35):
                    for h in (bottom-1.71,bottom-1.4):
                        plate(x+dx,h,.045,.045,'seam')
        print('JT frame',s,left,right,round(bottom-tu[s,2],2))
