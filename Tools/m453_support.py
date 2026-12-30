"""Support graded track using the same terrain and adjacent lines as the scene."""
import numpy as np
from mathutils.kdtree import KDTree

def index(points):
    tree=KDTree(len(points))
    for j,(x,y,z) in enumerate(points):tree.insert((x,y,0),j)
    tree.balance()
    return tree

def ground(ctx):
    if '_floor' not in ctx:
        p=ctx.get('land',ctx.get('grid')).reshape(-1,3)
        tree=index(p)
        def floor(v):
            return p[tree.find((v[0],v[1],0))[1],2]
        ctx['_floor']=floor
    return ctx['_floor']

def foundation(ctx,key,r):
    floor=ground(ctx)
    # Keep water, tunnel mouths and the space beneath elevated spans open.
    h=np.array([floor(v) for v in r])
    gap=r[:,2]-h
    ok=(gap>.5)&(gap<2.65)
    tunnel=ctx['data'].get('tunnels',{}).get(key[0])
    if tunnel:ok[tunnel[0]:tunnel[1]+1]=False
    u=ctx['normals'](r)
    w=1.92 if key.startswith('KK') else 1.74
    for side in (-1,1):
        lip=r+u*side*(w-.02)-[0,0,.45]
        foot=r+u*side*(w+.85)
        foot[:,2]=np.minimum(h,[floor(v) for v in foot])-.45
        pts=np.stack([lip,foot],1)
        for run in np.split(np.flatnonzero(ok),np.where(np.diff(np.flatnonzero(ok))>1)[0]+1):
            if len(run)>1:ctx['rows'](pts[run,::side],'shoulder')

def bridge(ctx,key,r,depth,spacing):
    floor=ground(ctx)
    box,strip=ctx['box'],ctx['strip']
    side=ctx['normals'](r)
    other=np.vstack([q for k,q in ctx['tracks'].items() if k!=key])
    tree=index(other)
    def clear(v):
        return all(other[k,2]>v[2]-3 for _,k,d in tree.find_range((*v[:2],0),3.35))
    # Close the bottom of the open sweep and retain shallow approaches.
    strip(r,1.76,-depth,'beam')
    low=np.array([v[2]-floor(v)<3.9 for v in r])
    for sign in (-1,1):
        top=r+side*sign*1.74-[0,0,depth-.05]
        foot=top.copy()
        foot[:,2]=[min(v[2],floor(v)-.7) for v in top]
        for run in np.split(np.flatnonzero(low),np.where(np.diff(np.flatnonzero(low))>1)[0]+1):
            if len(run)>1:ctx['rows'](np.stack([top[run],foot[run]],1)[:,::sign],'cement')
    portals=0
    supports=[]
    for j in range(spacing//2,len(r),spacing):
        v=r[j]
        if ctx.get("route_one") and ctx["route_one"](v)<11:continue
        if v[2]-floor(v)<3.7:continue
        cap=v[2]-depth+.03
        if clear(v):
            feet=[v]
            box(np.r_[v[:2],cap-.44],1.22,.44,'cement')
        else:
            feet=[]
            for sign in (-1,1):
                for offset in np.arange(3.5,45,.5):
                    q=v+side[j]*sign*offset
                    if clear(q):
                        feet.append(q)
                        break
            if len(feet)!=2:raise ValueError((key,j,'no clear portal'))
            beam=np.array(feet)
            beam[:,2]=cap
            strip(beam,.88,0,'beam',depth=.65)
            portals+=1
        for q in feet:
            base=floor(q)-.8
            if base>=cap-.4:raise ValueError((key,j,'pier below terrain'))
            supports.append(list(map(float,[*q[:2],base,cap-.39])))
            box(np.r_[q[:2],base],.66,cap-.39-base,'cement')
    ctx.setdefault('pier_checks',[]).extend(supports)
    print('Support portals',key,portals,flush=True)
