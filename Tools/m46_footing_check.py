"""Check the actual 680 mm pedestal sides against the terrain in the Metal pack."""
from m46_apply import read,res,Path,np
import sys
import shapely as sh
_,data,idx=read((Path(sys.argv[1]) if len(sys.argv)>1 else res)/'Yokohama.m3pack')
def mesh(k,code):
    raw=data[idx[k,90]:idx[k,100]].view('I').reshape(-1,3,4)
    return raw[raw[:,0,3]>>24==code].view('f')[:,:,:3].astype(float)
g=mesh(1,2)
tree=sh.STRtree(sh.polygons(g[:,:,[0,2]]))
a=mesh(0,11)
v=a[np.ptp(a[:,:,1],axis=1)>.7]
length=np.linalg.norm(v[:,:,[0,2]]-np.roll(v[:,:,[0,2]],1,axis=1),axis=2)
v=v[np.abs(length.max(1)-.68)<.001]
base=v[v[:,:,1]==v[:,:,1].min(1)[:,None]]
base=np.unique(base,axis=0)
i,j=tree.query(sh.points(base[:,[0,2]]),predicate='intersects')
d=g[j][:,:,[0,2]]-base[i][:,None,[0,2]]
b=np.roll(d,-1,axis=1)
w=np.roll(d[:,:,0]*b[:,:,1]-d[:,:,1]*b[:,:,0],-1,axis=1)
z=np.full(len(base),-np.inf)
np.maximum.at(z,i,(w*g[j,:,1]).sum(1)/w.sum(1))
gap=base[:,1]-z
print('base corners',len(base),'floating',sum(gap>0),'minimum embedment',-gap.max())
print(base[gap>0][:6])
assert len(base)>=160 and gap.max()<=0
