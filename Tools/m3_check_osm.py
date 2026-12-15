"""Compare the built M3A4 centreline and lateral profiles with the bundled OSM extract."""
import numpy as np
from m3_alignment import alignment, freight, roads, negishi, up, ends, totsuka_crossings
from m3_osm import survey
from m3_survey import sample,n

line=np.array([sample(i)[:2] for i in range(-50,n-50)])
osm=survey(line)
q,h,_=alignment(line)
assert np.allclose(np.linalg.norm(np.diff(line,axis=0),axis=1),1,atol=.002)
d=np.arange(n)-50
def report(label,error,mask):
    values=abs(error[mask])
    print(label,'absolute residual m (median, p95, max)',np.percentile(values,[50,95,100]).round(2))
report('main',osm['main'],(d>=0)&(d<=5350))
for key,r in zip(['west','east','down','yu','yd','n9','n10'],[*freight,roads[2],up,roads[7],*negishi]):
    report(key,q[r]-(osm[key]-osm['main']),(d>=0)&(d<(1320 if r in negishi else 5351)))
    limit=1320 if r in negishi else 5350
    assert np.max(abs(np.diff(q[r][:50+limit])))<(.95 if r in negishi else .3)
for k,a,b in [(382829619,26,94),(217548318,142,194),(136015848,322,378),(136017852,322,378),
              (136014432,140,184),(136014433,140,184),(1370477631,4976,5024),
              (1370477629,4580,4888),(1370477630,4772,4826)]:
    x,y=sorted((osm[k][0],osm[k][-1]))
    print(k,'OSM',x,y,'model',a,b)
    assert max(abs(a-x),abs(b-y))<=4
for k,r in [(396750664,roads[0]),(396750663,roads[3]),(136014445,roads[5]),(136014447,roads[6])]:
    assert abs(max(osm[k])-ends[r])<=4
for pair,(_,_,a,b) in zip([(254608628,254608629),(254608631,254608632)],totsuka_crossings):
    for k in pair:
        assert max(abs(np.sort(osm[k])-[a,(a+b)//2,b]))<=2

# Compare adjacent four-metre chords of the actual horizontal paths, including
# the normal rotation on curves. Branching switch blades are separate meshes.
from m3_alignment import yard
for r,offset in q.items():
    start,end=(4580,4888) if r==yard else (0,ends.get(r,1320 if r in negishi else 5350))
    axis=np.gradient(line,axis=0)
    path=(line+axis[:,::-1]*[1,-1]*offset[:,None])[start+50:end+51]
    chords=path[4:]-path[:-4]
    heading=np.unwrap(np.arctan2(chords[:,0],chords[:,1]))
    change=np.abs(np.degrees(heading[4:]-heading[:-4]))
    peak=start+4+np.argmax(change)
    print('heading',r,peak,round(float(change.max()),3))
    assert change.max()<1.3,(r,peak,change.max())
