"""Scenic overhead line layout in model metres. Span and stagger are estimates."""
import numpy as np
from m3_alignment import active, ends, yard, negishi, up

def limit(r):
    return ends.get(r,1320 if r in negishi else 5680)

def supports(line,offsets,profile,lift):
    # Keep straight wire spans close to every track, including the departing
    # Negishi pair. Measure in world coordinates to include offset curvature.
    normal=np.gradient(line,axis=0)[:,::-1]*[1,-1]
    paths={}
    for r,x in offsets.items():
        if r==yard: continue
        paths[r]=np.column_stack((line+normal*x[:,None],profile[:,0]+(lift if r==up else 0)))
    def acceptable(s,end):
        for r in active(s):
            if r==yard: continue
            b=min(limit(r),end)
            path=paths[r][s+50:b+51]
            u=np.arange(len(path))[:,None]/(b-s)
            residual=path-path[0]-u*(path[-1]-path[0])
            if np.max(np.sum(residual[:,:2]**2,axis=1))>.32**2 or np.max(abs(residual[:,2]))>.13:
                return False
        return True
    spans=[-40]
    while spans[-1]<5680:
        s=spans[-1]
        for b in range(min(5680,s+50),s,-2):
            if b<5680 and 5680-b<12:continue
            if acceptable(s,b):
                spans.append(b)
                break
        else:raise ValueError(('wire span',s))
    return spans

def contact(index,r,s):
    if s==limit(r): return 0.
    return .14 if index%2 else -.14
