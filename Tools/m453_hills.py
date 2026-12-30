"""Section C. All train paths in the same reference frame as A and B."""
from m453_sources import cache,load,xy,arc,interp,origin,scale,tile,np,json,ET
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d,median_filter
from scipy.interpolate import RegularGridInterpolator
n,w=load()
out=cache/'C'
out.mkdir(exist_ok=True)
tracks={}
tunnels={}
for k,name,ways,end in [('T','tokaido',[162054326,136038442,136068699],14570),
                        ('Y','yokosuka',[136035901,136038431,136038434],14710)]:
    a=np.loadtxt(cache/(name+'.csv'),delimiter=',',skiprows=1)[9250:end+51]
    u=a[:,[1,2,5]]
    tracks[k+'U']=u
    parts=[]
    for way in ways:
        p=xy([n[i] for i in w[str(way)][0]])[::-1]
        parts.append(interp(np.arange(0,arc(p)[-1],.5),arc(p),p))
    pts=np.vstack(parts)
    i=cKDTree(pts).query(u[:,:2])[1]
    dx=a[:,3:5][:,::-1]*[1,-1]
    off=gaussian_filter1d(((pts[i]-u[:,:2])*dx).sum(1),20)
    r=np.c_[u[:,:2]+dx*np.maximum(off,3.6)[:,None],u[:,2]]
    prev=np.loadtxt(cache/(k+'D.csv'),delimiter=',')[:,1:]
    idx=cKDTree(prev[:,:2]).query(u[:501,:2])[1]
    t=np.clip((np.arange(501)-410)/90,0,1)[:,None]
    station=np.arange(501)+idx[0]
    if k=='Y':station=np.arange(501)+int(np.median(idx-np.arange(501)))
    r[:501]=prev[np.minimum(station,len(prev)-1)]*(1-t)+r[:501]*t
    if k=='Y':
        gap=cKDTree(tracks['TU'][:,:2]).query(u[:,:2])[0]
        bound=np.maximum(3.52,gap-3.55)
        delta=np.maximum(0,((r[:,:2]-u[:,:2])*dx).sum(1)-bound)
        r[:,:2]-=dx*delta[:,None]
    tracks[k+'D']=r
    tunnels[k]=[int(v-9200) for v in json.loads((cache/'alignment.json').read_text())[name]['tunnels'][-1]]
for k in ('FU','FD'):
    v=np.loadtxt(cache/(k+'.csv'),delimiter=',')[:,1:]
    start=cKDTree(v[:,:2]).query(tracks['YU'][0,:2])[1]
    p=xy([n[i] for i in w[str(1426442489 if k=='FU' else 1426442488)][0]])
    if k=='FD':p=p[::-1]
    q=interp(np.arange(arc(p)[-1]),arc(p),p)
    i=cKDTree(q).query(v[-1,:2])[1]
    q=q[i+1:]
    q+=(v[-1,:2]-p[0] if i==0 else v[-1,:2]-interp([i],arc(p),p)[0])*np.clip(1-np.arange(len(q))/150,0,1)[:,None]
    j=cKDTree(tracks['YU'][:,:2]).query(q)[1]
    tracks[k]=np.vstack([v[start:],np.c_[q,tracks['YU'][j,2]]])
    if k=='FD':
        ref=tracks['YU']
        j=cKDTree(ref[:,:2]).query(tracks[k][:,:2])[1]
        diff=tracks[k][:,:2]-ref[j,:2]
        tracks[k][:,:2]+=diff*np.maximum(0,4/np.linalg.norm(diff,axis=1)-1)[:,None]
r=tracks['FD']
v=tracks['FU']
idx=cKDTree(r[:,:2]).query(v[:,:2])[1]
d=np.gradient(r[:,:2],axis=0)[idx]
left=np.c_[-d[:,1],d[:,0]]
left/=np.linalg.norm(left,axis=1)[:,None]
v[:,:2]+=left*np.maximum(0,4-((v[:,:2]-r[idx,:2])*left).sum(1))[:,None]
for key,p in tracks.items():
    print(key,len(p),np.diff(arc(p)).min(),np.diff(arc(p)).max())
    for k,r in tracks.items():
        if k<key:
            d=cKDTree(r).query(p)[0]
            assert min(d)>3.4,(key,k,min(d),d.argmin())
    assert np.all(np.diff(arc(p))>.8)
    np.savetxt(out/(key+'.csv'),np.c_[arc(p),p],delimiter=',',fmt='%.6f',header='local_m,east_m,north_m,relative_z_m')
