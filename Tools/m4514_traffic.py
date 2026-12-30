"""Common drawn rail and rolling-stock paths, © OpenStreetMap contributors."""
import numpy as np
import struct
from collections import defaultdict
from m4543_edges import FACES, approach as face_approach

# TU metres. OSM bridge tags span the change from line to direction islands.
TAKANAWA_SPAN = (22690,23410)

def align(segments,main,right,down,platforms,*,atlas_boundary=False):
    raw=defaultdict(list)
    for line,p,j in segments:
        if abs(int(j[-1])-int(j[0]))<2:continue
        key=line+('+' if j[-1]>j[0] else '-')
        raw[key].extend(zip(j,((p-main[j])*right[j]).sum(1)))
    n=len(main)
    s=np.arange(n)
    def smooth(x,k):
        w=np.hanning(2*k+1)
        return np.convolve(np.pad(x,k,mode='edge'),w/w.sum(),mode='valid')
    offsets={}
    for key,values in raw.items():
        j,x=np.array(sorted(values)).T
        offsets[key]=np.interp(s,j,x)
    # Keep common platform edges for each pair, including shared
    # direction-based islands north of Shinagawa. Blend through approaches.
    targets=defaultdict(list)
    for a,b,x,w in platforms:
        if a in (19134,13969,9945,10051,21590,26436,28300,28260) or x==30 or x==-22:continue
        if a<21586: pair=('JK+','JK-')
        elif a<22655:pair=('JY+','JY-') if x<-20 else ('JK+','JK-')
        else:pair=('JK+','JY+') if x<-17 else ('JY-','JK-')
        for key,sign in zip(pair,[-1,1]):
            # At Higashi-Kanagawa the Yokohama pair occupies the two inner faces.
            centre=30 if a==1295 and key=='JK-' else x
            targets[key].append((a,b,centre+sign*(w/2+1.76)))
    from m4524_shinagawa import COMMUTER
    for key,value in COMMUTER.items():
        targets[key].append((21586,21835 if key!='JK-' else 21920,value))
    # Keep the JO longitudinal reference stable when tapering the adjacent
    # JK island. Reserve the full station envelope for JO clearance.
    corridor={k:offsets[k].copy() for k in ("JK+","JK-")}
    for key,edges in targets.items():
        x=offsets[key]
        for a,b,value in edges:
            t=np.clip((np.maximum(a-s,s-b)-38)/155,0,1)
            if a==6808:
                corridor[key][:]=value+(corridor[key]-value)*t*t*(3-2*t)
            if a in FACES and not atlas_boundary:
                value=face_approach(s,a,-1 if key=="JK+" else 1)
                t=np.clip(np.maximum(a-s,s-b)/135,0,1)
            x[:]=value+(x-value)*t*t*(3-2*t)
    jk,jd,jy,yd,jo,od=[offsets[k] for k in ('JK+','JK-','JY+','JY-','JO+','JO-')]
    # Maintain track order outside the grade separation.
    jk[:4350]=np.maximum(jk[:4350],down[:4350]+3.75)
    jd[:4350]=np.maximum(jd[:4350],jk[:4350]+3.75)
    jd[1510:2051]=np.maximum(jd[1510:2051],np.interp(s[1510:2051],
        [1510,1580,1700,1870,2050],[35.76,33,24.8,22,20] if atlas_boundary else [33.31,30.5,24.8,22,20]))
    from m4534_kamata import through
    through(s,jk,jd)
    from m4535_oi import approach
    approach(s,jk,jd)
    jd[4900:]=np.minimum(jd[4900:],-3.78)
    jk[4900:]=np.minimum(jk[4900:],jd[4900:]-3.8)
    od[:8200]=np.minimum(od[:8200],-3.8)
    reserved=jk.copy()
    reserved[6500:7300]=np.minimum(corridor["JK+"][6500:7300],
                                    np.minimum(corridor["JK-"][6500:7300],-3.78)-3.8)
    od[4900:8200]=np.minimum(od[4900:8200],reserved[4900:8200]-3.8)
    jo[:8200]=np.minimum(jo[:8200],od[:8200]-3.8)
    # Shinagawa and Takanawa are line islands. Keep both Yamanote
    # tracks west of JK until the northbound track rises towards Tamachi.
    for left,right_hand in [(jk,jd),(yd,jk),(jy,yd)]:
        left[21835:22700]=np.minimum(left[21835:22700],right_hand[21835:22700]-3.8)
    for left,right_hand in [(yd,jd),(jy,yd),(jk,jy)]:
        left[23300:]=np.minimum(left[23300:],right_hand[23300:]-3.8)
    # Constrain the four splines together. The common filter preserves
    # their ordering except at the two intentional elevated crossings.
    from m4536_tamachi import flyover
    flyover(s,jk,jd,jy,yd)
    for key in ('JK+','JK-','JY+','JY-','JO+','JO-'):
        a,b={'JK':(0,n),'JY':(20600,n),'JO':(0,8130)}[key[:2]]
        x=smooth(offsets[key],49)
        # Smooth in map coordinates too. At a large offset a small change
        # in TU heading can otherwise become a kink on the adjacent line.
        rough=main[:,:2]+right[:,:2]*x[:,None]
        linear=s[:,None]*(rough[-1]-rough[0])/(n-1)
        filtered=linear+np.column_stack([smooth(v,24) for v in (rough-linear).T])
        weight=np.clip(np.minimum(s,n-1-s)/60,0,1)
        for start,end,_ in targets[key]:
            t=np.clip(np.maximum(start-s,s-end)/55,0,1)
            weight*=t*t*(3-2*t)
        shift=((filtered-rough)*right[:,:2]).sum(1)
        x+=weight*.16*np.tanh(shift/.16)
        p=main+right*x[:,None]
        if key.startswith('JK'):
            from m4532_bridges import JK,elevation
            p[:,2]+=elevation(main,JK[key],10.2)
        if key=='JK+':
            a0,b0=TAKANAWA_SPAN
            p[:,2]+=smooth(np.interp(s,[a0+28,22984,23110,b0-28],[0,9.25,9.25,0]),28)
        for start,end,value in targets[key]:
            if start in FACES and not atlas_boundary:
                ref=face_approach(s,start,-1 if key=="JK+" else 1)
                assert np.max(abs(x[start:end+1]-ref[start:end+1]))<.85,(key,start)
                continue
            assert np.max(abs(x[start:end+1]-value))<.1,(key,start,x[start:end+1].min(),x[start:end+1].max(),value)
        yield key,a,p[a:b],x[a:b]

def export(routes,path):
    with path.open('wb') as f:
        f.write(b'NT01')
        for key,a,p,x in routes:
            d=np.r_[0,np.linalg.norm(np.diff(p,axis=0),axis=1).cumsum()]
            r=np.column_stack([np.interp(np.arange(d[-1]),d,v) for v in p.T])
            assert np.max(abs(np.linalg.norm(np.diff(r,axis=0),axis=1)-1))<.002
            f.write(struct.pack('<I',len(r)))
            r[:,[0,2,1]].astype('<f4').tofile(f)
            print('traffic',key,len(r),flush=True)
