"""Section E. © OpenStreetMap contributors, ODbL. Local model coordinates in metres."""
from m453_sources import cache,load,xy,arc,interp,np,json
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
n,w=load()
out=cache/'E'
out.mkdir(exist_ok=True)
city=json.loads((cache/'D/city.json').read_text())
base={k:np.array(v) for k,v in city['tracks'].items()}
ref=base['TU']
tree=cKDTree(ref[:,:2])
def path(k):
    return xy([n[i] for i in w[str(k)][0]])
def chain(keys):
    p=path(keys[0])
    if len(keys)>1 and min(np.linalg.norm(path(keys[1])[[0,-1]]-p[0],axis=1))<.01:p=p[::-1]
    for k in keys[1:]:
        q=path(k)
        if np.linalg.norm(p[-1]-q[-1])<.01:q=q[::-1]
        assert np.linalg.norm(p[-1]-q[0])<.01,k
        p=np.vstack((p,q[1:]))
    if p[-1,1]<p[0,1]:p=p[::-1]
    s=arc(p)
    return interp(np.linspace(0,s[-1],int(s[-1])+2),s,p)
ways={
 'JK4':[222978436,136068930,136068929,136068926,136068924,396758176,396758175,909264172,909264173],
 'JK3':[136068925,136068928,136068931,136068927,366845920,396758177,396758151,909264174,909264175],
 'KK2':[136078464,136473991,136474000,143670053,396758152,396758153,909264176],
 'KK1':[24302118,134663661,136473990,143670051,143670050,396758154,909264177],
 'SO1':[144893297,1588508401,1153435729,1588508400,751402844,396805198,396805197,1588508397],
 'SO2':[145563673,1153435731,1153435732,396805200,396805196,1588508393],
 'SO3':[251513739,396805195,145563678,396805193,396805194,1589524916],
 'SOlink':[1588508398,145563675,1153435730],
 'SOcross':[751402846,1588508399],
 'JT5':[396758165,136021017,396758157],
 'JT8':[396758155,136068701,396758161],
 'JTlink':[749385251]}
