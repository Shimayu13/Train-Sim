"""South approach to Shinagawa. OSM contributors, ODbL. Heights are estimates."""
import numpy as np
from m453_sources import arc,interp

# Retain the bridge and covered sections excluded by the generic ground pass.
PAIRS=(
 ((211472339,211472356,1565541042,1551483368,1565076682,1551483367),
  (211472444,211472312,1565076681,210181293,1551483365)),
 ((799403762,211472454,211472354,74255022),
  (211472410,799403763,74254982,74255024)))
SPECIAL={str(k) for pair in PAIRS for chain in pair for k in chain}

def crossing(ways,poly,project,main,right,down,routes,lo,hi,contacts,
             track,strip,side,block):
    exits=[]
    steel=0x13536368
    concrete=0x0bada99f
    wire=0x15292d31
    for standard,pair in enumerate(PAIRS):
        j=np.arange(20490,21324 if standard else 21300)
        raw=[]
        for chain in pair:
            pieces=[]
            for key in chain:
                xy=poly(ways[str(key)][0])
                if xy[0,1]>xy[-1,1]:xy=xy[::-1]
                if pieces:assert np.linalg.norm(xy[0]-pieces[-1][-1])<.1,key
                pieces.append(xy)
            p=np.vstack([pieces[0]]+[v[1:] for v in pieces[1:]])
            s=arc(p)
            xy=interp(np.linspace(0,s[-1],int(s[-1]*4)),s,p)
            k,u=project(xy)
            ix=np.argsort(k)
            ids,starts,counts=np.unique(k[ix],return_index=True,return_counts=True)
            raw.append(np.interp(j,ids,np.add.reduceat(u[ix],starts)/counts))
        center=np.mean(raw,axis=0)
        # Filter the centre, then reconstruct both rails with a common normal.
        # A lateral offset in the player frame alone narrows oblique pairs.
        p=main[j]+right[j]*center[:,None]
        window=np.hanning(49)
        for axis in (0,1):
            v=p[:,axis]
            t=np.arange(len(v))*(v[-1]-v[0])/(len(v)-1)
            v[:]=t+np.convolve(np.pad(v-t,24,mode='reflect'),window/window.sum(),'valid')
        u=side(p)
        half=2.18 if standard else 1.96
        h=10.6 if standard else 9.45
        # Ease the descent over the full approach, leaving the crossing level.
        t=np.clip((j-20760)/515,0,1)
        lift=h*(1-t*t*(3-2*t))
        p[:,2]+=lift
        # Move both tracks together so a clearance correction cannot narrow
        # the pair. Ease the shift before the at-grade station approach.
        if not standard:
            left=((p-half*u-main[j])*right[j]).sum(1)
            delta=np.maximum(0,down[j]+3.85-left)*(j>20800)
            p+=right[j]*np.convolve(delta,window/window.sum(),'same')[:,None]
        for sign in (-1,1):
            road=p+sign*half*u
            lateral=((road-main[j])*right[j]).sum(1)
            if standard:
                # Meet the original north-side tracks exactly at the cut.
                xy=poly(ways[str(pair[int(sign>0)][-1])][0])
                end=xy[np.argmax(xy[:,1])]
                t=np.linspace(0,1,45)
                road[-45:,:2]+=(t*t*(3-2*t))[:,None]*(end-road[-1,:2])
            exits.append(road[-2:].copy())
            track(road,True,standard=bool(standard),chainage=j)
            for i in np.flatnonzero((lift<.1)&((j-24)%40==0)):
                contacts.setdefault(j[i],[]).append(float(lateral[i]))
            for name,start,path,_ in [('TU',0,main,None),('TD',0,main+right*down[:,None],None),*routes]:
                if name not in ('TU','TD','JK+','JK-'):continue
                # Check true horizontal distance through adjacent metre samples.
                for shift in range(-4,5):
                    delta=road-path[j-start+shift]
                    close=np.linalg.norm(delta[:,:2],axis=1)<3.4
                    if close.any():
                        assert delta[close,2].min()>8.8,(standard,name,j[close][0])
        lo[j]=np.minimum(lo[j],center-half-2.4)
        hi[j]=np.maximum(hi[j],center+half+2.4)
        end=np.searchsorted(j,21276)
        width=half+2.03
        strip(p[:end],0,width,-.47,concrete,1.03)
        for sign in (-1,1):
            strip(p[:end],sign*width,.14,.45,concrete,1.86)
            strip(p[:end],sign*width,.19,.52,steel,.09)
            strip(p[:end],sign*(width+.03),.19,-.97,steel,.31)
        for i in range(6,end,36):
            if lift[i]<.15:continue
            for sign in (-1,1):
                block(p[i]+sign*(width-.24)*u[i]-[0,0,.43],u[i],.2,.22,6.96,steel)
                block(p[i]+sign*half*u[i]+[0,0,5.11],u[i],.065,.065,1.26,wire)
            block(p[i]+[0,0,6.36],u[i],width*2,.24,.24,steel)
        for i in range(8,end,24):
            if lift[i]<1.6:continue
            # Never plant piers on a running road, including the Yamanote pair.
            if min([abs(center[i]),abs(center[i]-down[j[i]])]+[
                abs(center[i]-x[j[i]-a]) for _,a,_,x in routes if a<=j[i]<a+len(x)])<3.6:continue
            block(p[i]-[0,0,lift[i]+.8],u[i],2.25,2.0,lift[i]-.6,concrete)
            block(p[i]-[0,0,2.14],u[i],width*1.82,2.12,.7,concrete)
        print('Shinagawa bridge',standard,'height',h,'spacing',2*half,flush=True)
    return exits
