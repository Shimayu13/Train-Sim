"""Shinagawa / Tamachi storage roads from © OpenStreetMap contributors."""
from pathlib import Path
import struct
import numpy as np

def roads(ways,poly,project,main,right,down):
    for nodes,tags in ways.values():
        if tags.get('railway')!='rail' or tags.get('service') not in ('yard','siding','crossover'):continue
        if tags.get('tunnel')=='yes' or '新幹線' in tags.get('name','') or len(nodes)<2:continue
        xy=poly(nodes)
        j,x=project(xy)
        if j.max()<22065 or j.min()>23970 or x.max()<3:continue
        s=np.r_[0,np.linalg.norm(np.diff(xy,axis=0),axis=1).cumsum()]
        if s[-1]<4:continue
        d=np.linspace(0,s[-1],int(s[-1]/2)+2)
        xy=np.column_stack([np.interp(d,s,v) for v in xy.T])
        j,x=project(xy)
        good=(j>=22065)&(j<=23970)&(x>3.85)&(x<112)&(abs(x-down[j])>3.65)
        ids=np.flatnonzero(good)
        for run in np.split(ids,np.flatnonzero(np.diff(ids)>1)+1):
            if len(run)<4:continue
            if j[run[0]]>j[run[-1]]:run=run[::-1]
            k=j[run]
            if k[-1]-k[0]<5:continue
            p=np.c_[xy[run],main[k,2]]
            yield k,x[run],p

def build(segments,hi,contacts,track,boxes,side):
    parked=[]
    for j,x,p in segments:
        np.maximum.at(hi,j,x+2.4)
        track(p,chainage=j)
        s=np.r_[0,np.linalg.norm(np.diff(p,axis=0),axis=1).cumsum()]
        def sample(d):
            return np.column_stack([np.interp(d,s,v) for v in p.T])
        ties=sample(np.arange(.32,s[-1],.72))
        boxes(ties-[0,0,.2],side(ties),2.32,.21,.065,0x11786e63)
        order=np.argsort(j)
        for pos in range(int(j.min())+(24-int(j.min()))%40,int(j.max())+1,40):
            contacts.setdefault(pos,[]).append(float(np.interp(pos,j[order],x[order])))
        # Select long, nearly parallel roads; stay clear of the switch fans.
        if j[0]>22310 or j[-1]<22555:continue
        offset=np.interp(22400,j[order],x[order])
        for target,start in [(14,22320),(28,22348),(38,22300),(65,22322),(10,22730)]:
            if abs(offset-target)>1.4 or j[-1]<start+220:continue
            d=np.interp(start,j[order],s[order])
            path=sample(d+np.arange(201))
            parked.append(path)
            print('Parked',target,start,flush=True)
    assert len(parked)>=3
    out=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/ShinagawaYard.bin')
    with out.open('wb') as f:
        f.write(struct.pack('<4sI',b'SY01',len(parked)))
        for p in parked:p[:,[0,2,1]].astype('<f4').tofile(f)
    print('Storage roads',len(segments),flush=True)


def facilities(main,right,down,segments,contacts,block,boxes,strip):
    """Approximate service buildings within surveyed OSM footprints.
    Check all lateral reservations against the rendered storage roads."""
    lines=[(np.arange(21920,23971),down[21920:23971])]
    for j,x,_ in segments:
        order=np.argsort(j)
        lines.append((j[order],x[order]))
    def free(a,b,left,end):
        for j,x in lines:
            low=max(a,j[0]); high=min(b,j[-1])
            if low>high:continue
            off=np.interp(np.arange(low,high+1),j,x)
            if np.any((off>left-2.2)&(off<end+2.2)):return False
        return True

    wall=0x13b6b2a5
    dark=0x134b5657
    trim=0x13858c8c
    # Inset the maintenance buildings from the adjacent service lane.
    for j,x,w,l,h in [(22045,14,7,10,4),(22065,14,11,26,7.4),
                       (22123,12.4,8,18,4.3),(22041,69,4,16,4.6),
                       (22078,71,6,27,6.8),(22335,93,8,38,5.2),(22544,98,8,48,5.7)]:
        a,b=j-l//2-1,j+l//2+1
        if not free(a,b,x-w/2,x+w/2):continue
        if any(x-w/2-2.9<t<x+w/2+2.9 for k in range(a,b+1) for t in contacts.get(k,[])):continue
        print('Yard building',j,x,flush=True)
        u=right[j]
        v=np.array([-u[1],u[0],0])
        base=main[j]+x*u-[0,0,.75]
        def box(dx,dy,z,width,length,height,col):
            block(base+dx*u+dy*v+[0,0,z],u,width,length,height,col)
        box(0,0,0,w,l,h,wall)
        box(0,0,0,w+.12,l+.12,.75,trim)
        box(0,0,h,w+.55,l+.55,.27,dark)
        box(0,0,h+.27,w+.18,l+.18,.09,trim)
        for y in (-.23*l,.23*l):
            box(.16*w,y,h+.36,1.6,2.1,.76,0x13b9c2bf)
            box(.16*w,y,h+1.12,1.25,1.6,.06,dark)
        for sign in (-1,1):
            for z in ([1.45,4.8] if h>6 else [1.5]):
                for y in np.arange(-l/2+2,l/2-1,3.3):
                    box(sign*w/2,y,z,.11,2.42,1.36,dark)
                    for k in (-.58,.58):
                        box(sign*(w/2+.065),y+k,z+.08,.04,1.08,1.18,0x13566670)
                    box(sign*(w/2+.12),y,z+1.38,.32,2.66,.07,trim)
            box(0,sign*l/2,.25,w*.59,.14,2.95,0x13788181)
            for z in np.arange(.45,3.18,.22):
                box(0,sign*(l/2+.08),z,w*.57,.04,.032,dark)
            box(0,sign*(l/2+.38),3.28,w*.66,.88,.14,trim)
            for y in (-l/2+.34,l/2-.34):
                box(sign*(w/2+.08),y,.2,.12,.12,h-.2,trim)

    # Continuous drain and short inspection walks in the wider track gaps.
    for a,b,x in [(21947,22230,3.45),(22280,22580,3.05),(22630,22810,3.05),
                  (22860,23000,3.05),(23050,23200,3.05)]:
        if not free(a,b,x-.25,x+.25):continue
        path=main[a:b+1:2]+right[a:b+1:2]*x
        strip(path,0,.23,-.36,0x0b858681,.23)
        strip(path,0,.145,-.35,dark)
        boxes(path-[0,0,.35],right[a:b+1:2],.43,.066,.033,trim)
    for a,b,x in [(21954,22095,4.15),(22105,22212,4.15),(22310,22545,21.15),
                  (22310,22545,31),(22300,22545,58),(22710,22935,20),(23060,23170,16)]:
        if not free(a,b,x-.42,x+.42):continue
        print('Yard walk',a,x,flush=True)
        p=main[a:b+1]+right[a:b+1]*x
        strip(p,0,.4,-.28,0x0baba79a,.29)
        posts=p[::3]-right[a:b+1:3]*.36
        boxes(posts-[0,0,.3],right[a:b+1:3],.056,.056,1.12,0x13999d98)
        for h in (.32,.79):strip(p,-.36,.032,h,trim,.05)
        for i in range(6,len(p),36):
            u=right[a+i]
            foot=p[i]+u*.32
            block(foot-[0,0,.28],u,.10,.10,3.55,trim)
            block(foot+[0,0,3.25],u,.38,1.32,.14,dark)
            block(foot+[0,0,3.21],u,.32,1.22,.04,0x13e5dfca)
