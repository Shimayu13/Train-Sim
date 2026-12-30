"""Compare staged A4b against the installed A4 and check shared route boundaries."""
from m46_apply import read,res,root
import numpy as np
import sys
piers='--piers' in sys.argv
stage=root.with_name('A4c' if piers else 'A4b')
lo,hi=(54,65) if piers else (53,95)
name='Yokohama.m3pack'
route,data,table=read(res/name)
updated,new,idx=read(stage/name)
assert route==updated
for k in (0,1):
    for a,b in ((0,lo),(hi,180)):
        assert np.array_equal(data[table[k,a]:table[k,b]],new[idx[k,a]:idx[k,b]])
    for i in range(lo,hi):
        def rails(buf,t):
            faces=buf[t[k,i]:t[k,i+1]].view('<u4').reshape(-1,3,4)
            return faces[np.isin(faces[:,0,3]>>24,[15,16,17,21])]
        assert np.array_equal(rails(data,table),rails(new,idx)),(k,i)
faces=new[idx[0,54]:idx[0,94]].view('<u4').reshape(-1,3,4)
tags=faces[:,:,3]
for code in (23,24,38,39,40):
    count=np.count_nonzero((tags[:,0]>>24==code)&np.any(tags!=tags[:,0:1],axis=1))
    assert count>0
    print('Wall',code,count)
print('Delta bytes',new.nbytes-data.nbytes)
# National Route 1 now crosses over the tracks. Test the deck instead
# of the removed bearing seats of the old road trench.
from m46_roads_check import clearance
clearance(stage)
