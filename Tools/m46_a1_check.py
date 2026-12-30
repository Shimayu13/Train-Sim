"""A1: sample the delivered rear platform and roof surfaces, not only generator inputs."""
from pathlib import Path
import csv
import numpy as np
from m3_alignment import alignment,roads,negishi,platform_gap
from m3_survey import sample,n
from m46_ofuna import FLIGHTS,SOUTH
from m46_apply import read,res,root

line=np.array([sample(i)[:2] for i in range(-50,n-50)])
q,_,_=alignment(line)
_,mesh,bins=read(res/'Yokohama.m3pack')
tri=np.concatenate([mesh[a:b] for a,b in bins[:,:2]]).view('<f4').reshape(-1,3,4)
p=sample(-50)
delta=tri[:,:,[0,2]]-p[:2]
s=delta@p[2:]-50
x=delta@[p[3],-p[2]]
y=tri[:,:,1]-sample(-50,True)[0]
def horizontal(h):
    mask=np.max(abs(y-h),axis=1)<.02
    return np.stack([s[mask].min(1),s[mask].max(1),x[mask].min(1),x[mask].max(1)],1)
deck=horizontal(1.09)
roof=horizontal(4.87)
bridge=horizontal(7.50)
def covers(bounds,t,u):
    a,b,c,d=bounds.T
    return np.any((a<=t+.005)&(b>=t-.005)&(c<=u)&(d>=u))
root.mkdir(parents=True,exist_ok=True)
with (root/'rear.csv').open('w') as f:
    writer=csv.writer(f)
    writer.writerow(['island','m','width','stair_opening'])
    for k,flights in enumerate(FLIGHTS):
        left,right=[q[r][10] for r in (roads+negishi)[2*k:2*k+2]]
        center=(left+right)/2
        width=right-left-2*platform_gap
        assert covers(bridge,-210,center) and covers(bridge,-87,center),k
        for t in sorted(set(range(-315,-40,5))|{(a+b)/2 for a,b in (*flights,*SOUTH)}):
            opening=SOUTH[1][0]<t<SOUTH[0][0] or flights[1][0]<t<flights[0][0]
            for sign in (-1,1):
                u=center+sign*(width/2-.55)
                assert covers(deck,t,u) and covers(roof,t,u),(k,t,u)
            assert covers(roof,t,center)!=opening,(k,t,opening)
            writer.writerow([k+1,t,round(width,3),opening])
print('A1: 5 islands, 295 sections checked')
