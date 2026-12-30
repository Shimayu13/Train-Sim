"""Section D. Read MLIT PLATEAU 14100 Yokohama 2024 and OSM geometry."""
from m453_sources import cache,load,xy,arc,interp,origin,scale,tile,np,json,ET
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d,median_filter
from scipy.interpolate import RegularGridInterpolator
out=cache/'D'
n,w=load()
tracks={}
for k,name,ways in [('T','tokaido',[136068699,1225390932,1225390931,136079429,396758164,136068697,396758159,909264170,909264171]),
                    ('Y','yokosuka',[136038434,1225390936,1225390935,136079445,396758174,396758169,909264166,909264167])]:
    a=np.loadtxt(cache/(name+'.csv'),delimiter=',',skiprows=1)[14250:]
    u=a[:,[1,2,5]]
    tracks[k+'U']=u
    p=xy([n[i] for key in ways for i in w[str(key)][0][::-1][:-1]])
    p=np.vstack([p,xy(n[w[str(ways[-1])][0][0]])])
    q=interp(np.arange(0,arc(p)[-1],.4),arc(p),p)
    dx=a[:,3:5][:,::-1]*[1,-1]
    off=gaussian_filter1d(((q[cKDTree(q).query(u[:,:2])[1]]-u[:,:2])*dx).sum(1),17)
    if k=='Y':
        gap=cKDTree(tracks['TU'][:,:2]).query(u[:,:2])[0]
        off=np.minimum(off,gap-3.55)
    r=np.c_[u[:,:2]+dx*np.maximum(off,3.55)[:,None],u[:,2]]
    prev=np.loadtxt(cache/'C'/(k+'D.csv'),delimiter=',')[:,1:][5000:]
    t=np.clip((np.arange(len(prev))-150)/180,0,1)[:,None]
    r[:len(prev)]=prev*(1-t)+r[:len(prev)]*t
    tracks[k+'D']=r
for k,r in tracks.items():
    assert np.all((np.diff(arc(r))>.8)&(np.diff(arc(r))<1.2))
    for key,v in tracks.items():
        if key<k:
            d=cKDTree(v).query(r)[0]
            print(key,k,d.min())
            assert min(d)>3.4
    np.savetxt(out/(k+'.csv'),np.c_[arc(r),r],delimiter=',',fmt='%.6f',header='local_m,east_m,north_m,relative_z_m')
rail=np.vstack(list(tracks.values()))
tree=cKDTree(rail[:,:2])
x=np.arange(5650,9031,6)
y=np.arange(9550,13201,6)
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
d,i=tree.query(flat)
base=rail[i,2]-1
z=base+(z-base)*np.clip((d-9)/20,0,1)
grid=np.dstack([grid,z.reshape(len(y),len(x))])
height=RegularGridInterpolator((y,x),grid[:,:,2],bounds_error=False,fill_value=-8)
np.save(out/'land.npy',grid.astype('f'))
scene=dict(tracks={k:v.round(4).tolist() for k,v in tracks.items()},street=[],buildings=[],
           credit='国土交通省 PLATEAU 横浜市 2024年度 CityGML 加工 / © OpenStreetMap contributors ODbL / 国土地理院 DEM5A 加工')
seen=set()
for file in sorted(cache.glob('b*.osm')):
    for way in ET.parse(file).iter('way'):
        key=way.get('id')
        if key in seen:continue
        seen.add(key)
        tags={v.get('k'):v.get('v') for v in way.iter('tag')}
        if tags.get('highway') not in ('primary','secondary','residential','service','tertiary','trunk'):continue
        p=xy([n[v.get('ref')] for v in way.iter('nd')])
        if tree.query(p)[0].min()>340:continue
        h=height(p[:,::-1])
        v=np.c_[p,h+.16]
        for a,b in zip(v,v[1:]):
            if np.linalg.norm(a-b)<60 and tree.query(np.linspace(a[:2],b[:2],9))[0].min()>7:
                scene['street'].append([[a.tolist(),b.tolist()],5])
def polygons(building):
    level=2 if building.find('.//{*}lod2Solid') is not None else 1
    path='.//{*}lod2MultiSurface' if level==2 else './/{*}lod1Solid'
    faces=[]
    for ring in building.findall(path+'//{*}Polygon/{*}exterior/{*}LinearRing/{*}posList'):
        p=np.fromstring(ring.text,sep=' ').reshape(-1,3)[:-1]
        if len(p)<3:continue
        p[:,:2]=xy(p[:,[1,0]])
        p[:,2]-=10.32
        faces.append(p)
    return level,faces
for file in sorted(out.glob('*_bldg_*.gml')):
    for _,b in ET.iterparse(file):
        if not b.tag.endswith('}Building'):continue
        ident=b.get('{http://www.opengis.net/gml}id')
        level,faces=polygons(b)
        b.clear()
        if not faces:continue
        p=np.vstack(faces)
        pos=p[:,:2].mean(0)
        if tree.query(pos)[0]>460:continue
        if tree.query(p[:,:2])[0].min()<5 or tree.query(pos)[0]<10:continue
        floor=float(height(pos[::-1][None])[0])
        shift=floor-p[:,2].min()-.25
        for face in faces:face[:,2]+=shift
        scene['buildings'].append([ident,level,[f.round(3).tolist() for f in faces]])
    print(file.name,len(scene['buildings']),flush=True)
counts={l:sum(b[1]==l for b in scene['buildings']) for l in (1,2)}
print(counts)
assert min(counts.values())>0
(out/'city.json').write_text(json.dumps(scene,separators=(',',':')))