# Sample DEM, retaining the terrain over each bore. Portals use separate rock caps.
x=np.arange(2080,6721,5)
y=np.arange(7950,10811,5)
grid=np.stack(np.meshgrid(x,y),axis=-1)
flat=grid.reshape(-1,2)
lon,lat=((flat/scale+origin)*np.pi/180).T
tx=((lon/np.pi+1)*2097152).astype(int)
ty=((1-np.arcsinh(np.tan(lat))/np.pi)*2097152).astype(int)
z=np.full(len(flat),np.nan)
for i,j in set(zip(tx//256,ty//256)):
    if (cache/f'{i}-{j}.txt').exists():
        mask=(tx//256==i)&(ty//256==j)
        z[mask]=tile(i,j)[ty[mask]%256,tx[mask]%256]-10.32
valid=np.isfinite(z)
z[~valid]=z[valid][cKDTree(flat[valid]).query(flat[~valid])[1]]
z=median_filter(z.reshape(grid.shape[:2]),3).ravel()
near=np.full(len(z),999.)
base=z.copy()
for k,r in tracks.items():
    tree=cKDTree(r[:,:2])
    idx=tree.query(flat,distance_upper_bound=320)[1]
    mask=idx<len(r)
    j=idx[mask]
    d=np.linalg.norm(flat[mask]-r[j,:2],axis=1)
    select=np.where(mask)[0][d<near[mask]]
    near[select]=d[d<near[mask]]
    base[select]=r[idx[select],2]-1
dem=z.copy()
z=base+(z-base)*np.clip((near-8)/20,0,1)
for k,(lo,hi) in tunnels.items():
    for suffix in 'UD':
        r=tracks[k+suffix][lo+6:hi-6]
        d,i=cKDTree(r[:,:2]).query(flat,distance_upper_bound=45)
        direction=np.gradient(r[:,:2],axis=0)
        inside=d<45
        for end,sign in [(0,1),(len(r)-1,-1)]:
            at=i==end
            inside[at]=((flat[at]-r[end,:2])@direction[end])*sign>=-6
        m=inside
        cover=r[i[m],2]+9-np.maximum(0,d[m]-7)*.9
        z[m]=np.maximum(z[m],np.maximum(cover,dem[m]))
grid=np.dstack([grid,z.reshape(len(y),len(x))])
height=RegularGridInterpolator((y,x),grid[:,:,2])
scene=dict(tracks={k:v.round(4).tolist() for k,v in tracks.items()},tunnels=tunnels,
           credit='© OpenStreetMap contributors ODbL / 国土地理院 DEM5A 加工',building=[],street=[],river=[],trees=[])
omit=np.zeros(len(z),bool)
for k,(lo,hi) in tunnels.items():
    for suffix in 'UD':
        r=tracks[k+suffix]
        for end in (lo,hi):
            d,j=cKDTree(r[end-15:end+16,:2]).query(flat,distance_upper_bound=9)
            omit|=(d<9)&(abs(j-15)<7)
np.savez_compressed(out/'ground.npz',grid=grid.astype('f'),omit=omit.reshape(len(y),len(x)))
seen=set()
rail=cKDTree(np.vstack(list(tracks.values()))[:,:2])
for file in sorted(cache.glob('b*.osm')):
    for way in ET.parse(file).iter('way'):
        key=way.get('id')
        if key in seen:continue
        seen.add(key)
        t={v.get('k'):v.get('v') for v in way.iter('tag')}
        if 'building' not in t and 'highway' not in t:continue
        p=xy([n[v.get('ref')] for v in way.iter('nd')])
        if len(p)<2 or (p.min(0)<[x[0],y[0]]).any() or (p.max(0)>[x[-1],y[-1]]).any():continue
        d=rail.query(p)[0]
        if min(d)>245 or min(d)<8:continue
        h=height(p[:,::-1])
        if 'building' in t and len(p)>3 and np.allclose(p[0],p[-1]):
            if rail.query(p.mean(0))[0]<np.ptp(p,axis=0).max()/2+6:continue
            lev=t.get('building:levels','')
            scene['building'].append([p[:-1].round(2).tolist(),float(h.min()-.4),float(h.max()+(int(lev)*3 if lev.isdigit() else 7))])
        elif t.get('highway') in ('residential','primary','secondary','tertiary','service'):
            for a,b in zip(np.c_[p,h+.17],np.c_[p,h+.17][1:]):
                if rail.query((a[:2]+b[:2])/2)[0]>9 and np.linalg.norm(a-b)<55:
                    scene['street'].append([[a.tolist(),b.tolist()],4])
rng=np.random.default_rng(4533)
idx=(near>17)&(near<220)&(z>18)&(rng.random(len(z))<.28)
points=grid.reshape(-1,3)[idx]
avoid=np.vstack([p for p,_,_ in scene['building']]+[np.array(p)[:,:2] for p,_ in scene['street']])
scene['trees']=points[cKDTree(avoid).query(points[:,:2])[0]>10].round(2).tolist()
print('buildings/trees',len(scene['building']),len(scene['trees']))
(out/'scene.json').write_text(json.dumps(scene))
