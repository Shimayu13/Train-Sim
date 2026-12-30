"""Audit the actual Metal pack. Counts are geometry coverage, not a realism score."""
import csv
import json
import struct
import sys
from pathlib import Path
import numpy as np

ROOT = Path('Local/M453')
RES = Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
BASE = Path(__file__).with_name('m453_quality_baseline.json')
GROUPS = dict(rail=[15], sleepers=[17], ballast=[10], wire=[21],
              walls=[23,24,7,1], leaves=[6,25,28], roads=[29], concrete=[11])
SECTIONS = [(0,54), (54,95), (95,143), (143,175)]


def require(value, message):
    if not value:
        raise ValueError(message)


def terrain_hits(tris, samples):
    # Horizontal barycentric projection at one-metre intervals on the cab axis.
    if not len(tris):return []
    a,b,c = tris.transpose(1,0,2)
    u,v = b-a,c-a
    det = u[:,0]*v[:,2]-u[:,2]*v[:,0]
    valid = abs(det)>1e-6
    det = np.where(valid,det,1)
    result=[]
    for m,x,z,h in samples:
        dx,dz=x-a[:,0],z-a[:,2]
        s=(dx*v[:,2]-dz*v[:,0])/det
        t=(dz*u[:,0]-dx*u[:,2])/det
        height=a[:,1]+s*u[:,1]+t*v[:,1]-h
        if np.any(valid & (s>=0) & (t>=0) & (s+t<=1) & (height>.1) & (height<4.3)):
            result.append(int(m))
    return result


def inspect(folder):
    file=folder/'Yokohama.m3pack'
    with file.open('rb') as f:
        magic,n,c,g=struct.unpack('<4sIII',f.read(16))
    require(magic==b'M3A4' and n>17500 and file.stat().st_size==16+32*n+16*(c+g)+362*4,'main pack size')
    path=np.memmap(file,'<f4','r',offset=16,shape=(2,n,4))
    branch=folder/'YokohamaUp.bin'
    with branch.open('rb') as f:
        tag,k,stop=struct.unpack('<4sId',f.read(16))
    require(tag==b'YU01' and k>17648 and branch.stat().st_size==16+32*k,'branch size')
    y=np.memmap(branch,'<f4','r',offset=16,shape=(k,2,4)).transpose(1,0,2)
    axis=path[0,:,1]+.65*path[0,:,0]
    samples={}
    for name,p,end in [('T',path,17392),('Y',y,17598)]:
        require(np.isfinite(p).all(),name+' nonfinite alignment')
        step=np.linalg.norm(np.diff(p[0,:,:2],axis=0),axis=1)
        require(np.all((step>.85)&(step<1.15)),name+' alignment jump '+str((step.min(),step.max())))
        q=p[0,5400:end+51]
        bins=np.clip((np.searchsorted(axis,q[:,1]+.65*q[:,0])-50)//100,0,179)
        samples[name]=(bins,np.column_stack((np.arange(5350,end+1),q[:,:2],p[1,5400:end+51,0])))
    table=np.fromfile(file,'<u4',offset=file.stat().st_size-362*4).astype(int).reshape(2,181)
    require(np.all(np.diff(table)>=0) and not np.any(table%3) and table[:,[0,-1]].tolist()==[[0,c],[c,c+g]],'draw table')
    raw=np.memmap(file,'<u4','r',offset=16+n*32,shape=((c+g)//3,3,4))
    counts=np.zeros((180,256),int)
    ground=[]
    for i in range(180):
        terrain=[]
        for row in table:
            a=raw[row[i]//3:row[i+1]//3]
            kinds=a[:,0,3]>>24
            # Mapped walls share codes with passengers, whose pigment stays constant.
            mapped=(kinds>=38)&(kinds<=40)&np.any(a[:,:,3]!=a[:,0:1,3],axis=1)
            counts[i]+=np.bincount(np.where(mapped,24,kinds),minlength=256)
            terrain.append(a[kinds==2].view('<f4')[:,:,:3])
        ground.append(np.concatenate(terrain))
    hits={}
    for name,(bins,points) in samples.items():
        hits[name]=[]
        for i in np.unique(bins):
            hits[name]+=terrain_hits(np.concatenate(ground[i-1:i+2]),points[bins==i])
    return {key:counts[:,ids].sum(1).tolist() for key,ids in GROUPS.items()},hits


def compare(stats,baseline):
    failures=[]
    for key,values in stats.items():
        old=np.array(baseline[key])
        now=np.array(values)
        for i in np.where((old>0)&(now<old*.6))[0]:
            failures.append(f'{key} {i*100}m {old[i]} -> {now[i]}')
    return failures


def audit(folder=RES):
    from route_audit import survey
    stats,hits=inspect(folder)
    errors=compare(stats,json.loads(BASE.read_text())) if BASE.exists() else ['missing baseline']
    for line,locations in hits.items():
        if locations:errors.append(f'{line} terrain {locations[:10]}')
    ROOT.mkdir(parents=True,exist_ok=True)
    detail=survey(folder,ROOT/'route-audit.json')
    if detail['crossing']:errors.append(f"crossing {detail['crossing'][:12]}")
    for check in ('ballast','clearance'):
        for name,meters in detail[check].items():
            errors.append(f'{name} {check} {meters[:12]}')
    with (ROOT/'quality.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['from_m',*stats])
        for i,line in enumerate(zip(*stats.values())):writer.writerow([100*i,*line])
    print('columns',list(stats))
    for a,b in SECTIONS:
        print(a,b,[sum(v>0 for v in values[a:b]) for values in stats.values()])
    print('terrain',[(k,len(v),v[:8]) for k,v in hits.items()])
    (ROOT/'quality.json').write_text(json.dumps(dict(errors=errors,terrain=hits,counts=stats)))
    from m453_quality_report import report
    report(ROOT/'quality.html',stats,errors)
    require(not errors,str(errors[:12]))


if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).parent))
    audit()
