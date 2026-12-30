"""Check A4h assets and rail separation before or after installing a pack."""
from m46_streets import geometry,plan,json,np,Path
from m46_apply import read,res
from m46_spacing import Corridor,smooth
from m46_a4 import transition
import shapely as sh

def inspect(folder):
    _,data,idx=read(folder/'Yokohama.m3pack')
    more,edges,poles,spans,plants,verge=json.loads(plan.read_text())
    c=Corridor()
    track=[]
    for key,points in json.loads(Path('Local/M453/corridor.json').read_text())['tracks'].items():
        p=smooth(key,np.array(points))
        if key=='YD':p=transition(p)
        c.move(p[:,:2])
        track.append(sh.LineString(p[:,:2]).simplify(.06))
    clearance=sh.union_all([line.buffer(5) for line in track])
    sh.prepare(clearance)
    for k,a in enumerate(geometry()):
        xyz=a.view('<f4')[:,:,:3]
        assert np.isfinite(xyz).all()
        for batch in np.array_split(xyz,32):
            assert not sh.intersects(clearance,sh.polygons(batch[:,:,[0,2]])).any()
        raw=data[idx[k,53]:idx[k,95]].view('<u4').reshape(-1,3,4)
        if k==0:
            assert np.sum(raw[:,0,3]==0x1e8b8980)>=10*len(poles)
        if k==1:
            assert np.sum(raw[:,0,3]==0x1e323537)>=36*len(spans)
            assert np.sum(raw[:,0,3]==0x1d55575a)>=2*len(more)
    for i in range(54,95):
        assert any(np.any(data[l:r].view('<u4').reshape(-1,12)[:,3]>>24==29)
                   for l,r in idx[:,i:i+2]),i
    print('A4h',len(poles),len(spans),len(plants)+len(verge),sum(p[3]<3 for p in plants+verge))

if __name__=='__main__':
    folder=Path('Local/M46/Streets')
    inspect(folder if (folder/'Yokohama.m3pack').exists() else res)
