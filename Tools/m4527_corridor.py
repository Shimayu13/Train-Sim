"""Constrain OSM running roads in the same transverse frame as the station fans."""
import numpy as np


def ease(t):
    x=np.clip(t,0,1)
    return x*x*(3-2*x)


def fair(x,n):
    h=np.hanning(2*n+1)
    return np.convolve(np.pad(x,n,mode='edge'),h/h.sum(),'valid')


def turnout(base,branch,a,b):
    """Follow moving parent centrelines with matching endpoint tangents."""
    j=np.arange(a,b+1)
    w=ease((j-a)/(b-a))
    return base[j]*(1-w)+branch[j]*w


def express(ways,poly,project,main,right,down,hi,contacts,track,strip):
    from m4524_profile import P,U
    from north_geometry import cement
    # The ends of the four station roads are in the Yokosuka reference frame.
    anchors=[P[25100]+U[25100]*x for x in (29.3,42.3,47.1,60.1)]
    start=22290
    end=27975
    j=np.arange(start,end+1)
    west=np.full(len(j),np.inf)
    east=-west.copy()
    for ids,tags in ways.values():
        if tags.get('name')!='東海道新幹線' or tags.get('service') or len(ids)<2:continue
        k,u=project(poly(ids))
        if k.min()<22500 or k.max()>end:continue
        order=np.argsort(k)
        ix=(j>=k.min())&(j<=k.max())
        x=np.interp(j[ix],k[order],u[order])
        west[ix]=np.minimum(west[ix],x)
        east[ix]=np.maximum(east[ix],x)
    def alignment(x,anchor,last):
        x[0]=(anchor-main[start])@right[start]
        x[-1]=last
        valid=np.isfinite(x)
        x=np.interp(j,j[valid],x[valid])
        return fair(x,52)
    # Leave room for a standard gauge train beside the widened Shimbashi island.
    # Smooth a conservative envelope instead of clipping each vertex separately.
    edge=np.maximum.reduce([down[j+k]+4.65 for k in range(-36,37,3)])
    west=fair(np.maximum(alignment(west,anchors[0],15.9),edge),33)
    east=fair(np.maximum(alignment(east,anchors[3],20.1),west+4.5),33)
    w=ease((j-27820)/155)
    west=west*(1-w)+15.9*w
    east=east*(1-w)+20.1*w
    for x,anchor in [(west,anchors[0]),(east,anchors[3])]:
        x[:160]+=((anchor-main[start])@right[start]-x[0])*(1-ease(np.arange(160)/159))
    assert min(west-down[j])>4.2 and min(east-west)>4
    print('Shinkansen minimum lateral gap',min(west-down[j]),min(east-west),flush=True)
    hi[j]=np.maximum(hi[j],east+3)
    rows=[]
    for i,anchor in enumerate(anchors):
        x=west if i<2 else east
        if i in (1,2):
            # Keep the central passing lines until they meet their running road.
            centre=west+(east-west)*(0.5+(-2.4 if i==1 else 2.4)/np.maximum(5,east-west))
            x=centre+(x-centre)*ease((j-start-50)/260)
            x=x[:311]
        ids=j[:len(x)]
        path=main[ids]+right[ids]*x[:,None]
        path+=(anchor-path[0])*(1-ease((ids-start)/260))[:,None]
        track(path,True,standard=True,chainage=ids)
        rows.append(path)
        for k in np.flatnonzero((ids-24)%40==0):
            contacts.setdefault(ids[k],[]).append(float(x[k]))
    # Keep the station-end grade supported until it meets the common deck.
    for p in (rows[0],rows[3]):
        strip(p[:261],0,2.03,-.46,cement,1.05)
    return rows
