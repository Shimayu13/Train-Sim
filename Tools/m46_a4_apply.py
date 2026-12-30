"""Stage section geometry without re-exporting neighbouring revisions."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from collections import Counter
import numpy as np
from m46_apply import res,root,read,struct
from m453_extension import down_roads,cache,bridges
from m453_quality import audit

roads='--crossings' in sys.argv
station='--station' in sys.argv
lo,hi=(92,99) if station else (53,95)
piers='--piers' in sys.argv
detail='--detail' in sys.argv
stage=root.with_name('Roads' if roads else 'A5' if station else 'A4c' if piers else 'A4b' if detail else 'A4')
name='Yokohama.m3pack'
route,data,table=read(res/name)
t=np.loadtxt(cache/'tokaido.csv',delimiter=',',skiprows=1)
axis=t[:,2]+.65*t[:,1]
if roads:
    from m46_spacing import Corridor
    corridor=Corridor()
def grouped(mode,channel):
    a=np.fromfile(stage/f'{mode}{channel}.bin','V48')
    if channel==0 and not (station or detail or piers):
        y=np.loadtxt(cache/'yokosuka.csv',delimiter=',',skiprows=1)
        extra=bridges(t,y,roads or mode=='new',not roads or mode=='new').reshape(-1,12).view('V48').ravel()
        a=np.concatenate([a,extra])
    v=a.view('<f4').reshape(-1,3,4)
    north=(v[:,:,2]+.65*v[:,:,0]).mean(axis=1)
    bins=(np.interp(north,axis,t[:,0])//100).astype(int)
    if roads:
        # The original bin table predates the final spacing transform.
        for i in range(62,94):
            m=bins==i
            points=v[m,:,:3].copy()
            xy=points[:,:,[0,2]].reshape(-1,2).copy()
            corridor.move(xy)
            points[:,:,[0,2]]=xy.reshape(-1,3,2)
            v[m,:,:3]=points
    select=(bins>=lo)&(bins<hi)
    a,bins=a[select],bins[select]
    return np.split(a[np.argsort(bins)],np.bincount(bins,minlength=180).cumsum()[:-1])

with (stage/name).open('wb') as out:
    out.write(bytes(16)+route)
    bounds=[]
    n=0
    for k in range(2):
        old,new=grouped('old',k),grouped('new',k)
        for i in range(180):
            bounds.append(n)
            raw=data[table[k,i]:table[k,i+1]]
            if lo<=i<hi:
                before,after=Counter(old[i].tolist()),Counter(new[i].tolist())
                remove,extra=before-after,after-before
                keep=np.ones(len(raw),bool)
                for j,face in enumerate(raw.tolist()):
                    if remove[face]:
                        keep[j]=False
                        remove[face]-=1
                assert remove.total()==0,(k,i,remove.total())
                raw=raw[keep]
                out.write(b''.join(extra.elements()))
                n+=3*extra.total()
            raw.tofile(out)
            n+=3*len(raw)
        bounds.append(n)
    np.array(bounds,'<u4').tofile(out)
    out.seek(0)
    out.write(struct.pack('<4sIII',b'M3A4',len(route)//32,bounds[180],n-bounds[180]))
if not (roads or station or detail or piers):down_roads(stage)
(stage/'YokohamaUp.bin').write_bytes((res/'YokohamaUp.bin').read_bytes())
assert read(stage/name)[0]==route
audit(stage)
