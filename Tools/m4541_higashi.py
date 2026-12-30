"""Higashi-Kanagawa throat. OSM © contributors, projected onto the model platforms."""
import numpy as np
from north_geometry import beam, block, steel, side, strip, cement

# Projected common nodes of 314088034, 363169646/647/648, 215226513.
LINKS = ((1526,1586,0,1),(1623,1698,1,0),
         (1651,1717,1,2),(1651,1718,2,1),(1731,1761,1,2))
FAN = {'363169642','363169649','363169650','363169643','363169640'}
STOPS = FAN - {'363169649','363169650'} | {'363169639','363169641','363169654','363169657','363169659'}


def throat(paths, down, track):
    roads = [np.column_stack([np.interp(np.arange(1800),j,c) for c in p.T])
             for j,p in paths]+[down]
    for a,b,left,right in LINKS:
        i=np.arange(a,b+1)
        t=((i-a)/(b-a))[:,None]
        w=t*t*(3-2*t)
        path=roads[left][i]*(1-w)+roads[right][i]*w
        assert np.allclose(path[[0,-1]],[roads[left][a],roads[right][b]])
        track(path,True,chainage=i)
        for k in (4,len(i)-5):
            u=side(path)[k]
            block(path[k]+u*1.18-[0,0,.14],u,.45,.72,.17,steel)


def yard_entry(xy,j,x,down):
    # The two feeder switches begin on JK. Preserve the original OSM
    # coordinates beyond their first shared yard node, including way 649.
    for k,station,limit in ((-1,1734,1751),(0,1779,1809)):
        if j[k]!=station or x[k]>23:
            continue
        t=np.clip((j-station)/(limit-station),0,1)
        xy=xy+(1-t*t*(3-2*t))[:,None]*(down[station,:2]-xy[k])
        assert np.linalg.norm(xy[k]-down[station,:2])<.001
    return xy


def stop(path):
    u=side(path)[-1]
    along=path[-1]-path[-2]
    along/=np.linalg.norm(along)
    c=path[-1]
    for sign in (-1,1):
        base=c+sign*.54*u
        beam(base-along*1.2,base+[0,0,.82],.12,.11,steel)
    block(c+[0,0,.68],u,1.64,.17,.24,0xCE8031)
    block(c+[0,0,.92],u,.48,.12,.16,0xF2EEE0)


def abutment(path,idx):
    section=path[idx:idx+129]
    u=side(section)
    for sign in (-1,1):
        edge=section+sign*u*1.8
        strip(edge,0,.08,.2,cement,.7)
        strip(edge,0,.10,.25,steel,.06)
    # Close the shallow approach beneath the slab.
    from north_geometry import ribbon
    for sign in (-1,1):
        edge=section+sign*u*1.78
        floor=edge.copy()
        floor[:,2]=section[0,2]-1.15
        ribbon(edge-[0,0,.5],floor,cement)
    height=section[-1,2]-section[0,2]
    block(section[-1]-[0,0,height+1.15],u[-1],3.64,1.25,height+.1,cement)
