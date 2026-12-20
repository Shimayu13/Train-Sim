"""Scenic overhead line layout in model metres. Span and stagger are estimates."""
import numpy as np
from m3_alignment import active, ends, yard, negishi, up

def limit(r):
    return ends.get(r,1320 if r in negishi else 5680)

def supports(line,offsets,profile,lift,corrected=True):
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
    if corrected:
        # Break long spans around the diverging pair and station roof. Keep
        # the original alternating contact stagger on either side of each group.
        for start,stop,anchors in [(1112,1190,[1132,1150,1164]),
                                   (1858,1934,[1872,1896,1920]),
                                   (5294,5380,[5324,5348,5364])]:
            if start==5294 and (start not in spans or stop not in spans): continue
            i,j=spans.index(start),spans.index(stop)
            run=[start,*anchors,stop]
            for a,b in zip(run,run[1:]):
                assert 12<=b-a<=50 and acceptable(a,b),(a,b)
            spans[i+1:j]=anchors
    print('MASTS',spans)
    return spans

def contact(index,r,s):
    if s==limit(r): return 0.
    return .14 if index%2 else -.14