routes={}
for name,keys in ways.items():
    p=chain(keys)
    if name.startswith(('JK','KK')):p=p[-830:]
    if name in ('SO1','SO3'):
        # Move both tracks together away from the smoothed Yokosuka alignment.
        u=base['YU']
        t=cKDTree(u[:,:2])
        inner=chain(ways['SO1'])
        d,j=t.query(inner)
        shift=(inner-u[j,:2])/d[:,None]*np.maximum(0,3.85-d)[:,None]
        p+=gaussian_filter1d(shift,8,axis=0)[cKDTree(inner).query(p)[1]]
    if name=='KK1':
        q=routes['KK2'][:,:2]
        d,j=cKDTree(q).query(p)
        p+=gaussian_filter1d((p-q[j])/d[:,None]*np.maximum(0,3.6-d)[:,None],4,axis=0)
    idx=tree.query(p)[1]
    h=gaussian_filter1d(ref[idx,2],10)
    if name.startswith('JK'):
        # Negishi elevated above Keikyu on the Sakuragicho approach.
        h+=np.interp(p[:,1],[12070,12305],[9.6,0])
    if name.startswith('SO'):h+=np.interp(idx,[1600,2580],[0,5.8])
    if name.startswith('JT'):
        for a in [0,-1]:
            end=np.array([base[k][np.linalg.norm(base[k][:,:2]-p[a],axis=1).argmin()] for k in base])
            pt=end[np.linalg.norm(end[:,:2]-p[a],axis=1).argmin()]
            m=min(32,len(p)//2)
            sl=slice(0,m) if a==0 else slice(-1,-m-1,-1)
            t=np.linspace(1,0,m)
            p[sl]+=t[:,None]*(pt[:2]-p[a])
            h[sl]+=t*(pt[2]-h[a])
    r=np.c_[p,h]
    routes[name]=r
    np.savetxt(out/(name+'.csv'),np.c_[arc(r),r],delimiter=',',fmt='%.5f',header='local_m,east_m,north_m,relative_z_m')
    print(name,len(r),r[0].round(1),r[-1].round(1))
allrails={**base,**routes}
for k,v in routes.items():
    for name,b in allrails.items():
        if name==k or (name in routes and name<k):continue
        d=cKDTree(b).query(v)[0]
        if min(d)<3.25:print('near',k,name,round(min(d),2),d.argmin(),sum(d<3.25))
platforms={}
for key,tag,line in [(247826817,'9-10','YU'),(247826818,'7-8','TU'),(247826819,'5-6','TD'),(247826820,'3-4','JK4'),(247827933,'KK2','KK2'),(247827934,'KK1','KK1'),(1588508403,'S1','SO1'),(1588508405,'S12','SO1'),(1588508404,'S23','SO2'),(1588508402,'S3','SO3')]:
    p=path(key)
    r=allrails[line]
    # Intersect surveyed island polygon with successive track normals.
    idx=cKDTree(r[:,:2]).query(p)[1]
    dr=np.gradient(r[:,:2],axis=0)
    grid=[]
    for j in range(idx.min(),idx.max()+1):
        delta=p-r[j,:2]
        a=delta@dr[j]
        cuts=np.where((a[:-1]>0)!=(a[1:]>0))[0]
        if len(cuts)<2:continue
        v=p[cuts]+(p[cuts+1]-p[cuts])*(a[cuts]/(a[cuts]-a[cuts+1]))[:,None]
        order=np.argsort(v@[dr[j,1],-dr[j,0]])
        grid.append(np.c_[v[order[[0,-1]]],[r[j,2]]*2])
    g=np.array(grid)
    print(tag,len(g),np.percentile(np.linalg.norm(g[:,1]-g[:,0],axis=1),[5,95]).round(1))
    bounds={'9-10':('YU','YD'),'7-8':('JT8','TU'),'5-6':('TD','JT5'),
            '3-4':('JK4','JK3'),'KK2':('KK2','KK1'),'KK1':('KK1',None),
            'S1':('SO1',None),'S12':('SO2','SO1'),'S23':('SO3','SO2'),'S3':(None,'SO3')}
    for side,k in enumerate(bounds[tag]):
        if not k:continue
        q=allrails[k]
        normal=np.gradient(q[:,:2],axis=0)[:,::-1]*[1,-1]
        normal/=np.linalg.norm(normal,axis=1)[:,None]
        dist,ii=cKDTree(q[:,:2]).query(g[:,side,:2])
        v=q[ii,:2]+normal[ii]*(1-2*side)*1.66
        if tag in ('S1','S3'):
            g[:,1-side,:2]+=v-g[:,side,:2]
        g[:,side,:2]=v
    g[:,:,:2]=gaussian_filter1d(g[:,:,:2],1.4,axis=0)
    platforms[tag]=g.round(4).tolist()
# Clear intervening PLATEAU buildings, and lower only ground intruding into the formation.
for k in ['SO1','SO3','KK1','KK2','JK3','JK4']:
    for name,b in allrails.items():
        if k==name or (k.startswith('SO') and name in ('SO2','SOlink','SOcross')):continue
        assert min(cKDTree(b).query(routes[k])[0])>3.3,(k,name)
rails=np.vstack(list(allrails.values()))
rail=cKDTree(rails[:,:2])
exclude=[]
for ident,lod,faces in city['buildings']:
    p=np.vstack(faces)
    if p[:,1].max()<11000:continue
    v=p[:,:2]
    if rail.query(v.mean(0))[0]>np.ptp(v,axis=0).max()+9:continue
    # A box may span the entire station even when all its corners are outside.
    low=v.min(0)-2.5
    high=v.max(0)+2.5
    m=((rails[:,:2]>=low)&(rails[:,:2]<=high)).all(1)
    if m.any() and p[:,2].min()<rails[m,2].max()+7:exclude.append(ident)
land=np.load(cache/'D/land.npy')
d,j=rail.query(land[:,:,:2])
land[:,:,2]=np.minimum(land[:,:,2],rails[j,2]-.94+np.maximum(0,d-8)*.4)
np.save(out/'land.npy',land)
for tag,g in platforms.items():
    assert len(g)>190
    d=cKDTree(rails).query(np.array(g).reshape(-1,3))[0]
    print('edge',tag,round(min(d),2))
print('excluded',len(exclude))
(out/'station.json').write_text(json.dumps(dict(routes={k:v.round(4).tolist() for k,v in routes.items()},platforms=platforms,exclude=exclude,ways=ways)))
