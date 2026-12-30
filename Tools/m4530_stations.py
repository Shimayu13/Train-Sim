"""Northern station approaches, constrained to existing track and CityGML meshes."""
import json
from pathlib import Path
import numpy as np
from north_geometry import side, strip, block, beam, steel, cement, wire, ribbon

def keikyu(main, ways, poly, project, track):
    station=json.loads(Path('Local/M453/E/station.json').read_text())['routes']
    lines=[]
    for name,keys in [('KK2',[143670054,1011639092,1011639091]),
                      ('KK1',[954496451,1011639094,1011639093])]:
        last=np.array(station[name][-2:])
        points=[last[-1,:2]]
        for key in keys:
            xy=poly(ways[str(key)][0])
            if np.linalg.norm(xy[-1]-points[-1])<np.linalg.norm(xy[0]-points[-1]):
                xy=xy[::-1]
            assert np.linalg.norm(xy[0]-points[-1])<.1
            points.extend(xy[1:])
        d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
        s=np.arange(0,d[-1],1.)
        xy=np.stack([np.interp(s,d,c) for c in np.asarray(points).T],1)
        trend=xy[0]+(xy[-1]-xy[0])*(s/s[-1])[:,None]
        w=np.hanning(35)
        xy=trend+np.stack([np.convolve(np.pad(v,17,mode='edge'),w/w.sum(),'valid') for v in (xy-trend).T],1)
        j,x=project(xy)
        p=np.c_[xy,main[j,2]]
        t=np.minimum(1,s/45)[:,None]
        p+=(last[-1]+s[:,None]*(last[-1]-last[0])-p)*(1-t)**2*(1+2*t)
        assert np.linalg.norm(p[0]-last[-1])<1e-5
        lines.append(p)
    # Keep two distinct tracks through the bend next to the JR approach.
    outer=lines[1]
    tangent=side(lines[0])
    gaps=[]
    for pt in outer:
        k=np.argmin(np.linalg.norm(lines[0]-pt,axis=1))
        gaps.append((pt-lines[0][k])@tangent[k])
    # Expand a moving maximum before smoothing so the narrowest curve
    # remains clear even after the lateral correction has been filtered.
    delta=np.maximum(0,3.65-np.asarray(gaps))
    envelope=np.max(np.lib.stride_tricks.sliding_window_view(np.pad(delta,18,mode="edge"),37),axis=1)
    window=np.hanning(37)
    move=np.convolve(np.pad(envelope,18,mode="edge"),window/window.sum(),"valid")
    outer+=side(outer)*move[:,None]*np.sin(np.minimum(1,np.arange(len(outer))/20)*np.pi/2)[:,None]**2
    corridor=[]
    for p in lines:
        j,x=project(p[:,:2])
        corridor.append(np.interp(np.arange(len(main)),j,x,right=1e4))
        track(p,True,standard=True,chainage=j)
        strip(p,0,2.02,-.48,cement,.85)
    p=lines[1]
    u=side(p)
    for i in range(26,len(p),36):
        base=p[i]+u[i]*2.45
        block(base-[0,0,.54],u[i],.24,.24,7.15,steel)
        block(base-[0,0,.54],u[i],.56,.56,.76,cement)
        beam(base+[0,0,6.32],base-u[i]*6.8+[0,0,6.32],.18,.18,steel)
        beam(base+[0,0,5],base-u[i]*2+[0,0,6.32],.1,.1,steel)
        for row in lines:
            k=np.argmin(np.linalg.norm(row-p[i],axis=1))
            block(row[k]+[0,0,5.1],u[i],.07,.07,1.22,wire)
    print('Keikyu joined',*[len(p) for p in lines])

    return np.minimum(*corridor)-2.4, np.maximum(*corridor)+2.4

# Chainages identify station envelopes, not indices in a particular GML release.
def overhead(j,x,m):
    if abs(x)>44: return False
    height=np.ptp(m[:,:,2])
    return any(abs(j-center)<radius and height>=minimum for center,radius,minimum in
               [(17173,45,10),(19302,42,12),(25366,80,16),(27680,45,10)])

def edges(routes,a,b,x,width):
    # Only adjust a face when the adjacent track is present for the whole island.
    n=b-a+1
    out=[]
    for sign in (-1,1):
        target=x+sign*(width/2+1.76)
        lines=[values[a-start:b-start+1] for key,start,_,values in routes
               if key[:2] in ('JK','JY') and start<=a and b<start+len(values)]
        best=min(lines,key=lambda v:np.max(abs(v-target)),default=None)
        edge=np.full(n,x+sign*width/2)
        if a in (1295,3514,6808):
            if a!=1295 or (x<20)==(sign<0):
                key="JK+" if sign<0 else "JK-"
                edge=next(v[a:b+1] for k,_,_,v in routes if k==key)-sign*1.76
        elif best is not None and np.max(abs(best-target))<.85:
            edge=best-sign*1.76
        out.append(edge[:,None])
    l,r=out
    assert np.min(r-l)>3.7
    return (l+r)/2,r-l

def furniture(row,center,width):
    """Fascia, expansion joints and suspended wayfinding on local platform frames."""
    u=side(row)
    for sign in (-1,1):
        edge=row+u*(center+sign*width/2)
        ribbon(edge+[0,0,.98],edge+[0,0,.79]+u*sign*.026,0x13495357)
        strip(row,center+sign*(width/2-.92),.023,1.121,0x0BF2EEE4)
    for k in range(14,len(row)-4,32):
        c=row[k]+u[k]*center[k,0]
        for sign in (-1,1):
            post=c+u[k]*sign*.81
            block(post+[0,0,4.3],u[k],.046,.06,1.05,steel)
        block(c+[0,0,3.73],u[k],2.14,.16,.62,0x13212931)
        block(c+[0,0,3.77],u[k],2.12,.18,.07,0x13A9BF4A)
        for sign in (-1,1):
            block(c+u[k]*sign*.49+[0,0,4.07],u[k],.69,.18,.075,0x08E9E6D5)

def hall(main,right,vec,j,x,w,length,h):
    """Elevated glazed station envelope above the JR wire clearance."""
    c=main[j]+right[j]*x
    f=np.r_[vec[j],0]
    block(c+[0,0,7.8],right[j],w,length,h,0x13B7B7B1)
    block(c+[0,0,7.48],right[j],w+.6,length+.6,.32,steel)
    for side_sign in (-1,1):
        front=c+f*side_sign*(length/2+.13)
        for y in np.arange(8.55,7.8+h-2.1,3.55):
            block(front+[0,0,y],right[j],w-.4,.28,2.12,0x13354957)
            block(front+[0,0,y+2.12],right[j],w,.65,.15,0x13D9DAD8)
            for offset in np.arange(1,w-1,2.3):
                block(front+right[j]*(offset-w/2)+[0,0,y],right[j],.095,.36,2.12,steel)
    block(c+[0,0,7.8+h],right[j],w+1,length+1,.27,steel)
