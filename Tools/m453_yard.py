"""Hodogaya yard. OSM © contributors, ODbL. Preserve all shared nodes."""
from m453_sources import cache,load,xy,np,json,arc,interp
from scipy.spatial import cKDTree
n,w=load()
root=cache/'D'
keys=['159467916','159467914','159467917','159467919','159467912']
main=np.loadtxt(root/'YU.csv',delimiter=',')[:,1:]
tree=cKDTree(main[:,:2])
shared={}
paths={}
for key in keys:
    ids=w[key][0]
    p=xy([n[i] for i in ids])
    d,j=tree.query(p)
    if j[-1]<j[0]:ids=ids[::-1];p=p[::-1];j=j[::-1]
    r=np.c_[p,main[j,2]]
    for i,node in enumerate(ids):
        if node in w['136021019'][0]:r[i]=main[j[i]]
        shared.setdefault(node,[]).append((key,i))
    paths[key]=r
for node,refs in shared.items():
    if len(refs)>1:
        assert all(np.allclose(paths[k][i],paths[refs[0][0]][refs[0][1]]) for k,i in refs)
out=cache/'yard.json'
data={}
for k,r in paths.items():
    s=arc(r)
    t=np.unique(np.r_[s,np.arange(0,s[-1],1.)])
    data['yard'+k]=interp(t,s,r).round(5).tolist()
    print(k,round(s[-1],1),r[0].round(1),r[-1].round(1))
assert np.min(tree.query(paths[keys[0]][:,:2])[0])<.001
data['stops']=[paths[k][i].tolist() for node,refs in shared.items() for k,i in refs
    if len(refs)==1 and i in (0,len(paths[k])-1) and node not in w['136021019'][0]]
assert len(data['stops'])==4
t=cKDTree(np.vstack([v for key,v in data.items() if key!='stops'])[:,:2])
def conflict(v):
    p=np.asarray(v)[:,:2]
    c=p.mean(0)
    if t.query(c)[0]>np.ptp(p,axis=0).max()+5:return False
    candidates=t.query_ball_point(c,np.linalg.norm(np.ptp(p,axis=0))+5)
    return bool(candidates and np.any(np.all((t.data[candidates]>=p.min(0)-3)&(t.data[candidates]<=p.max(0)+3),axis=1)))
data['exclude']=[ident for ident,lod,faces in json.loads((root/'city.json').read_text())['buildings'] if conflict(np.vstack(faces))]
scene=json.loads((cache/'C/scene.json').read_text())
data['omit']=[i for i,(p,lo,hi) in enumerate(scene['building']) if conflict(p)]
data['plant']=[i for i,p in enumerate(scene['trees']) if t.query(p[:2])[0]<6]
print('removed obstructions',len(data['exclude']),len(data['omit']),len(data['plant']))
out.write_text(json.dumps(data))
