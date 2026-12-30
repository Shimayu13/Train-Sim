"""Build experimental through alignments. Run from repository root."""
import numpy as np
from scipy.ndimage import gaussian_filter1d as smooth, median_filter
from scipy.spatial import cKDTree
from m453_sources import Path, json, cache, xy, arc, interp

resources = Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
join = 5500
base = 10.32
names = {'161956150':'東戸塚','165965852':'保土ケ谷','247826818':'横浜','247826817':'横浜'}


def existing(line):
    if line == 'yokosuka':
        return np.fromfile(resources/'YokosukaUp.bin','<f4',offset=16).reshape(-1,8)
    return np.fromfile(resources/'Ofuna.m3pack','<f4',offset=16,count=5751*8).reshape(2,-1,4).transpose(1,0,2).reshape(-1,8)


def build(line,a):
    old = existing(line).astype(float)
    p = xy(a['nodes'])
    s = arc(p)
    tunnels = [(s[i],s[j]) for (_,i,b),(_,j,_) in zip(a['parts'],a['parts'][1:]) if b]
    # Remove terrain above tunnels and unreliable portal slopes.
    z = np.array(a['dem10m'])
    u = np.arange(len(z))*10
    for lo,hi in tunnels:
        z[(u>=lo-80)&(u<=hi+80)] = np.nan
    ok = np.isfinite(z)
    z = smooth(median_filter(np.interp(u,u[ok],z[ok]),11),18,mode='nearest')
    # Extend endpoint tangents before smoothing to avoid shrinking the ends.
    x = np.arange(-200,int(s[-1])+201)
    q = interp(x,np.r_[-200,s,s[-1]+201],np.vstack([
        p[0]-200*(p[1]-p[0])/s[1],p,p[-1]+201*(p[-1]-p[-2])/(s[-1]-s[-2])]))
    q = smooth(q,32,axis=0)[200:-200]
    j = join+50
    start = cKDTree(q).query(old[j,:2])[1]
    q = q[start:]
    t = np.arange(len(q))
    past = old[j:]
    ref = interp(t,np.arange(len(past)),past[:,[0,1,4]])
    ref[:,:2] += np.maximum(0,t-len(past)+1)[:,None]*past[-1,2:4]
    f = np.minimum(t/420,1)[:,None]
    xyz = ref + (np.c_[q,np.interp(start+t,u,z)-base]-ref)*f**3*(10-15*f+6*f*f)
    dist = arc(xyz)
    r = interp(np.arange(int(dist[-1])+1),dist,xyz)
    dx,dy,dz = np.gradient(r,axis=0).T
    length = np.hypot(dx,dy)
    rows = np.c_[r[:,:2],dx/length,dy/length,r[:,2],dz/length,np.zeros(len(r)),np.gradient(np.unwrap(np.arctan2(dx,dy)))]
    full = np.vstack([old[:j+1],rows[1:]])
    tree = cKDTree(r[:,:2])
    stations = {}
    for key,coords in a['platforms'].items():
        idx = tree.query(xy(coords))[1]+join
        stations[names[key]] = [int(idx.min()),int(idx.max())]
    meta = dict(platforms=stations,tunnels=[[round(join+np.interp(v-start,t,dist)) for v in pair] for pair in tunnels])
    assert np.isfinite(full).all() and np.array_equal(full[:j+1],old[:j+1])
    assert np.max(abs(np.diff(arc(full[j:,[0,1,4]]))-1))<.002
    assert np.linalg.norm(full[j+1,2:4]-full[j,2:4])<.003
    print(line,meta,'grade ‰',np.round([rows[:,5].min()*1000,rows[:,5].max()*1000],2),'Rmin',round(1/max(abs(rows[:,7]))))
    return full,meta


if __name__=='__main__':
    data = json.loads(Path('Tools/m453_data.json').read_text())
    meta = {'credit':data['credit'],'first_m':-50,'join_m':join,'datum_m':base}
    tracks = {}
    for line in ('tokaido','yokosuka'):
        full,meta[line] = build(line,data[line])
        tracks[line] = full[join+50:,:2]
        np.savetxt(cache/(line+'.csv'),np.c_[np.arange(len(full))-50,full],delimiter=',',fmt=['%d']+['%.9f']*8,
                   header='s_m,east_m,north_m,tx,ty,relative_z_m,grade_ratio,cant,curvature_per_m',comments='')
    d = cKDTree(tracks['yokosuka']).query(tracks['tokaido'])[0]
    print('minimum separation',d.min(),join+d.argmin())
    (cache/'alignment.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False))
