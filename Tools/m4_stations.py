"""M4.2 station constraints, distances from Ofuna in metres (estimated)."""
import numpy as np

def straighten(line):
    # Unit-speed chord on both platform faces. Hermite joins preserve the
    # adjacent open-line positions and headings at either end.
    def p(s): return line[s+50].copy()
    axis=p(5320)-p(5090)
    axis/=np.linalg.norm(axis)
    origin=p(5090)
    def target(s): return origin+(s-5090)*axis
    def slope(s): return (p(s+1)-p(s-1))/2
    for a,b,u,v,m,n in [(4700,5030,p(4700),target(5030),slope(4700),axis),
                         (5240,5330,target(5240),p(5330),axis,slope(5330))]:
        t=np.arange(b-a+1)[:,None]/(b-a)
        line[a+50:b+51]=u+(v-u)*t*t*(3-2*t)+(b-a)*t*(1-t)*((1-t)*m-t*n)
    line[5080:5291]=target(np.arange(5030,5241)[:,None])

    tail=line[4750:]
    arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(tail,axis=0),axis=1))]
    grid=np.arange(len(tail))
    tangent=tail[-1]-tail[-2]
    tail[:]=np.column_stack([np.interp(grid,arc,col) for col in tail.T])
    tail+=np.maximum(grid-arc[-1],0)[:,None]*tangent

def taper(osm):
    a,b,w=osm['islands'][5]
    d=np.arange(len(w))-50
    t=np.clip((d-5047)/124,0,1)
    w-=1.35*(1-t*t*(3-2*t))
    assert min(w)>4
    return osm

# Both underground stairs follow the bridge flight from Ofuna. Leave the bridge piers clear.
wells=((5212,5226,1),(5250,5264,-1))

def underground(beam,section,wells=wells):
    for a,b,d in wells:
        x=section((a+b)/2)[0]
        for i in range(35):
            s=a+i*.4 if d>0 else b-(i+1)*.4
            y=1.09-.16*(i+1)
            beam(x,y-.09,s,2.6,.18,s+.4,0x787879)
            edge=s if d>0 else s+.37
            beam(x,y+.005,edge,2.6,.01,edge+.03,0xeac351)
            for side in (-1,1):
                beam(x+side*1.19,y+.9,s,.06,.06,s+.4,0xb5b8b9,ey=y+.9-.16*d)
        for side in (-1,1):
            beam(x+side*1.3,-1.2,a,.12,6.7,b,0x92999b)
            beam(x+side*1.3,2.17,a,.14,.07,b,0x43484a)
        end=b-.12 if d>0 else a
        beam(x,-1.2,end,2.6,6.7,end+.12,0x92999b)
