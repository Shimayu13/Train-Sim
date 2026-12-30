"""Check the delivered northern pack, including station and traffic geometry."""
from pathlib import Path
import struct
import numpy as np

file=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/Kawasaki.m3pack')
with file.open('rb') as f:
    tag,n,count,sections=struct.unpack('<4sIII',f.read(16))
    assert tag==b'KW01' and n==28701 and sections==(n+99)//100
    road=np.fromfile(f,'<f4',n*8).reshape(n,8)
    down=np.fromfile(f,'<f4',n*3).reshape(n,3)
    offsets=np.fromfile(f,'<u4',sections+1).astype(int)
    start=f.tell()
assert file.stat().st_size==start+count*16
assert offsets[0]==0 and offsets[-1]==count and (np.diff(offsets)>0).all() and (offsets%3==0).all()
assert np.isfinite(road).all() and np.isfinite(down).all()
assert np.max(np.abs(np.linalg.norm(np.diff(road[:,:2],axis=0),axis=1)-1))<.006
d=np.linalg.norm(np.diff(down.astype(float),axis=0),axis=1)
assert d.min()>0 and d.max()<3
s=np.r_[0,d.cumsum()]
resampled=np.column_stack([np.interp(np.arange(int(s[-1])+1),s,x) for x in down.T])
pitch=np.linalg.norm(np.diff(resampled,axis=0),axis=1)
print('Down-road pitch before/after (m)',d.min(),d.max(),pitch.min(),pitch.max())
assert pitch.min()>.99 and pitch.max()<1.001
vertices=np.memmap(file,dtype='<u4',mode='r',offset=start,shape=(count,4))
for station,stop in [('Kawasaki',27794),('Shinagawa',39438),('Shimbashi',44283),('Tokyo',46145)]:
    mark=stop-17541
    v=vertices[offsets[(mark-302)//100]:offsets[mark//100+1]]
    kinds=v[:,3]>>24
    assert np.any((kinds>=32)&(kinds<128)),station
    assert np.any(kinds==8),station
    assert np.max(abs(road[mark-302:mark+1,5]))<.001,station
    print(station,'OK')
for first,last in zip(offsets,offsets[1:]):
    v=vertices[first:last]
    assert np.isfinite(v[:,:3].view('<f4')).all()
    for kind in (10,15,16,17,18,21):
        assert (v[:,3]>>24==kind).any(),(first,kind)
print(sections,'sections checked')

# Detect metre-to-metre kinks before down-road resampling hides speed variation.
for name,tangent,limit in [('TU',road[:,2:4],.004),('TD',np.gradient(down[:,[0,2]].astype(float),axis=0),.007)]:
    heading=np.unwrap(np.arctan2(*tangent.astype(float).T))
    change=np.abs(np.diff(heading))
    print(name,'max heading change (deg/sample)',np.degrees(change.max()),'at',17541+change.argmax())
    assert change.max()<limit, (name,change.argmax(),change.max())

# The six additional paths are in east/up/north order and have their own
# metre sampling. Compare them in common TU chainage, not by vertex number.
tracks={'TU':np.c_[road[:,:2],road[:,4]],'TD':down[:,[0,2,1]]}
with file.with_name('NorthTraffic.bin').open('rb') as f:
    assert f.read(4)==b'NT01'
    for key in ('JK+','JK-','JY+','JY-','JO+','JO-'):
        n=struct.unpack('<I',f.read(4))[0]
        assert 8000<n<30000
        p=np.fromfile(f,'<f4',n*3).reshape(n,3)[:,[0,2,1]].astype(float)
        assert np.isfinite(p).all()
        assert np.max(abs(np.linalg.norm(np.diff(p,axis=0),axis=1)-1))<.006
        j=np.searchsorted(road[:,1]+.65*road[:,0],p[:,1]+.65*p[:,0]).clip(0,len(road)-1)
        for _ in range(4):
            delta=((p[:,:2]-road[j,:2])*road[j,2:4]).sum(1)
            j=(j+np.rint(delta).astype(int)).clip(0,len(road)-1)
        assert np.diff(j).min()>=0 and np.diff(j).max()<=2,key
        path=np.full_like(tracks['TU'],np.nan)
        span=np.arange(j.min(),j.max()+1)
        for axis in range(3):path[span,axis]=np.interp(span,j,p[:,axis])
        for k,other in tracks.items():
            d=other-path
            conflicts=(np.linalg.norm(d[:,:2],axis=1)<3.3)&(abs(d[:,2])<5)
            assert not conflicts.any(),(key,k,np.flatnonzero(conflicts)[:10])
        tracks[key]=path
        print(key,n,'samples, clear')
    assert not f.read(1)

# Parked ten-car sets stay clear of both running roads and each other.
with file.with_name('ShinagawaYard.bin').open('rb') as f:
    magic,sets=struct.unpack('<4sI',f.read(8))
    assert magic==b'SY01' and 3<=sets<=16
    yards=np.fromfile(f,'<f4').reshape(sets,201,3)[:,:,[0,2,1]]
    assert np.isfinite(yards).all()
    assert np.max(abs(np.linalg.norm(np.diff(yards,axis=1),axis=2)-1))<.01
    for i,yard in enumerate(yards):
        for other in [tracks['TU'][22000:23300],tracks['TD'][22000:23300],*yards[:i]]:
            gap=np.linalg.norm(yard[:,None,:2]-other[None,:,:2],axis=2).min()
            assert gap>3.4,(i,gap)
    print(sets,'parked consists clear')

# Verify four upper wall corners of each mapped building in the exported pack.
yard_vertices=vertices[offsets[219]:offsets[227]]
walls=yard_vertices[yard_vertices[:,3]==0x13b6b2a5,:3].view('<f4')
for j,x,w,l in [(22045,14,7,10),(22065,14,11,26),(22123,12.4,8,18),
                (22041,69,4,16),(22078,71,6,27),(22335,93,8,38),(22544,98,8,48)]:
    u=road[j,[3,2]]*[1,-1]
    for a in (-.5,.5):
        for b in (-.5,.5):
            corner=road[j,:2]+(x+a*w)*u+b*l*road[j,2:4]
            close=np.linalg.norm(walls[:,[0,2]]-corner,axis=1)<.1
            assert (close & (walls[:,1]>road[j,4]+3)).any(),('missing yard wall',j,a,b)
print('Shinagawa yard: 7 buildings checked')

# The two double-track bridges cross TU separately. Verify actual rail
# heads in the delivered mesh, including both levels at each crossing.
approach=vertices[offsets[205]:offsets[209]]
heads=approach[approach[:,3]>>24==15,:3].view('<f4')
for name,lo,hi,lift in [('Shinkansen',20648,20691,10.6),('Hinkaku',20691,20725,9.45)]:
    section=road[lo:hi]
    delta=heads[:,[0,2]]-section[0,:2]
    j=np.argmin(np.linalg.norm(delta[:,None,:]-(section[None,:,:2]-section[0,:2]),axis=2),axis=1)
    near=np.linalg.norm(heads[:,[0,2]]-section[j,:2],axis=1)<1.4
    heights=heads[near,1]-section[j[near],4]
    assert (abs(heights)<.08).any(),name
    assert (abs(heights-lift)<.15).any(),name
    print(name,'rail height difference',round(float(heights.max()),2),'m')

# Check the concrete decks and supports on both sides of each flyover.
# Project each face into the same JT chainage as the four companion lines.
for left,right in [(1540,3050),(4200,5380),(6140,6900),(7705,8120)]:
    faces=vertices[offsets[left//100]:offsets[(right+99)//100]].reshape(-1,3,4)
    xyz=faces[faces[:,0,3]==0x0BB8B1A6].view('<f4')[:,:,[0,2,1]]
    assert len(xyz)>0
    mid=xyz.mean(1)
    j=np.searchsorted(road[:,1]+.65*road[:,0],mid[:,1]+.65*mid[:,0]).clip(0,len(road)-1)
    for _ in range(4):
        along=((mid[:,:2]-road[j,:2])*road[j,2:4]).sum(1)
        j=np.clip(j+np.rint(along).astype(int),0,len(road)-1)
    for key in ('JO+','JO-','JK+','JK-'):
        delta=xyz-tracks[key][j,None]
        h=delta[:,:,2]
        x=delta[:,:,0]*road[j,None,3]-delta[:,:,1]*road[j,None,2]
        hit=(x.min(1)<1.6)&(x.max(1)>-1.6)&(h.max(1)>.2)&(h.min(1)<4.4)&(j>left)&(j<right)
        assert not hit.any(),(key,'concrete',np.unique(j[hit])[:20])
    print('Bridge clearance',left,right,len(xyz),'concrete faces checked')

# M4.5.27: two line islands at Takanawa, two direction islands at Tamachi.
def transverse(key):
    delta=tracks[key]-tracks['TU']
    return delta[:,0]*road[:,3]-delta[:,1]*road[:,2]

upper=tracks['JK+']
height=upper[:,2]-road[:,4]
assert abs(height[21590:22686]).max()<.05
assert abs(height[23412:24001]).max()<.05
for pos,order in [(22530,['JY+','JY-','JK+','JK-']),(23880,['JK+','JY+','JY-','JK-'])]:
    x=np.array([transverse(k)[pos] for k in order])
    print('Island order',pos,order,x.round(2))
    assert np.diff(x).min()>3.5
for key in ('JY-','JY+'):
    delta=transverse('JK+')-transverse(key)
    span=np.arange(22655,23765)
    ix=span[np.flatnonzero(np.diff(np.sign(delta[span])))]
    assert len(ix)==1
    near=span[abs(delta[span])<3.4]
    print('JK over',key,ix[0],height[near].min(),'m minimum')
    assert height[near].min()>8.5
# Grade is measured on the one-metre JK arc, not rounded JT indices.
with file.with_name('KeihinUp.bin').open('rb') as f:
    tag,n,first,_=struct.unpack('<4sIII',f.read(16))
    assert tag==b'JK01'
    section=np.fromfile(f,'<f4',8*n).reshape(n,8)[40200-first:41200-first]
    print('JK grade and curvature',np.max(abs(section[:,5])),np.max(abs(section[:,7])))
    assert np.max(abs(section[:,5]))<.036 and np.max(abs(section[:,7]))<.003

# Check the delivered concrete and steel faces rather than just track axes.
# Test narrow objects and both faces of the elevated deck, excluding the
# broad track-bed sheets below the driving surface.
for a,b in [(21840,23765),(26100,27040)]:
    f=vertices[offsets[a//100-1]:offsets[b//100+2]].reshape(-1,3,4)
    solids=np.isin(f[:,0,3],[0x0bb8b1a6,0x137d8084])
    xyz=f[solids].view('<f4')[:,:,[0,2,1]]
    mid=xyz.mean(1)
    j=np.searchsorted(road[:,1]+.65*road[:,0],mid[:,1]+.65*mid[:,0]).clip(0,len(road)-1)
    for _ in range(4):
        diff=mid[:,:2]-road[j,:2]
        j=np.clip(j+np.rint((diff*road[j,2:4]).sum(1)).astype(int),0,len(road)-1)
    for key in ('JK+','JK-','JY+','JY-','TU','TD'):
        delta=xyz-tracks[key][j,None]
        x=delta[:,:,0]*road[j,None,3]-delta[:,:,1]*road[j,None,2]
        h=delta[:,:,2]
        hit=(x.min(1)<1.55)&(x.max(1)>-1.55)&(h.max(1)>.2)&(h.min(1)<4.4)&(j>a)&(j<b)
        assert not hit.any(),('Obstacle',key,np.unique(j[hit])[:16])
    print('Checked structures',a,b,len(xyz))

# Shimbashi: identify the narrow and standard-gauge pairs in the actual
# rail-head mesh, including the former overlap on the north approach.
for j in (26290,26500,26775,26840,26920):
    tile=j//100
    data=vertices[offsets[tile-1]:offsets[tile+2]]
    xyz=data[data[:,3]>>24==15,:3].view('<f4')[:,[0,2,1]]-road[j,[0,1,4]]
    dist=xyz[:,:2]@road[j,2:4]
    x=xyz[:,0]*road[j,3]-xyz[:,1]*road[j,2]
    x=np.sort(x[(x>2)&(x<36)&(abs(dist)<1.2)&(abs(xyz[:,2])<.15)])
    heads=np.array([g.mean() for g in np.split(x,np.flatnonzero(np.diff(x)>.25)+1) if len(g)])
    assert len(heads)==6,(j,heads)
    assert np.allclose(heads[1::2]-heads[::2],[1.134,1.502,1.502],atol=.06)
    gap=np.diff(heads.reshape(3,2).mean(1))
    assert min(gap)>4.15,(j,gap)
    print('Shimbashi',j,'centres (m)',gap.round(2))
