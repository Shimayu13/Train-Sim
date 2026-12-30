"""Tsurumi south turnback sidings. © OpenStreetMap contributors (ODbL)."""
import numpy as np
from m4541_higashi import stop


def layout(ways,poly,project,main,right,routes):
    jk = [path for name,_,path,_ in routes if name in ('JK+','JK-')]
    result=[]
    for way in ('225292525','225292526','225292523','225292524'):
        j,x=project(poly(ways[way][0]))
        order=j.argsort()
        s=np.arange(j.min(),j.max()+1)
        offset=np.interp(s,j[order],x[order])
        if len(result)<2:
            # Preserve two independent roads within the shifted simulator pair.
            bounds=[((path[s]-main[s])*right[s]).sum(1) for path in jk]
            offset=np.clip(offset,bounds[0]+3.55,bounds[1]-3.55)
            row=main[s]+right[s]*offset[:,None]
        else:
            k=len(result)-2
            # Both diagonals meet at the same mapped diamond. Keep the
            # stock rail tangent at the main line end before the platform.
            entry=result[1-k][1]
            offset[0]=((entry[s[0]-6473]-main[s[0]])*right[s[0]]).sum()
            offset[s==6756]=((result[k][1][-1]-main[6756])*right[6756]).sum()
            row=main[s]+right[s]*offset[:,None]
            u=np.clip((s-6756)/34,0,1)[:,None]
            row+=u*u*(3-2*u)*(jk[k][s]-row)
        result.append((s,row))
    return result


def build(ways,poly,project,main,right,routes,contacts,track):
    for i,(s,row) in enumerate(layout(ways,poly,project,main,right,routes)):
        track(row,True,chainage=s)
        if i<2:
            stop(row[::-1])
        for k in np.flatnonzero((s-24)%40==0):
            j=s[k]
            contacts.setdefault(j,[]).append((row[k]-main[j])@right[j])
