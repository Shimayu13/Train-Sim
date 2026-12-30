"""Run before installing the Higashi-Totsuka stage."""
from m46_apply import read,res,root
import numpy as np

stage=root.with_name('A5')
name='Yokohama.m3pack'
route,data,table=read(res/name)
updated,new,idx=read(stage/name)
assert route==updated
for k in (0,1):
    for a,b in ((0,92),(99,180)):
        assert np.array_equal(data[table[k,a]:table[k,b]],new[idx[k,a]:idx[k,b]])
    def part(buf,t):
        return buf[t[k,92]:t[k,99]].view('<u4').reshape(-1,3,4)
    old=part(data,table)
    changed=part(new,idx)
    assert np.isfinite(changed.view('<f4')[:,:,:3]).all()
    if k==0:
        assert np.count_nonzero(changed[:,0,3]==0xc65240)>1200
    else:
        # The four passenger tracks and their contact wires must be unchanged.
        def passenger(faces):
            v=faces.view('<f4')[:,:,:3]
            y=v[:,:,2].mean(1)
            boundary=np.interp(y,[8230,8330,8430,8530,8630,8730,8830,8930],
                                [2321,2332,2331,2328,2325,2322,2317,2312])
            return faces[(v[:,:,0].mean(1)>boundary)&np.isin(faces[:,0,3]>>24,[15,16,21])]
        from collections import Counter
        def counts(faces):
            return Counter(passenger(faces).reshape(-1,12).view('V48').ravel().tolist())
        assert counts(old)==counts(changed)
print('A5 delta bytes',new.nbytes-data.nbytes)
