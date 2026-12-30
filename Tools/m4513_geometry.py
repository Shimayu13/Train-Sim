"""Intersect mapped road segments with the actual sampled track, in metres."""
import numpy as np

def crossings(track,points,start,end):
    first=max(0,int(start))
    path=track[first:min(len(track),int(end)+1),:2]
    if len(path)<2:return
    v=np.diff(path,axis=0)
    def cross(a,b):return a[...,0]*b[...,1]-a[...,1]*b[...,0]
    for a,b in zip(points,points[1:]):
        w=b-a
        length=np.linalg.norm(w)
        if length<.1:continue
        det=cross(v,w)
        valid=np.abs(det)>1e-8
        det=np.where(valid,det,1.)
        delta=a-path[:-1]
        t=cross(delta,w)/det
        s=cross(delta,v)/det
        for j in np.flatnonzero(valid&(t>=0)&(t<1)&(s>=0)&(s<=1)):
            yield first+j+t[j],a+s[j]*w,w/length


def relief(main,right,lo,hi,floor):
    """Cross sections sampled from the locally cached GSI DEM5A tiles."""
    from m453_sources import cache,tile
    def gaussian_filter(data,sigma):
        weights=np.exp(-.5*(np.arange(-3,4)/sigma)**2)
        weights/=weights.sum()
        for axis in (0,1):
            data=np.apply_along_axis(lambda v:np.convolve(v,weights,"same"),axis,data)
        return data
    # Keep full width of rail formation flat; blend out to DEM across its shoulders.
    cross=np.arange(-320,321,10)
    station=np.arange(0,len(main),10)
    p=main[station,None,:2]+right[station,None,:2]*cross[None,:,None]
    lon,lat=np.deg2rad(p.reshape(-1,2)/[90900,110950]+[139.531,35.354]).T
    x=((lon/np.pi+1)*2097152).astype(int)
    y=((1-np.arcsinh(np.tan(lat))/np.pi)*2097152).astype(int)
    raw=np.full(len(x),np.nan)
    for a,b in set(zip(x//256,y//256)):
        if not (cache/f'{a}-{b}.txt').exists():continue
        mask=(x//256==a)&(y//256==b)
        raw[mask]=tile(a,b)[y[mask]%256,x[mask]%256]-10.32
    raw=raw.reshape(len(station),-1)
    known=np.isfinite(raw)
    print('DEM samples',known.sum(),raw.size,flush=True)
    weight=gaussian_filter(known.astype(float),.85)
    heights=gaussian_filter(np.where(known,raw,0),.85)/np.maximum(weight,.001)
    gap=np.maximum(lo[station,None]-cross,cross-hi[station,None])
    blend=np.clip((gap-5)/39,0,1)
    # Expose mapped slopes closer to the formation while keeping track beds flat.
    local=np.clip(np.minimum(station-1300,7100-station)/200,0,1)[:,None]
    blend+=local*(np.clip((gap-5)/23,0,1)-blend)
    mix=blend*blend*(3-2*blend)*np.clip(weight*3,0,1)
    delta=np.clip(heights-floor[station,None],-10,42)*mix
    for a,b in [(7578,7706),(10740,11180)]:
        delta*=np.clip(np.maximum(a-station,station-b)/45,0,1)[:,None]
    delta[:10]*=np.linspace(0,1,10)[:,None]
    delta[-15:]*=np.linspace(1,0,15)[:,None]
    def sample(j,x):
        a=np.clip(np.asarray(j)/10,0,len(station)-1.00001)
        b=np.clip(np.asarray(x)/10+32,0,len(cross)-1.00001)
        k=a.astype(int);l=b.astype(int)
        u=a-k;v=b-l
        return ((1-u)*((1-v)*delta[k,l]+v*delta[k,l+1])+
                 u*((1-v)*delta[k+1,l]+v*delta[k+1,l+1]))
    return sample
