"""Totsuka–Higashi-Totsuka scene data, © OpenStreetMap contributors (ODbL)."""
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
from m453_sources import cache, xy, load, json, ET, arc, interp
from m3_alignment import alignment
from m453_alignment import existing

n,w=load()
def path(k):
    ids,t=w[str(k)]
    pts=xy([n[i] for i in ids])
    return interp(np.arange(0,arc(pts)[-1],1),arc(pts),pts)

def road(k):
    # Follow connected mainline ways in both directions, retaining short bridges.
    ids,t=w[str(k)]
    chain=[str(k)]
    for dir in (1,-1):
        while True:
            node=w[chain[-1 if dir==1 else 0]][0][-1 if dir==1 else 0]
            nxt=[a for a,(b,c) in w.items() if a not in chain and b[0 if dir==1 else -1]==node
                 and c.get('name')==t['name'] and not c.get('service')]
            if len(nxt)!=1:break
            chain.insert(len(chain) if dir==1 else 0,nxt[0])
    return np.vstack([path(i) for i in chain])

s=np.arange(5350,9701)
T,Y=[np.loadtxt(cache/(name+'.csv'),delimiter=',',skiprows=1) for name in ('tokaido','yokosuka')]
a=T[s+50]
center=a[:,1:3]
normal=a[:,3:5][:,::-1]*[1,-1]
tree=cKDTree(T[:,1:3])
def project(p):
    d,i=tree.query(p)
    return np.clip(i-5400,0,len(s)-1),((p-T[i,1:3])*T[i,3:5][:,::-1]*[1,-1]).sum(axis=1)

def offset(k):
    i,l=project(road(k))
    ok=(i>0)&(i<len(s)-1)
    idx,j=np.unique(i[ok],return_index=True)
    assert idx[0]<10 and idx[-1]>len(s)-10 and max(np.diff(idx))<30,(k,idx[[0,-1]],max(np.diff(idx)))
    return gaussian_filter1d(np.interp(np.arange(len(s)),idx,l[ok][j]),24)

def ramp(lo,hi):
    t=np.clip((s-lo)/(hi-lo),0,1)
    return t*t*(3-2*t)

old=alignment(existing('tokaido')[:,:2].astype(float))[0]
def blend(key,v):
    return old[key][5400]*(1-ramp(5480,5900))+v*ramp(5480,5900)

yi=cKDTree(Y[:,1:3]).query(center)[1]
yu=((Y[yi,1:3]-center)*normal).sum(axis=1)
yu=gaussian_filter1d(yu,3)
main=offset(136035888)
td=blend(4.4,np.maximum(4,offset(136014438)-main))
yd=blend(46.8,offset(332755285)-main)
yd=np.maximum(yd,yu+3.65)
yd=np.where(s>6300,np.minimum(-3.55,yd),yd)
fd=np.minimum(yu-4,blend(-16.7,offset(1317073973)-main))
fu=np.minimum(fd-4,blend(-21.2,offset(1317073975)-main))
cross=np.where((yd<td+2.8)&(yd>-2.8)&(s<6350))[0]
print('cross',s[cross[[0,-1]]], 'width',min(-yu[s>6300]))
lift=gaussian_filter1d(np.interp(s,[5390,5810,5930,6370],[0,9,9,0]),23)
lift[:2]=0
z=a[:,5]
zy=gaussian_filter1d(Y[yi,5],8)
tracks={}
for name,l,h in [('TU',0*s,z),('TD',td,z),('YD',yd,zy+lift),('FU',fu,zy),('FD',fd,zy)]:
    tracks[name]=np.c_[center+l[:,None]*normal,h]
tracks['YU']=Y[yi[0]:yi[-1]+1,[1,2,5]]
for key,r in tracks.items():
    print(key,len(r),round(max(abs(np.gradient(r[:,2])/np.gradient(arc(r))))*1000,2),np.round(np.diff(arc(r)).min(),3))
    for other,p in tracks.items():
        if other<key:
            d=cKDTree(p).query(r)[0]
            assert d.min()>3.4,(key,other,d.min())
    np.savetxt(cache/(key+'.csv'),np.c_[arc(r),r],delimiter=',',header='local_m,east_m,north_m,relative_z_m',fmt='%.6f')
