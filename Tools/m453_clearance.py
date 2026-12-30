"""Reject footprints spanning a running line even if all corners are clear."""
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
root=Path('Local/M453/D')
data=json.loads((root/'city.json').read_text())
rail=np.vstack(list(data['tracks'].values()))
tree=cKDTree(rail[:,:2])
skip=[]
for ident,level,faces in data['buildings']:
    p=np.vstack(faces)
    c=p[:,:2].mean(0)
    if tree.query(c)[0]>np.ptp(p[:,:2],axis=0).max()*1.5+6:continue
    for face in faces:
        q=np.asarray(face)
        diff=np.roll(q,-1,axis=0)-q
        lens=np.linalg.norm(diff[:,:2],axis=1)
        if max(lens)<2:continue
        pts=np.concatenate([a+np.arange(0,1,1/L)[:,None]*b for a,b,L in zip(q,diff,lens) if L>1])
        distance,i=tree.query(pts[:,:2])
        if np.any((distance<3.4)&(rail[i,2]+6>p[:,2].min())):
            skip.append(ident)
            break
print('excluded',len(skip))
for level in (1,2):print(level,sum(l==level and i not in skip for i,l,_ in data['buildings']))
(root/'excluded.json').write_text(json.dumps(skip))
