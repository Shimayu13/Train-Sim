"""Final horizontal alignment correction for the A4 Metal export, in metres.

Keep the OSM corridor, skew road crossing, station throats and TU datum.
Apply once to a fresh export, including the matching train paths.
"""
import json
from pathlib import Path
import shutil
import struct
import numpy as np
from m4520_alignment import smooth
from m46_apply import res, read

stage=Path('Local/M46/Spacing')
files=('Yokohama.m3pack','YokohamaUp.bin','DownRoads.bin')

def ramp(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)

class Corridor:
    def __init__(self):
        raw=json.loads(Path('Local/M453/corridor.json').read_text())['tracks']
        self.p=p=np.array(raw['TU'])[:,:2]
        self.s=s=np.arange(len(p))+5350
        self.u=u=np.gradient(p,axis=0)[:,::-1]*[1,-1]
        u/=np.linalg.norm(u,axis=1)[:,None]
        offsets=[]
        for key in ('FU','FD','YU','YD','TU','TD'):
            r=smooth(key,np.array(raw[key]))[:,:2]
            if key=='YU':
                # JO has independent chainage. Intersect the track with each JT normal.
                along,_=self.project(r)
                r=np.stack([np.interp(s,along,c) for c in r.T],1)
            offsets.append(((r-p)*u).sum(1))
        self.old=np.stack(offsets,1)
        fu,fd,yu,yd,tu,td=offsets
        kernel=np.hanning(161)
        def fair(x):return np.convolve(x,kernel/kernel.sum(),'same')
        # Nominal 4 m centres are a modelling estimate, not surveyed dimensions.
        # Widen tight intervals into the spare strip on the freight side.
        inner=np.minimum(-4.0,fair(yd))
        outer=np.minimum(inner-4.0,fair(yu))
        goods=np.minimum(outer-4.05,fair(fd))
        pair=np.maximum(4.05,fair(fd-fu))
        target=np.stack([goods-pair,goods,outer,inner,tu,np.maximum(4.02,fair(td))],1)
        # Fair all six offsets with one positive kernel. This rounds the
        # active clearance constraints without reducing a minimum gap.
        target=np.stack([fair(col) for col in target.T],1)
        weight=ramp((s-6400)/165)*ramp((9190-s)/160)
        self.delta=(target-self.old)*weight[:,None]
        use=(s>=6565)&(s<=9030)
        for label,x in [('before',self.old),('after',self.old+self.delta)]:
            gaps=np.diff(x[use],axis=1)
            print(label,'minimum gaps',gaps.min(0).round(3),'maximum',gaps.max(0).round(3),flush=True)
        assert gaps.min()>3.99
        assert np.max(abs(self.delta))<1.6

    def project(self,v):
        n=np.interp(v[:,1]+.65*v[:,0],self.p[:,1]+.65*self.p[:,0],self.s)
        for _ in range(3):
            j=np.clip(np.rint(n).astype(int)-5350,0,len(self.p)-1)
            diff=v-self.p[j]
            n=self.s[j]+diff[:,1]*self.u[j,0]-diff[:,0]*self.u[j,1]
        return n,(diff*self.u[j]).sum(1)

    def move(self,v):
        s,x=self.project(v)
        mask=(s>6400)&(s<9190)&(x>-45)&(x<15)
        s,x=s[mask],x[mask]
        j=s.astype(int)-5350
        t=(s-self.s[j])[:,None]
        def at(a):return a[j]+t*(a[j+1]-a[j])
        old=at(self.old)
        delta=at(self.delta)
        # Rigid across each pair of running rails and sleepers. Blend in the cess.
        shift=delta[:,0]*ramp((x-old[:,0]+7)/5.6)
        for k in range(5):
            f=ramp((x-old[:,k]-1.3)/(old[:,k+1]-old[:,k]-2.6))
            shift+=f*(delta[:,k+1]-delta[:,k])
        shift*=ramp((old[:,-1]+7-x)/5.6)
        v[mask]+=at(self.u)*shift[:,None]

def apply(folder):
    source=np.loadtxt('Local/M453/yokosuka.csv',delimiter=',',skiprows=1)
    current=np.fromfile(folder/files[1],'<f4',offset=16).reshape(-1,8)
    if not np.allclose(current[6500:9200,:2],source[6500:9200,1:3],atol=.001,rtol=0):
        raise ValueError('Expected original JO route. Do not apply spacing twice.')
    c=Corridor()
    pack=folder/files[0]
    _,data,table=read(pack)
    for row in table:
        for i in range(62,94):
            count=int(row[i+1]-row[i])*3
            if not count:continue
            a=np.memmap(pack,'<f4','r+',offset=data.offset+48*int(row[i]),shape=(count,4))
            xy=a[:,[0,2]].copy()
            c.move(xy)
            a[:,[0,2]]=xy
            del a
    path=folder/files[1]
    a=np.memmap(path,'<f4','r+',offset=16).reshape(-1,8)
    q=a[:,:2].astype(float)
    original=q.copy()
    c.move(q)
    use=np.any(q!=original,axis=1)
    # Derive heading from the displacement gradient to retain the original
    # double-precision route tangent where no lateral change was made.
    shift=q-original
    # Differentiate a filtered displacement to reject float32 position noise.
    window=np.hanning(17)
    shift=np.stack([np.convolve(x,window/window.sum(),'same') for x in shift.T],1)
    d=a[:,2:4].astype(float)+np.gradient(shift,axis=0)
    d/=np.linalg.norm(d,axis=1)[:,None]
    a[use,:2]=q[use]
    a[use,2:4]=d[use]
    a[use,7]=np.gradient(np.unwrap(np.arctan2(d[:,0],d[:,1])))[use]
    assert np.max(abs(a[6450:9240,7]))<.002
    a.flush()
    buf=bytearray((folder/files[2]).read_bytes())
    off=0
    for _ in range(2):
        n=struct.unpack_from('<I',buf,off)[0]
        r=np.frombuffer(buf,'<f4',n*3,off+4).reshape(n,3)
        xy=r[:,[0,2]].copy()
        c.move(xy)
        r[:,[0,2]]=xy
        off+=4+12*n
    assert off==len(buf)
    (folder/files[2]).write_bytes(buf)

if __name__=='__main__':
    stage.mkdir(exist_ok=True,parents=True)
    for f in files:shutil.copyfile(res/f,stage/f)
    apply(stage)