assert min(lift[cross])>8
assert np.max(np.abs(np.gradient(arc(tracks['YD']))-1))<.1
# Curvilinear ground grid, constrained to ballast level within railway boundaries.
from m453_sources import origin,scale,tile
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import median_filter
grid_s=np.arange(0,len(s),5)
grid_l=np.arange(-240,241,4)
grid=center[grid_s,None,:]+normal[grid_s,None,:]*grid_l[None,:,None]
lon,lat=((grid/scale+origin)*np.pi/180).transpose(2,0,1)
x=((lon/np.pi+1)*2097152).astype(int)
y=((1-np.arcsinh(np.tan(lat))/np.pi)*2097152).astype(int)
ground=np.broadcast_to(z[grid_s,None]-1,x.shape).copy()
for tx,ty in set(zip(x.ravel()//256,y.ravel()//256)):
    if not (cache/f'{tx}-{ty}.txt').exists():continue
    mask=(x//256==tx)&(y//256==ty)
    data=tile(tx,ty)[y[mask]%256,x[mask]%256]-10.32
    ground[mask]=np.where(np.isfinite(data),data,ground[mask])
ground=median_filter(ground,(3,3))
left=fu[grid_s,None]-4
right=np.maximum(td,yd)[grid_s,None]+4
weight=np.clip(np.maximum(left-grid_l,grid_l-right)/16,0,1)
floor=z[grid_s,None]-1+(zy-z)[grid_s,None]*np.clip(grid_l/yu[grid_s,None],0,1)
ground=floor+weight*(ground-floor)
# Bridge opening beneath all six roads.
# Kashio River is carved in m453_scene, independently of the road deck.
height=RegularGridInterpolator((grid_s,grid_l),ground,bounds_error=False,fill_value=None)
scene={'river_cut':True,'tracks':{k:r.round(4).tolist() for k,r in tracks.items()},'grid':np.dstack([grid,ground]).round(3).tolist(),'building':[],'street':[],'river':[],'credit':'© OpenStreetMap contributors ODbL / 国土地理院 DEM5A 加工'}
seen=set()
for box in (0,1,2,3,4,5,6,9,10):
    for way in ET.parse(cache/f'b{box}.osm').iter('way'):
        key=way.get('id')
        if key in seen:continue
        seen.add(key)
        t={v.get('k'):v.get('v') for v in way.iter('tag')}
        kind='building' if 'building' in t else 'street' if t.get('highway') in ('primary','secondary','tertiary','residential','unclassified','trunk','service') else 'river' if t.get('waterway') in ('river','canal','stream') else None
        if not kind:continue
        p=xy([n[v.get('ref')] for v in way.iter('nd')])
        if len(p)<2:continue
        i,l=project(p)
        ok=(i>0)&(i<len(s)-1)&(abs(l)<215)
        if not ok.any():continue
        h=height((i,l))
        outside=(l<fu[i]-5)|(l>np.maximum(td,yd)[i]+5)
        if kind=='building':
            if not (ok&outside).all() or len(p)<4 or not np.allclose(p[0],p[-1]):continue
            if np.ptp(p,axis=0).max()>105:continue
            levels=t.get('building:levels','')
            size=float(levels)*3.1 if levels.isdigit() else (6.4 if np.ptp(p,axis=0).max()<20 else 12)
            scene[kind].append([p[:-1].round(2).tolist(),round(min(h)-.5,2),round(max(h)+size,2)])
        else:
            width=12 if kind=='river' else 8 if t['highway'] in ('primary','secondary','trunk') else 4
            for j in range(len(p)-1):
                sl=slice(j,j+2)
                if not ok[sl].all():continue
                if kind=='street' and (not outside[sl].all() or l[j]*l[j+1]<0):continue
                if kind=="river" and l[j]*l[j+1]<0:print("water",t.get("name"),s[i[j]])
                scene[kind].append([np.c_[p[sl],h[sl]+.12].round(3).tolist(),width])
print({k:len(v) for k,v in scene.items()})
# Cut river channels with a shared water surface through the railway embankment.
samples=[]
for segment,width in scene['river']:
    p=np.array(segment)[:,:2]
    samples.extend(interp(np.arange(0,arc(p)[-1],1),arc(p),p))
distance=cKDTree(samples).query(grid.reshape(-1,2))[0].reshape(ground.shape)
ground=np.minimum(ground,z[grid_s,None]-4.6+np.maximum(distance-6,0)*.8)
scene['grid']=np.dstack([grid,ground]).round(3).tolist()
for segment,width in scene['river']:
    for v in segment:
        v[2]=float(z[np.clip(tree.query(v[:2])[1],5400,9750)-5400]-3.8)
# Keep estimated vegetation outside mapped footprints and transport corridors.
rng=np.random.default_rng(453)
occupied=np.zeros(ground.shape,bool)
for polygon,_,_ in scene['building']:
    p=np.asarray(polygon)
    i,l=project(p)
    occupied[max(0,i.min()//5-1):i.max()//5+3,
             max(0,int((l.min()+240)//4)-1):int((l.max()+240)//4)+3]=True
for segment,_ in scene['street']:
    p=np.array(segment)[:,:2]
    samples.extend(interp(np.arange(0,arc(p)[-1],2),arc(p),p))
free=cKDTree(samples).query(grid.reshape(-1,2))[0].reshape(ground.shape)>9
free &= (weight>.35)&~occupied
clumps=gaussian_filter1d(rng.random(ground.shape),4,axis=0)
scene['trees']=np.dstack([grid,ground])[free & (clumps>.54) & (rng.random(ground.shape)<.18)].round(2).tolist()
print('trees',len(scene['trees']))
(cache/'corridor.json').write_text(json.dumps(scene,separators=(',',':')))
