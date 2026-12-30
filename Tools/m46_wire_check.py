"""Stage the JO cab profile without moving station markers or changing plan geometry."""
import numpy as np
from m46_apply import read,res,root
from m3_alignment import alignment,up,JO_HEIGHT

stage=root.with_name('Wire')
line,profile=np.frombuffer(read(res/'Ofuna.m3pack')[0],'<f4').reshape(2,-1,4)
offsets,lift,_=alignment(line[:,:2])
target=line[:,:2]+line[:,[3,2]]*[1,-1]*offsets[up][:,None]
for name in ('YokosukaUp.bin','YokohamaUp.bin'):
    src=(res/name).read_bytes()
    rows=np.frombuffer(src,'<f4',offset=16).reshape(-1,8).copy()
    idx=np.arange(1430,2560)
    k=idx.copy()
    for _ in range(4):
        vel=(target[k+1]-target[k-1])/2
        ds=((rows[idx,:2]-target[k])*vel).sum(1)/(vel*vel).sum(1)
        d=k+ds
        k+=np.rint(ds).astype(int)
    assert np.all(np.diff(d)>0)
    h=np.interp(d,np.arange(len(lift)),profile[:,0]+lift)
    old=np.interp(d,np.arange(len(lift)),profile[:,0]+lift*10/JO_HEIGHT)
    error=min(max(abs(rows[idx,4]-z)) for z in (old,h))
    assert error<.02,(name,error)
    rows[idx,4]=h
    rows[idx[1:-1],5]=np.gradient(h)[1:-1]/np.linalg.norm(np.gradient(rows[idx,:2],axis=0)[1:-1],axis=1)
    assert max(abs(rows[idx,5]))<.06
    (stage/name).write_bytes(src[:16]+rows.tobytes())
    print(name,max(old-h),max(abs(rows[idx,5])))

for name in ('Ofuna.m3pack','Yokohama.m3pack'):
    route,mesh,bins=read(stage/name)
    assert route==read(res/name)[0]
    tags=mesh[bins[0,0]:bins[0,54]].view('<u4').reshape(-1,3,4)[:,0,3]
    for rgb in (0x766e63,0x89999c,0x526c76,0x697575):
        count=np.count_nonzero(tags==(19<<24|rgb))
        print(name,hex(rgb),count)
        assert (count==0)==(rgb==0x697575)
