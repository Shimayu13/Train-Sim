"""Replay surveyed A4 road additions after final spacing. Input © OSM contributors."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from m46_apply import read
from m46_buildings import stage_pack

plan=Path(__file__).with_suffix('.json')
name='Yokohama.m3pack'

def geometry(paths):
    faces=[]
    def strip(a,b,color):
        for i in range(len(a)-1):
            faces.append(([a[i],b[i],b[i+1],a[i+1]],color))
    def post(p,w,h,color):
        base=p+np.array([[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0]])*w/2
        top=base+[0,0,h]
        faces.append((top,color))
        for i in range(4):faces.append(([base[i-1],base[i],top[i],top[i-1]],color))
    for key,sign,path,poles in paths:
        a=np.array(path)
        r=a[:,:3]
        v=np.gradient(r[:,:2],axis=0)[:,::-1]*[-1,1]
        v=np.c_[v/np.linalg.norm(v,axis=1)[:,None],np.zeros(len(v))]
        w=a[:,3]
        def edge(x,z):return r+v*np.asarray(x).reshape(-1,1)+[0,0,z]
        outer=a[:,5]
        strip(edge(-outer if sign>0 else -w,0),edge(w if sign>0 else outer,0),0x1d53575a)
        for side,wside in ((-sign,outer),(sign,w)):
            strip(edge(side*wside,0),edge(side*wside,-.86),0x1e595854)
            strip(edge(side*(wside-.24),.018),edge(side*(wside-.14),.018),0x1edddcd2)
        if w.mean()>2.4:
            for i in range(1,len(r)-2,4):
                strip(edge(-.06,.02)[i:i+3],edge(.06,.02)[i:i+3],0x1ee3e0cf)
        # Raised footway on the land side; a narrow maintenance margin at the railway.
        for side,width,wside in ((-sign,a[:,6],outer),(sign,a[:,4],w)):
            def curb(d,z):return edge(side*(wside+d),z)
            strip(curb(0,0),curb(0,.13),0x1eb7b6ac)
            strip(curb(0,.13),curb(.13,.13),0x1ececbbf)
            strip(curb(.13,.115),curb(width,.115),0x1e908f89)
            strip(curb(width,.115),curb(width,-.86),0x1e777571)
        if len(r)<7:continue
        rail=sign*(w+.32)
        for x,y in ((.48,.58),(.58,.67),(.67,.78)):
            strip(edge(rail+(.045 if x==.58 else 0),x),edge(rail+(.045 if y==.58 else 0),y),
                  0x1ebdc1bb if x!=.58 else 0x1e939b97)
        for q in edge(rail,.08)[::2]:post(q,.085,.68,0x1ea9afa9)
        last=None
        for i in poles:
            q=edge(-sign*(outer+.36),-.14)[i]
            post(q,.19,7.75,0x1e878681)
            for d in (-.5,0,.5):post(q+v[i]*d+[0,0,7.41],.09,.23,0x1ec3c4b8)
            strip(np.array([q-v[i]*.67,q+v[i]*.67])+[0,0,7.32],
                  np.array([q-v[i]*.67,q+v[i]*.67])+[0,0,7.43],0x1e505351)
            if last is not None and i-last==16:
                t=np.linspace(0,1,9)[:,None]
                for d in (-.5,0,.5):
                    ends=(edge(-sign*(outer+.36)+d,7.49))[[last,i]]
                    wire=ends[0]+t*(ends[1]-ends[0])-t*(1-t)*[0,0,1.6]
                    strip(wire,wire+[0,0,.027],0x1e303537)
            last=i
    out=np.empty((len(faces),2,3,4),'<u4')
    out.view('f')[:,:,:,:3]=np.array([v for v,c in faces])[:,[[0,1,2],[0,2,3]]][:,:,:,[0,2,1]]
    out[:,:,:,3]=np.array([c for v,c in faces])[:,None,None]
    assert np.isfinite(out.view('f')[:,:,:,:3]).all()
    return out.reshape(-1,3,4)

def apply(folder):
    paths,cuts=json.loads(plan.read_text())
    with TemporaryDirectory(dir=folder) as temp:
        stage=Path(temp)
        stage_pack(geometry(paths),stage,source_dir=folder)
        _,raw,idx=read(stage/name)
        start,end=idx[1,52],idx[1,97]
        mesh=np.memmap(stage/name,'<u4','r+',offset=raw.offset+48*int(start),shape=(int(end-start),3,4))
        terrain=mesh[:,0,3]>>24==2
        v=mesh[terrain].view('f')
        # Update every copy of each shared vertex, including across bin boundaries.
        points,rev=np.unique(v[:,:,[0,2]].reshape(-1,2),axis=0,return_inverse=True)
        cut={(x,y):dz for x,y,dz in cuts}
        delta=np.array([cut.get(tuple(q),0) for q in points])
        assert np.count_nonzero(delta)==len(cut)
        v[:,:,1]-=delta[rev].reshape(v.shape[:2])
        mesh[terrain]=v.view('<u4')
        mesh.flush()
        (stage/name).replace(folder/name)

if __name__=='__main__':
    import sys
    apply(Path(sys.argv[1]))
