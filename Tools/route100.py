"""Compare the raw generator geometry with one-metre driving profiles. No video guesses."""
import struct
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

RES = Path("Packages/TrainSimKit/Sources/TrainSimGraphics/Resources")
OUT = Path("Local/Route100")
STOPS = {
    "JT": {0:"大船",5350:"戸塚",17392:"横浜",27794:"川崎",39438:"品川",44283:"新橋",46145:"東京"},
    "JO": {0:"大船",5350:"戸塚",9600:"東戸塚",14671:"保土ケ谷",17598:"横浜",29740:"新川崎",
           32395:"武蔵小杉",38846:"西大井",42474:"品川",47211:"新橋",49133:"東京"},
}


# Arrival/departure brackets from the 10-second public YouTube previews.
VIDEO = {"JT":"W2RN2_LqTL4","JO":"AB1ke7MiyqE"}
TIMES = {
    "JT":[(5020,5130),(5420,5470),(6020,6090),(6550,6600),(7100,7180),(7460,7480),(7640,7640)],
    "JO":[(730,840),(1300,1330),(1550,1570),(1830,1860),(2020,2040),(2560,2590),
          (2800,2820),(3110,3130),(3360,3390),(3660,3690),(3840,3840)],
}


def estimate(line,m):
    stops=list(STOPS[line])
    i=stops.index(m) if m in stops else int(np.searchsorted(stops,m))-1
    start=TIMES[line][i][1]
    if stops[i]==m:
        return start if not i else TIMES[line][i][0]
    duration=TIMES[line][i+1][0]-start
    # Approximate acceleration/braking ramps. No claim of measured speeds.
    ramp=min(duration/4,40)
    u=(m-stops[i])/(stops[i+1]-stops[i])
    x=min(u,1-u)*(duration-ramp)
    dt=(2*ramp*x)**.5 if x<ramp/2 else x+ramp/2
    return 10*round((start+(dt if u<.5 else duration-dt))/10)


def geometry(name, stride):
    path = RES / (name+".m3pack")
    with path.open("rb") as f:
        magic,n,c,b = struct.unpack("<4sIII",f.read(16))
        profile = np.fromfile(f,"<f4",n*8)
        if magic == b"M3A4":
            profile = profile.reshape(2,n,4).transpose(1,0,2).reshape(n,8)
            c += b
        else:
            profile = profile.reshape(n,8)
            f.seek(n*(stride-32)+4*(b+1),1)
        return profile, np.memmap(path,"<u4","r",offset=f.tell(),shape=(c//3,3,4))


def plants(mesh, paths, seam=None):
    # Broad phase only: raw leaf/branch vertices in a 3.4 m wide approximate vehicle envelope.
    queries = [(path, cKDTree(path[:,:2]), hits) for path,hits in paths]
    for start in range(0,len(mesh),250000):
        chunk=mesh[start:start+250000]
        keep=np.isin(chunk[:,0,3]>>24,[6,25,28,30])
        if seam is not None:
            # Mirror PracticeView's removal of the southern backdrop at Yokohama.
            poses,origin,table=seam
            for base in (0,181):
                a=max(0,int(table[base+174])//3-start)
                b=min(len(chunk),int(table[base+180])//3-start)
                if b<=a: continue
                xy=chunk[a:b,0].view("<f4")[:,[0,2]]
                delta=xy-poses[origin,:2]
                d=delta[:,0]*poses[origin,2]+delta[:,1]*poses[origin,3]
                q=poses[origin+d.clip(-15,1000).astype(int)]
                across=(xy[:,0]-q[:,0])*q[:,3]-(xy[:,1]-q[:,1])*q[:,2]
                keep[a:b] &= ~((d>-15)&(d<1000)&(abs(across)<18))
        xyz=chunk[keep].reshape(-1,4).view("<f4")[:,[0,2,1]]
        for path,tree,hits in queries:
            dist,m=tree.query(xyz[:,:2],distance_upper_bound=1.8)
            valid=np.flatnonzero(np.isfinite(dist))
            i=m[valid]
            delta=xyz[valid,:2]-path[i,:2]
            side=delta[:,0]*path[i,3]-delta[:,1]*path[i,2]
            h=xyz[valid,2]-path[i,4]
            np.add.at(hits,i[(abs(side)<1.7)&(h>.25)&(h<4.3)],1)


def points():
    south,a=geometry("Yokohama",32)
    jt,b=geometry("Kawasaki",44)
    jo,c=geometry("YokosukaTokyo",36)
    branch=np.fromfile(RES/"YokohamaUp.bin","<f4",offset=16).reshape(-1,8)
    paths={}
    for key,p in (("JT",np.vstack((south[50:],jt[1:]))),("JO",np.vstack((branch[50:],jo[1:])))):
        p=p[:max(STOPS[key])+1]
        paths[key]=(p,np.zeros(len(p),int))
    table=np.fromfile(RES/"Yokohama.m3pack","<u4",offset=a.offset+a.nbytes,count=362)
    plants(a,paths.values(),(np.vstack((south,jt[1:])),len(south)-1,table))
    plants(b,paths.values())
    plants(c,[paths["JO"]])
    rows=[]
    for line,(p,hits) in paths.items():
        stations=STOPS[line]
        ticks=sorted(set(range(0,len(p),100))|set(stations))
        for m,end in zip(ticks,ticks[1:]+[len(p)]):
            flag=[]
            if hits[m:end].sum():flag.append("植生の車体範囲内候補")
            if -100<=m-stations_inverse(stations,"横浜")<=700:flag.append("横浜出発・樹木")
            if 1500<=m-stations_inverse(stations,"横浜")<=3100:flag.append("東神奈川・留置線と横浜線勾配")
            if line=="JO" and 25400<=m<=26200:flag.append("鶴見・共用線形の接続")
            if line=="JO" and 25800<=m<=29740:flag.append("新川崎への高架・地盤高")
            seconds=estimate(line,m)
            url=f"https://www.youtube.com/watch?v={VIDEO[line]}&t={seconds}s"
            rows.append(dict(seconds=seconds,url=url,status="実写位置未確定",line=line,m=m,end=end-1,station=stations.get(m,""),
                             height=round(float(p[m,4]),2),grade=round(float(p[m,5])*1000,2),
                             vertices=int(hits[m:end].sum()),check=" / ".join(flag)))
    return rows


def stations_inverse(stations,name):
    return next(m for m,n in stations.items() if n==name)


if __name__=="__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    rows=points()
    from route100_compare import screen, save
    screen(rows,OUT)
    save(rows,OUT)
    print(len(rows),"points",sum(bool(r.get("light_review")) for r in rows),"light differences")
