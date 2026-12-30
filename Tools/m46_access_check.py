"""Check the ten bottom landings and both Route 1 tie-ins in a rendered pack."""
from pathlib import Path
import numpy as np
from m46_apply import read,res
from m46_access import paths,ground

def inspect(folder):
    _,data,table=read(folder/'Yokohama.m3pack')
    def heights(q,m,channel,code):
        row=table[channel]
        i=m//100
        raw=data[row[i-3]:row[i+4]].view('<u4').reshape(-1,3,4)
        color=raw[:,0,3]
        v=raw[(color>>24==code) if code<256 else (color==code)].view('<f4')[:,:,:3]
        p=v[:,:,[0,2]]-q
        b=np.roll(p,-1,axis=1)
        d=p[:,:,0]*b[:,:,1]-p[:,:,1]*b[:,:,0]
        k=((d.min(1)>=0)|(d.max(1)<=0))&(abs(d.sum(1))>1e-7)
        return (v[k,:,1]*np.roll(d[k],-1,axis=1)).sum(1)/d[k].sum(1)
    for m,ends in paths.items():
        for approach,z in zip(ends,ground[m]):
            q=approach[-1]
            terrain=max(heights(q,m,1,2))
            steps=heights(q,m,0,{5704:0x709b52,6529:0xc4c6bc}.get(m,0x626971))
            assert np.min(abs(steps-z-.12))<.01 and min(steps)<terrain
            print(m,q,round(max(steps)-terrain,3))
            assert 0<=max(steps)-terrain<.20
    for q in [[496.55,6636.1],[1012.85,6718.3]]:
        road=heights(q,6807,0,0x1d666868)
        print(q,road)
        # Two wearing surfaces and the underside of the approach.
        assert len(road)>=3 and np.diff(np.sort(road)[-2:])[0]<.05
        assert max(road)>max(heights(q,m=6807,channel=1,code=2))

if __name__=='__main__':
    folder=Path('Local/M46/Access')
    inspect(folder if (folder/'Yokohama.m3pack').exists() else res)
