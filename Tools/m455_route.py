"""Yokohama–Tokyo provisional scenery. OSM contributors (ODbL), GSI DEM5A."""
from pathlib import Path
import json,struct
import numpy as np
from m453_sources import arc,interp,terrain
root=Path('Local/M455')
nodes,ways=json.loads((root/'map.json').read_text())
def poly(a):return np.array([nodes[j] for j in a])
p=[];key='909264168'
while True:
    a,t=ways[key]
    p.extend(a[:-1])
    if key=='348681071':
        key='365230217'
        continue
    if key=='273056369':
        p.append(a[-1]);break
    key,=[i for i,(b,s) in ways.items() if b[0]==a[-1] and s.get('name')==t['name'] and not s.get('service')]
old=np.loadtxt(root.parent/'M453/tokaido.csv',delimiter=',',skiprows=1)[-1]
q=poly(p)
s=arc(q)
q=interp(np.arange(int(s[-1])),s,q)
q=q[np.linalg.norm(q-old[1:3],axis=1).argmin():]
def smooth(a,k):
    kernel=np.hanning(k*2+1)
    return np.convolve(np.pad(a,k,mode='edge'),kernel/kernel.sum(),mode='valid')
q=np.stack([smooth(v,39) for v in q.T],1)
d=np.arange(len(q))
w=np.clip(d/70,0,1)
q+=(old[1:3]+d[:,None]*old[3:5]-q)*(1-w*w*(3-2*w))[:,None]
s=arc(q)
q=interp(np.arange(int(s[-1])),s,q)
axis=q[:,1]+.65*q[:,0]
def project(x):
    i=np.searchsorted(axis,x[:,1]+.65*x[:,0]).clip(0,len(q)-1)
    for _ in range(3):
        i=(i+np.rint(((x-q[i])*vec[i]).sum(1)).astype(int)).clip(0,len(q)-1)
    return i,((x-q[i])*normal[i]).sum(1)
vec=np.gradient(q,axis=0)
normal=vec[:,::-1]*[1,-1]

# Smooth DEM to suppress rooftops. Keep the existing terminal tangent and
# the entire 15-car stopping area level.
N=28701
q,vec,normal,axis=(a[:N] for a in (q,vec,normal,axis))
idx=np.arange(N)
sample=np.arange(0,N,100)
dem=np.array(terrain(q[sample]/[90900,110950]+[139.531,35.354]),float)
ok=np.isfinite(dem)
z=smooth(np.interp(idx,sample[ok],dem[ok])-10.32,430)
z[:450]=old[5]+(z[:450]-old[5])*(1-np.cos(np.pi*idx[:450]/450))/2
z[9820:11601]=np.interp(idx[9820:11601],[9820,9940,10280,10700,11240,11600],
    [z[9820],z[10120],z[10120],-1,-1,z[11600]])
z[21200:]=np.interp(idx[21200:],[21200,21560],[z[21200],z[21750]])
# Provisional rail deck rises above the street grid north of Hamamatsucho.
z[22000:]=np.interp(idx[22000:],[22000,22600,24000,25100,26000,26400,26800,28100],
    [z[21999],-6,-6.4,-6.1,-1,0,0,.5])
# Ease vertical grade breaks, retaining the level stopping marks.
z=smooth(z,36)
z[:90]=old[5]+(z[:90]-old[5])*np.sin(np.pi*idx[:90]/180)**2
curve=np.gradient(np.unwrap(np.arctan2(*vec.T)))
profile=np.c_[q,vec,z,np.gradient(z),np.zeros(N),curve]
assert np.isfinite(profile).all() and abs(np.gradient(z)).max()<.025
print('gradient',np.ptp(z),np.max(abs(np.gradient(z))),flush=True)
import sys
traffic_only = '--traffic-only' in sys.argv
traffic_segments = []
from north_geometry import (facade_kind,parts,ribbon,side,strip,boxes,block,beam,tree,
                            gantry,station,city_facade,steel,wire,cement,rail,HALF_SPACING)
from north_geometry import track as draw_track
def track(*args,**kwargs):
    if not traffic_only:draw_track(*args,**kwargs)
main=np.c_[q,z]
track(main,True,chainage=0)
# Train, ballast and verge envelopes.
lo=np.full(N,-2.7);hi=np.full(N,2.7)
down=[]
tracks=0
piers=[]
contacts={}
from m4520_north import join as join_routes,ramp,supports,tsurumi
from m4517_crossing import SPECIAL,crossing
from m4532_bridges import JK,JK_DECK,JH_KEYS,yokohama,tsurumi_terminal
from m4533_junction import NAMBU,RIVER,COVER,terminal
river_tracks=[]
for key,(a,t) in ways.items():
    if key in NAMBU:continue
    if key in SPECIAL or key in JH_KEYS:continue
    if t.get('railway')!='rail' or (t.get('tunnel')=='yes' and key not in COVER) or t.get('service') in ('yard','siding') or len(a)<2:continue
    x=poly(a)
    i,u=project(x)
    if i.max()<2 or i.min()>=N-1 or min(abs(u))>70:continue
    name=t.get('name','')
    if '横浜線' in name and (t.get('service') or '(JR' in name):continue
    if '武蔵野線' in name and not (7309<=i.min()<8150):continue
    if name=='東海道本線' and i[0]<=i[-1]:continue
    if '新幹線' in name:continue  # dedicated flyover, fan and paired approach
    if not any(k in name for k in ['京浜東北','東海道','横浜線','南武線','鶴見線','武蔵野線','山手線']):continue
    s=arc(x)
    if s[-1]<1:continue
    x=interp(np.linspace(0,s[-1],int(s[-1]/2)+2),s,x)
    i,u=project(x)
    keep=(i>0)&(i<N-1)&(abs(u)<80)
    for run in np.split(np.flatnonzero(keep),np.flatnonzero(np.diff(np.flatnonzero(keep))>1)+1):
        if len(run)<2:continue
        j=i[run]; y=x[run]; off=u[run]
        lift=np.zeros(len(j))
        if '鶴見線' in name:lift[:]=10.25
        if '武蔵野線' in name:lift=ramp(j,7705,7992,8130,8560,10.2)
        if key=='24398932':lift[:]=9.0
        if key in ('170885996','225291322','170873014'):
            lift=ramp(j,8631,8980,9300,9700,9.0)
        line=next((v for k,v in [('京浜東北','JK'),('山手線','JY'),('横須賀線','JO'),('品鶴線','JO')] if k in name),None)
        if line and (line!='JO' or j.min()<9000):
            traffic_segments.append((line,np.c_[y,z[j]],j))
            continue
        good=(abs(off)>3.25)|(lift>7)
        if name=='東海道本線':
            good |= (j>10600)&(off>1)
            off=np.maximum(off,3.65)
        # Keep the station fan clear for the track 7–10 islands below.
        if line=='JO':good &= j<21300
        if name!='東海道本線':good &= (j<21200)|(off<0)|(off>6)
        for seg in np.split(np.flatnonzero(good),np.flatnonzero(np.diff(np.flatnonzero(good))>1)+1):
            if len(seg)<2:continue
            p=np.c_[y[seg],z[j[seg]]+lift[seg]]
            if name=='東海道本線':down.extend(zip(j[seg],off[seg]))
            else:
                track(p,'新幹線' in name,standard='新幹線' in name,chainage=j[seg])
                if key in RIVER:
                    river_tracks.append(p if j[seg[0]]<j[seg[-1]] else p[::-1])
                if key in COVER:
                    for edge in (-1,1):
                        strip(p,edge*1.72,.08,5.98,cement,6.45)
                    strip(p,0,1.8,6.42,cement,.44)
                js=j[seg]; order=np.argsort(js)
                for pos in range(int(js.min())+(24-int(js.min()))%40,int(js.max())+1,40):
                    if key not in COVER and np.interp(pos,js[order],lift[seg][order])<.1:
                        contacts.setdefault(pos,[]).append(float(np.interp(pos,js[order],off[seg][order])))
            tracks+=1
            if lift[seg].max()>.1:
                strip(p,0,1.83,-.46,cement,1.1)
                for k in range(0,len(p),15):
                    if lift[seg[k]]>2:
                        piers.append((p[k],side(p)[k],lift[seg[k]],j[seg[k]],off[seg[k]]))
            np.minimum.at(lo,j[seg],off[seg]-2.4)
            np.maximum.at(hi,j[seg],off[seg]+2.4)
print('tracks',tracks,flush=True)

# Continuous down alignment for passing stock.
down=np.array(sorted(down))
offset=np.interp(idx,*down.T)
# Maintain clearance at both ends of the islands.
offset[26200:27001]=np.interp(idx[26200:27001],[26200,26436,26766,27000],
    [offset[26200],12.8,12.8,offset[27000]])
# OSM 846477081, 1381338053. Hold track 10 at the platform edge.
offset[28000:]=np.interp(idx[28000:],[28000,28096,28189,28225,28255,28700],
                         [offset[28000],8.2,14.2,22.4,29.8,29.8])
offset[28000:]=smooth(offset,50)[28000:]
hi=np.maximum(hi,offset+2.6)
# Widen the deck gradually ahead of the terminal throat.
fan=np.clip((idx-27800)/300,0,1)
lo[27800:]=np.minimum(lo[27800:],-45*fan[27800:])
hi[27800:]=np.maximum(hi[27800:],np.interp(idx[27800:],[27800,27974,28260],[21,28,121]))
# Filter world coordinates, not the lateral offset: a wide separation
# amplifies every small heading change in the reference line near Shinagawa.

linear=np.arange(N)[:,None]
def eased(path,k):
    slope=(path[-1]-path[0])/(N-1)
    return np.column_stack([smooth(v,k) for v in (path-linear*slope).T])+linear*slope
blend=np.clip(idx/65,0,1)*np.clip((N-1-idx)/60,0,1)
# Kawasaki's island follows the filtered alignment. Shimbashi needs
# its fixed 12.8 m offset through the full length of both platform edges.
offset[26150:27030]=np.interp(idx[26150:27030],[26150,26396,26806,27029],
    [offset[26150],12.8,12.8,offset[27029]])
offset[26110:27070]=smooth(offset,39)[26110:27070]

rough=q+normal*offset[:,None]
filtered=eased(rough,43)
# Broaden the smoothing only on the interstation down road.
t=np.clip(np.minimum(idx-14600,21350-idx)/240,0,1)
filtered+=(eased(rough,69)-filtered)*(t*t*(3-2*t))[:,None]
for start,end in [(26190,26990),(28297,28700)]:
    u=np.clip(np.maximum(start-idx,idx-end)/75,0,1)
    blend*=u*u*(3-2*u)
offset=np.maximum(3.65,offset+blend*((filtered-rough)*normal).sum(1))
hi=np.maximum(hi,offset+2.6)
# Match the last Yokohama vertex and tangent before easing into map data.
join=np.loadtxt(root.parent/'M453/D/TD.csv',delimiter=',')[-2:,1:3]
td=np.c_[q+normal*offset[:,None],z]
distance=idx[:65,None]
weight=distance/64
td[:65,:2]+=(eased(td[:,:2],17)[:65]-td[:65,:2])*np.clip((64-distance)/24,0,1)
td[:65,:2]+=(join[1]+distance*(join[1]-join[0])-td[:65,:2])*(1-weight)**2*(1+2*weight)
offset[:65]=((td[:65,:2]-q[:65])*normal[:65]).sum(axis=1)
track(td,True,chainage=0)
np.savetxt(root/'TD.csv',td,delimiter=',')
assert offset.min()>=3.65 and np.diff(axis).min()>0
right=side(main)
platforms=[(1295,1510,13.9,8),(1295,1510,30,8),(3514,3729,13.6,7),(6808,7023,-11,8),(10051,10186,-25.6,8.8),(10025,10240,-10,8),(9945,10275,6.65,9.95),
                (13969,14180,-10,8),(13969,14180,-22,7),
                (17092,17307,-10,8),(19134,19349,-10,8),
                (22420,22655,-11,7),(22412,22647,-28,8),
                (23765,24000,-23,7),(23765,24000,-9,5),
                (25230,25465,-11,7),(25230,25465,-26,8),
                (26436,26766,6.4,9.44),(26503,26738,-12,7),(26484,26719,-28,9),
                (27530,27765,-25,8),(27592,27827,-10,6),
                (28300,28630,6.4,9.44),(28300,28630,23.4,9.44),
                (28355,28590,-10,6),(28355,28590,-28,7),(28260,28660,41.4,9.4),(28260,28660,58.4,9.4)]
from m4524_shinagawa import build as shinagawa, YARD
lo[21450:22000]=np.minimum(lo[21450:22000],-59)
hi[21350:22250]=np.maximum(hi[21350:22250],offset[21350:22250]+80)
from m4514_traffic import align,export,TAKANAWA_SPAN
routes=list(align(traffic_segments,main,right,offset,platforms))
from m4532_bridges import map_jk, approach_edges
map_jk(routes,ways,poly,project,main,right,offset)
join_routes(routes,main,right)
export(routes,Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/NorthTraffic.bin'))
from m4525_keihin import export as export_keihin
from m4525_keihin import export_approaches
export_approaches(Path("Packages/TrainSimKit/Sources/TrainSimGraphics/Resources"))
export_keihin(Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources'))
from m4527_corridor import express, turnout
fast_roads=express(ways,poly,project,main,right,offset,hi,contacts,track,strip)
if traffic_only:sys.exit(0)
import m4541_higashi as hk
jh_paths=yokohama(ways,poly,project,main,right,routes,hi,contacts,piers,track)
hk.throat(jh_paths,routes[1][2],track)
tsurumi_terminal(main,right,ways,poly,project)
import m4542_tsurumi
m4542_tsurumi.build(ways,poly,project,main,right,routes,contacts,track)
import m4534_kamata as kamata
kamata_roads=kamata.layout(routes)
kamata.sidings(main,right,kamata_roads,contacts,track)
terminal(main,right,ways,poly,project,lo,contacts,track,block,steel)
supports(piers,main,td,routes,right,block,cement)
# East Kanagawa storage fan, respecting the platform and running lines.
for way,(a,tags) in ways.items():
    if tags.get('railway')!='rail' or tags.get('service') not in ('yard','siding') or len(a)<2:continue
    xy=poly(a)
    j,x=project(xy)
    if j.max()<1510 or j.min()>2150 or x.max()<20 or x.min()>82:continue
    d=arc(xy)
    xy=interp(np.linspace(0,d[-1],int(d[-1]/2)+2),d,xy)
    j,x=project(xy)
    if way in hk.FAN:
        xy=hk.yard_entry(xy,j,x,routes[1][2])
        j,x=project(xy)
    ok=(j>=1510)&(j<=2160)&(x>20)&(x<84)
    for k,start,path,off in routes:
        if start==0 and way not in hk.FAN:ok &= abs(x-off[j.clip(0,len(off)-1)])>3.35
    ids=np.flatnonzero(ok)
    for run in np.split(ids,np.flatnonzero(np.diff(ids)>1)+1):
        if len(run)<6:continue
        js=j[run]
        row=np.c_[xy[run],z[js]]
        track(row,True,chainage=js)
        if way in hk.STOPS and run[-1]==len(j)-1:hk.stop(row)
        np.maximum.at(hi,js,x[run]+2.35)
        order=np.argsort(js)
        for pos in range(1544,2160,40):
            if js.min()<=pos<=js.max():contacts.setdefault(pos,[]).append(np.interp(pos,js[order],x[run][order]))

# Keep the baked PLATEAU footprint independent of commuter platform widths.
atlas_hi=hi.copy()
for name,_,_,bound in align(traffic_segments,main,right,offset,platforms,atlas_boundary=True):
    if name=="JK-":
        atlas_hi[:4100]=np.maximum(atlas_hi[:4100],bound[:4100]+2.4)
        break
for key,a,p,x in routes:
    j=np.arange(a,a+len(p))
    sample=np.unique(np.r_[np.arange(0,len(p),2),len(p)-1])
    track(p[sample],True,chainage=j[sample])
    lo[j]=np.minimum(lo[j],x-2.4)
    hi[j]=np.maximum(hi[j],x+2.4)
    for i in np.flatnonzero((j-24)%40==0):
        if p[i,2]-z[j[i]]<.1:contacts.setdefault(j[i],[]).append(x[i])
    if key.startswith('JK'):
        approach_edges(p,main,key)
        if key=="JK+":
            # One continuous slab between the two parallel deck strips.
            seg=slice(JK[key][0],JK[key][-1]+1)
            mate=next(row[2] for row in routes if row[0]=="JK-")
            for depth,colour in ((.48,0x0a70685f),(1.56,cement)):
                ribbon(p[seg]-[0,0,depth],mate[seg]-[0,0,depth],colour)
        spans=[(JK[key][0],JK[key][-1])]
        if key=='JK+':spans.append(TAKANAWA_SPAN)
        for start,end in spans:
            strip(p[start:end+1],0,1.83,-.46,cement,1.1)
            for i in range(start+20,end,32):
                if start==JK[key][0] and i<JK_DECK:continue
                h=p[i,2]-z[i]
                others=[abs(x[i]-off[i-origin]) for k,origin,_,off in routes
                        if k!=key and 0<=i-origin<len(off)]
                if start==JK[key][0] and h>9 and min(abs(x[i]),abs(x[i]-offset[i]))<3.25:
                    # A portal crosses the ground pair where the centre pier would foul JT.
                    west,east=-3.2,offset[i]+3.2
                    for edge in (west,east):
                        block(main[i]+right[i]*edge-[0,0,1],right[i],1.15,1.36,h-1.25,cement)
                    block(main[i]+right[i]*(west+east)/2+[0,0,h-2.25],right[i],east-west+1.4,1.4,.72,cement)
                elif h>2 and min(abs(x[i]),abs(x[i]-offset[i]),*others)>3:
                    block(p[i]-[0,0,h+1],right[i],1.1,1.1,h-.4,cement)
                elif h>9 and (start,end)==TAKANAWA_SPAN:
                    # Span the two ground tracks where a centre pier would
                    # stand on a running road. Keep the soffit above the OCS.
                    below=[off[i-origin] for k,origin,path,off in routes if k.startswith('JY')]
                    west,east=min(below)-3.2,max(below)+3.2
                    if east>routes[1][3][i]-2.6:east=routes[1][3][i]+3.1
                    if east>-2.6:east=-2.6
                    for u in (west,east):
                        assert min(abs(u),abs(u-routes[1][3][i]),*(abs(u-v) for v in below))>2.45
                        block(main[i]+right[i]*u-[0,0,1],right[i],1.12,1.35,h-1.2,cement)
                    block(main[i]+right[i]*(west+east)/2+[0,0,h-2.25],right[i],east-west+1.5,1.4,.76,cement)
            for i in range(start+24,end,40):
                if p[i,2]-z[i]<.1:continue
                foot=p[i]+right[i]*(-2.15 if key=='JK+' else 2.15)
                lateral=(foot-main[i])@right[i]
                if min(abs(lateral),abs(lateral-offset[i]))<1.95:continue
                if any(abs(lateral-off[i-origin])<1.85 and abs(p[i,2]-other[i-origin,2])<5
                       for k,origin,other,off in routes if k!=key and 0<=i-origin<len(other)):continue
                block(foot,right[i],.18,.18,6.2,steel)
                block((foot+p[i])*0.5+[0,0,6.1],right[i],2.25,.12,.12,steel)
                block(p[i]+[0,0,5.1],right[i],.055,.055,1,wire)
from m4536_tamachi import deck as tamachi_deck, switches as tamachi_switches
tamachi_deck(routes[0][2])
tamachi_switches(main,right,routes)
approach_exits=crossing(ways,poly,project,main,right,offset,routes,lo,hi,contacts,track,strip,side,block)
from m4515_yard import roads,build as build_yard
yard=list(roads(ways,poly,project,main,right,offset))
# Match the four station leads to the first mapped yard vertices.
entries=sorted((p for j,x,p in yard if j[0]<=22066 and x[0]<43),key=lambda p:(p[0]-main[22065])@right[22065])
assert len(entries)==4
from m4524_shinagawa import roads as station_roads
station_fan=station_roads(offset)
for i,branch in enumerate(entries):
    start=main[21920]+right[21920]*YARD[i]
    end=branch[0]
    length=np.linalg.norm(end-start)
    tangent=branch[1]-end
    t=np.linspace(0,1,75)[:,None]
    incoming=start-(main[21919]+right[21919]*station_fan[7+i][21919])
    lead=start+(end-start)*(3-2*t)*t*t+length*t*(1-t)*((1-t)*incoming/np.linalg.norm(incoming)-t*tangent/np.linalg.norm(tangent))
    j,x=project(lead[:,:2])
    yard.append((j,x,lead))
# Maintenance access beside the up road, clear of the storage roads.
access=main[21945:22236:2]+right[21945:22236:2]*5.7
strip(access,0,1.32,-.39,0x0b8b8983,.2)
for sign in (-1,1):strip(access,sign*1.31,.07,-.31,0x0babaaa2,.16)
for i in [21970,22024,22093,22170]:
    u=right[i]
    base=main[i]+u*8.1-[0,0,.51]
    block(base,u,1.5,2.8,.26,cement)
    for delta in [-.62,.62]:
        box=base+np.r_[vec[i],0]*delta+[0,0,.26]
        block(box,u,.86,1.13,1.4,0x13989c97)
        block(box+[0,0,1.4],u,.98,1.22,.075,0x13696f72)
        for h in (.35,.43,.51):block(box-u*.435+[0,0,h],u,.02,.64,.03,steel)

from m4530_stations import keikyu, overhead, edges as platform_edges, furniture, hall
kk_left,kk_right=keikyu(main,ways,poly,project,track)
build_yard(yard,hi,contacts,track,boxes,side)
import m4535_oi as oi
oi_roads,oi_parked=oi.depot(ways,poly,project,main,right,lo,track)
oi.export(oi_parked)
from m4515_yard import facilities
facilities(main,right,offset,yard,contacts,block,boxes,strip)
lo=smooth(np.minimum.reduce([np.roll(lo,j) for j in range(-6,7)]),12)
hi=smooth(np.maximum.reduce([np.roll(hi,j) for j in range(-6,7)]),12)
photo_hi=hi.copy()
photo_hi[1000:4050]=smooth(np.maximum.reduce([np.roll(atlas_hi,j) for j in range(-6,7)]),12)[1000:4050]
from m4513_geometry import relief,crossings
street=np.interp(idx[25100:],[25100,26000,N-1],[1.1,7.6,8.1])
floor=z-np.r_[np.full(25100,1.1),street]
ground_delta=relief(main,right,lo,hi,floor)
def landscape(a,b,colour):
    j=np.unique(np.r_[np.arange(a,b,10),b])
    for x in range(-320,321,10):
        edge=main[j]+right[j]*x
        edge[:,2]=floor[j]+ground_delta(j,x)
        if x>-320:ribbon(previous,edge,colour)
        previous=edge
for a,b in [(0,7578),(7706,10740),(11180,25100)]:
    r=slice(a,b+1)
    landscape(a,b,0x02828b64)
    ribbon(main[r]+right[r]*lo[r,None]-[0,0,.56],main[r]+right[r]*hi[r,None]-[0,0,.56],0x0a70685f)
# Raised multi-track deck and streets below in the Shimbashi–Tokyo corridor.
r=slice(25100,N)
landscape(25100,N-1,0x02777a72)
edges=[main[r]+right[r]*u[r,None]-[0,0,.56] for u in (lo,hi)]
ribbon(*edges,0x0a70685f)
for edge,sign in zip(edges,(-1,1)):
    # Parapet with coping, longitudinal steel fascia and safety rail.
    u=right[25100:]*sign
    ribbon(edge-[0,0,1.1],edge+[0,0,.72],cement)
    for h,width,depth,color in ((.72,.17,.11,cement),(-.18,.2,.23,0x13526062),
                                (-1.05,.2,.14,steel),(1.41,.035,.06,steel),(1.1,.025,.05,steel)):
        top=edge+[0,0,h]
        ribbon(top-u*width,top+u*width,color)
        for x in (-width,width):
            ribbon(top+u*x,top+u*x-[0,0,depth],color)
    boxes(edge[::3]+[0,0,.72],u[::3],.07,.07,.7,steel)
    boxes(edge[::4]-[0,0,1.08],u[::4],.24,.14,.85,steel)
underpasses=[]
for j in range(25300,N,22):
    d=street[j-25100]
    # Crosshead tying the pier row to the underside of the deck.
    block(main[j]+right[j]*(lo[j]+hi[j])/2-[0,0,1.94],right[j],hi[j]-lo[j],2.25,.68,cement)
    if j<=26766:continue
    for x in np.arange(lo[j]+2,hi[j]-1,9):
        block(main[j]+right[j]*x-[0,0,d],right[j],1.7,2,d-.6,cement)

assert len(river_tracks)==4
tsurumi(main,right,td,routes,strip,block,boxes,cement,river_tracks)
# Tama River, separate girder spans and floodplain.
river=main[10740:11181]
strip(river,0,360,-7.4,0x1a498795)
for bank in (river[:100],river[-100:]):
    strip(bank,0,360,-6.9,0x02829258)
bank_rng=np.random.default_rng(459)
paint=0x13657b70
for center,half in kamata.bridge_axes(routes,offset):
    deck=river+right[10740:11181]*center[:,None]
    strip(deck,0,5.9,-.5,paint,1.45)
    for x in (-5.7,5.7):
        strip(deck,x,.12,.72,paint,1.3)
    for edge in (-5.72,5.72):
        strip(deck,edge,.04,1.26,steel,.08)
        boxes(deck[::3]+side(deck)[::3]*edge+[0,0,.7],side(deck)[::3],.09,.09,.56,steel)
    # Three 53.7 m through spans. Place bearings on shared pier caps.
    def node(t,x,h):
        i=int(t)
        return deck[i]+(deck[i+1]-deck[i])*(t-i)+right[10740+i]*x+[0,0,h]
    for i in [0,35,70,105,139,193,246,300,335,370,405,440]:
        block(deck[i]-[0,0,8],right[10740+i],9,2.1,5.6,cement)
        block(deck[i]-[0,0,2.4],right[10740+i],11,2.7,.46,cement)
    for span in range(3):
        prev=None
        for k in range(9):
            t=139+53.7*(span+k/8)
            h=8.2+1.4*np.sin(k*np.pi/8)
            top=[node(t,x,h) for x in (-5,5)]
            foot=[node(t,x,-.3) for x in (-5,5)]
            beam(*top,.28,.38,paint)
            for n in range(2):
                beam(foot[n],top[n],.32,.36,paint)
                block(top[n]-[0,0,.45],right[10740+int(t)],.4,.78,.66,paint)
                if prev:
                    beam(prev[n],top[n],.39,.42,paint)
                    beam(prev[1-n],top[n],.13,.14,paint)
                    if k<=4:beam(prev[n],foot[n],.26,.28,paint)
                    else:beam(last[n],top[n],.26,.28,paint)
            if k in (0,4):
                for x in (-half[int(t)],half[int(t)]):
                    beam(node(t,x,5.1),node(t,x,h),.06,.06,wire)
            prev,last=top,foot
for bank,sign in [(river[:100],1),(river[-100:][::-1],-1)]:
    slope=bank.copy()
    slope[:,2]+=np.interp(np.arange(100),[0,14,20,48,93,99],[-4,-2,-2,-6.8,-6.8,-7.5])
    strip(slope,0,350,0,0x0278874b)
    strip(slope[14:21],0,350,.04,0x0bafa894)
    for i in range(24,85,4):
        for x in (-1,1):
            u=right[10740 if sign==1 else 11180]
            tree(slope[i]+u*x*(40+i%7)-[0,0,.4],u,bank_rng.uniform(3,7),bank_rng)
# Tie the bridge ends into the banks, including the far abutment.
for j,h in [(7578,6),(7706,6),(10740,7.4),(11180,7.4)]:
    block(main[j]-[0,0,h+.15],right[j],160,2.5,h-1,0x0b99958b)
    for x in (-32,32):
        block(main[j]+right[j]*x-[0,0,h],right[j],18,14,h-1.12,0x026d804e)
# Continuous maintenance trough alongside the up road.
for start,end in ((1,7578),(7706,9945),(10275,10740),(11180,21590),(21920,26436),(26766,28300)):
    path=main[start:end:3]
    strip(path,-1.68,.12,-.26,0x0b929088,.32)
    strip(path,-1.68,.082,-.254,0x13595a57)
# Irregular green strips at the ballast boundary. Keep the deck and stations clear.
verge_trees=[]
rng=np.random.default_rng(458)
for flank in (-1,1):
    for j in range(520,21000,17):
        if 7540<j<7740 or 10720<j<11200 or any(a-35<j<b+35 for a,b,_ in [(9945,10275,1),(21590,21920,-1)]):continue
        if rng.random()<.4:continue
        gap=(hi[j] if flank>0 else -lo[j])+rng.uniform(3.8,7.4)
        h=rng.uniform(2.8,7.2)
        base=main[j]+right[j]*gap*flank-[0,0,1.12]
        verge_trees.append((j,gap*flank))
        tree(base,right[j],h,rng)
# Plate girder stiffeners, maintenance rails and parapets.
for start,end,edgesX in [(7578,7706,(-2.2,6.5))]:
    bridge=main[start:end+1]
    for x in edgesX:
        strip(bridge,x,.045,1.28,0x134c645f,.08)
        strip(bridge,x,.035,.94,0x134c645f,.05)
        posts=bridge[::3]
        boxes(posts+side(posts)*x-[0,0,.5],side(posts),.105,.115,1.8,0x13557268)
# Hang the contact wire from roof brackets within station limits.
stops=[(9945,10275,1),(21590,21920,-1),(26436,26766,1),(28300,28630,1)]
# Cluster only tracks on the same deck. A rail outside the pair must not
# inherit a post from a narrower portal sitting on its centreline.
for j in range(24,N,40):
    if oi.A<=j<=oi.B:
        # Keep the island clear of gantry legs.
        edges=[x[j] for k,a,p,x in routes if k.startswith('JK')]
        gantry(main,right,j,[*edges,0.,offset[j]],min(edges)-2.6,offset[j]+2.5)
        continue
    if 13969<=j<=14180:
        for road in (kamata_roads[0],kamata_roads[2],kamata_roads[3]):
            block(main[j]+right[j]*road[j]+[0,0,5.1],right[j],.06,.07,1.13,wire)
        gantry(main,right,j,[0.,offset[j]],kamata_roads[3][j]/2,offset[j]+2.45)
        continue
    if 10879<=j<=11040 or 21408<=j<21590:continue
    platform=next((sgn for a,b,sgn in stops if a<=j<=b),0)
    if platform:
        block(main[j]+right[j]*(1.12*platform)+[0,0,5.46],right[j],2.5,.12,.1,steel)
        block(main[j]+[0,0,5.1],right[j],.06,.07,.36,wire)
        continue
    wires=sorted([0.,offset[j]]+contacts.get(j,[]))
    groups=[]
    for x in wires:
        if groups and x-groups[-1][-1]<.85:continue
        if not groups or x-groups[-1][-1]>9:groups.append([])
        groups[-1].append(x)
    if 28020<=j<28300:
        groups=[list(x for x in wires if -2<x<32)]+[g for g in groups if max(g)<-2]
    for group in groups:
        left,end=group[0]-2.45,group[-1]+2.45
        if 28020<=j<28300 and 0 in group:end=34
        if JK["JK+"][0]<=j<=JK["JK+"][-1] and any(left-2.3<x[j]<end+2.3 and path[j,2]-z[j]>.1 for k,_,path,x in routes if k.startswith("JK")):
            for x in group:
                block(main[j]+right[j]*x+[0,0,5.1],right[j],.06,.07,1.14,wire)
            continue
        # Avoid trusses and feet passing through the rising JK deck.
        if TAKANAWA_SPAN[0]<=j<=TAKANAWA_SPAN[1]:
            upper=routes[0][3][j]
            h=routes[0][2][j,2]-z[j]
            if h>0.1 and left-2.4<upper<end+2.4:
                # Use narrow suspended wire supports below the bridge.
                for x in group:
                    block(main[j]+right[j]*x+[0,0,5.1],right[j],.06,.07,1.14,wire)
                continue
        gantry(main,right,j,group,left,end)
shinagawa(main,right,vec,offset)
# Both views draw the very same JO station in world coordinates.
from m4524_profile import P as jo, U as jo_side, D as jo_down, gap as jo_gap, fast, v as jo_vec
from m4522_shinagawa import platforms as jo_platforms, fan as jo_fan
jo_platforms(jo,jo_side,jo_vec)
# Join the two flyovers to the common station model at its first vertex.
for k,path in enumerate((jo,jo_down,fast-side(fast)*2.2,fast+side(fast)*2.2)):
    prev,start=approach_exits[k]
    end=path[24200]
    length=np.linalg.norm(end-start)
    t=np.linspace(0,1,int(length)+1)[:,None]
    link=start+(end-start)*t*t*(3-2*t)+length*t*(1-t)*(
        (1-t)*(start-prev)/np.linalg.norm(start-prev)-t*(path[24201]-end))
    track(link,True,standard=k>=2)

for l in range(24200,25100,100):
    jo_fan(jo,jo_side,jo_gap,fast,l,l+100)
    for path in (jo,jo_down):
        track(path[l:l+101],True,chainage=l)

# Tokyo 8/9 and the adjacent Shinkansen tracks
# Visual leads from the through lines to Tokyo platforms 8 and 9.
leads={}
for start,goal in ((28097,12.8),(28130,17)):
    t=np.clip((idx[start:]-start)/(28300-start),0,1)
    if goal==12.8:
        lateral=goal*t*t*(3-2*t)
    else:
        # Match the entering down road's tangent while avoiding the
        # overshoot caused by following track 10 into the platform fan.
        slope=(offset[start+1]-offset[start-1])/2
        lateral=offset[start]+(goal-offset[start])*t*t*(3-2*t)+slope*(28300-start)*t*(1-t)**2
        assert np.min(np.diff(lateral))>=-1e-6
        assert np.min(offset[start:]-lateral)>-.01
    leads[goal]=np.interp(idx,idx[start:],lateral)
    lead=main[start:]+right[start:]*lateral[:,None]
    track(lead,True,chainage=start)
    for j in range(28024,28300,40):
        if j>=start and min(lateral[j-start],abs(offset[j]-lateral[j-start]))>1:
            block(lead[j-start]+[0,0,5.1],right[j],.07,.08,1.25,wire)
    # Locate the frog from the two centrelines. Keep guard rails below
    # running height and flare both ends away from the adjacent stock rail.
    base=main[start:] if goal==12.8 else td[start:]
    sign=1 if goal==12.8 else -1
    separation=sign*(lateral-(0 if sign==1 else offset[start:]))
    frog=int(np.flatnonzero(separation>=2*HALF_SPACING)[0])
    assert 5<frog<28300-start-5
    for road,direction in [(base,-sign),(lead,sign)]:
        guard=road[frog-4:frog+5]
        flare=np.array([.09,.015,0,0,0,0,0,.015,.09])[:,None]
        strip(guard,direction*(HALF_SPACING-.115-flare),.031,-.008,rail,.12)
        blade=road[:9]
        gap=np.linspace(.042,.155,len(blade))[:,None]
        strip(blade,direction*(HALF_SPACING-gap),.017,-.012,rail,.1)
    for i in (2,5):
        block(base[i]-[0,0,.124],right[start+i],3.7,.09,.045,0x13473d32)
    motor=base[3]-right[start+3]*sign*1.94
    block(motor-[0,0,.34],right[start+3],.52,1.12,.4,0x1349504d)
    block(motor+[0,0,.06],right[start+3],.56,1.16,.05,0x13dcac34)
    print('Tokyo frog',goal,start+frog,flush=True)
# Scissors south of 7/8 (OSM 192168112, 362230893), plus the 8/9 link.
zero=np.zeros_like(offset)
for a,b,origin,destination in [(28160,28280,leads[12.8],zero),
                               (28174,28296,zero,leads[12.8]),
                               (28191,28299,leads[12.8],leads[17])]:
    transverse=turnout(origin,destination,a,b)
    track(main[a:b+1]+right[a:b+1]*transverse[:,None],True,chainage=a)
# JR East Shinkansen terminal roads: buffers at the Yurakucho end.
express_roads=(35,47.8,52,64.8)
for x in express_roads:
    track(main[28240:]+right[28240:]*x,True,standard=True,chainage=28240)
    block(main[28240]+right[28240]*x,right[28240],2.4,1.8,1.15,cement)
for j in range(28244,N,40):
    gantry(main,right,j,express_roads,32.5,67.2)
# Tokaido Shinkansen approaches from the south, opposite to JR East.
# OSM 203301452/429 supply the last two approach positions.
for start,x,inner,outer in [(27975,15.9,69,86),(27975,20.1,120,103)]:
    j=idx[start:28681]
    t=np.clip((j-start)/(28250-start),0,1)
    center=x+(outer-x)*t*t*(3-2*t)
    for split,end_x in [(start,outer),(28054,inner),(28104,81.8 if x<17 else 107.2)]:
        w=np.clip((j-split)/(28250-split),0,1)
        path=main[j]+right[j]*(center+(end_x-outer)*w*w*(3-2*w))[:,None]
        track(path[split-start:],True,standard=True,chainage=split)
        block(path[-1],right[j[-1]],2.4,1.8,1.15,cement)
for j in range(28264,28680,40):
    gantry(main,right,j,[69,81.8,86,103,107.2,120],67.2,122.2)
# Chuo terminal above the Marunouchi side, extending north only.
upper=main[28334:]+[0,0,8.5]
strip(upper,-36,9,-.55,cement,1.48)
for x in (-42.4,-29.6):
    track(upper+side(upper)*x,True,chainage=28334)
    block(upper[0]+right[28334]*x,right[28334],2.3,1.5,1.15,cement)
for j in range(28340,28700,20):
    block(main[j]-right[j]*42,right[j],1.35,1.35,6.5,cement)
from m4522_shinagawa import signs
platforms.extend([(28250,28670,x,9.4) for x in (75.4,94.5,113.6)])
platforms.append((28355,28610,-36,9.4))
# Island platforms, from OSM footprint spans
for a,b,x,w in platforms:
    if x==94.5:w=13.6
    level=8.5 if a==28355 and x==-36 else 0
    p=main[a:b+1]+[0,0,level]
    if level:
        strip(p,x,w/2,1.1,cement,1.7)
        strip(p,x,w/2,5.8,steel,.25)
        for j in range(5,len(p),12):
            block(p[j]+right[a+j]*x+[0,0,1.1],right[a+j],.54,.54,4.5,cement)
        for sign in (-1,1):strip(p,x+sign*(w/2-.55),.14,1.12,0xd8af46)
        continue
    if a==28300:
        station(main,right,vec,a,b,x,w,None)
        for sign,label in zip((-1,1),(7,8) if x<10 else (9,10)):
            for j in range(a+9,b-4,40):
                signs(main[j]+right[j]*(x+sign*(w/2-1.35))+[0,0,4.08],right[j],np.r_[vec[j],0],label)
    elif a in (9945,26436) and x<10:
        station(main,right,vec,a,b,x,w,{9945:2,26436:2,28300:7}[a],offset if a==9945 else None)
    if a in (9945,26436,28300):
        for sign in (-1,1):
            line=(offset[a:b+1,None]/2+sign*(offset[a:b+1,None]/2-2.63)) if a==9945 else x+sign*(w/2-.92)
            strip(p,line,.022,1.12,0xeee6d9)
    if a==9945:
        for j in range(a+14,b-6,42):
            signs(main[j]+right[j]*(offset[j]-2.98)+[0,0,4.21],right[j],np.r_[vec[j],0],1)
        # Both edges follow the diverging running lines.
        far=offset[a:b+1,None]-1.74
        x=(far+1.68)/2
        w=far-1.68
    rail_island=a not in (9945,10051,26436,28300,28260,28250)
    if rail_island:
        nominal_x,nominal_w=x,w
        x,w=kamata.faces(kamata_roads,x==-22) if a==13969 else oi.island(routes) if a==oi.A else platform_edges(routes,a,b,x,w)
        furniture(p,x,w)
    strip(p,x,w/2,1.1,cement,1.8)
    for sign in (-1,1):
        strip(p,x+sign*(w/2-.54),.14,1.115,0xd8af46)
        strip(p,x+sign*w*.24,w*.24,5.76,0x13898883,.25)
        if a in (22412,22420,23765,25230,26484,26503):
            green=a==22412 or (a in (23765,25230,26484,26503) and ((nominal_x<-17)==(sign>0)))
            strip(p,x+sign*w*.476,.05,5.56,0x86b940 if green else 0x069ec7,.18)
            continue
        strip(p,x+sign*w*.476,.05,5.56,0x86b940 if a==21586 or (a>=22412 and float(np.mean(x))<-17) else 0xf18727 if a in (21590,26436,28300) else 0xe6bd39 if a==10051 else 0x258759 if a==9945 else 0x069ec7,.18)
    if a in (10025,10051,13969,oi.A,22412,22420,23765,25230,26484,26503):
        labels={25230:(1,2) if nominal_x<-17 else (3,4),26484:(6,5),26503:(4,3),22412:(1,2),22420:(3,4),23765:(1,2) if nominal_x<-17 else (3,4),oi.A:(2,1),10025:(4,3),10051:(6,5),13969:(4,3) if nominal_x==-22 else (2,1)}[a]
        for j in range(a+10,b-5,44):
            cx,width=(x[j-a,0],w[j-a,0]) if rail_island else (x,w)
            for sign,label in zip((-1,1),labels):
                signs(main[j]+right[j]*(cx+sign*(width/2-1.2))+[0,0,3.98],right[j],np.r_[vec[j],0],label)
    if rail_island:
        centers,widths=x,w
        x,w=nominal_x,nominal_w
    if a==9945:
        x,w=6.65,8.5
    for j in range(a+4,b,12):
        if a in (1295,3514,6808,13969,oi.A):x,w=centers[j-a,0],widths[j-a,0]
        block(main[j]+right[j]*x+[0,0,1],right[j],.36,.4,4.6,cement)
        block(main[j]+right[j]*x+[0,0,5.25],right[j],w*.92,.35,.3,steel)
        if a>=21586:
            root_post=main[j]+right[j]*x
            block(root_post+[0,0,1.12],right[j],.58,.6,.5,0x0b898783)
            for sign in (-1,1):
                beam(root_post+[0,0,3.87],root_post+right[j]*(sign*w*.29)+[0,0,5.36],.16,.17,steel)
                block(root_post+right[j]*sign*(w/2-.12)+[0,0,.16],right[j],.2,.36,.65,cement)
    if a>=21586:
        for sign in (-1,1):
            strip(p,x+sign*w*.422,.052,5.5,0x13485458,.16)
            strip(p,x+sign*(w/2-.03),.038,.51,0x133c4244,.11)
        # Under-roof service ducts and seams between paving slabs.
        strip(p,x,.31,5.27,0x13545959,.24)
        boxes(p[::4]+side(p)[::4]*x+[0,0,1.102],side(p)[::4],w-1.5,.035,.004,0x0b847f75)
    if a in (1295,3514,6808,13969,oi.A):x,w=centers,widths
    # Continuous roof fascia, light diffusers and platform fascia.
    if a==9945:
        x=(far+1.68)/2
        w=far-1.68
    for sign in (-1,1):
        strip(p,x+sign*(w*.5-.16),.14,1.113,0x0bddd7c7,.06)
        strip(p,x+sign*(w*.5-.045),.016,.86,0x1358595c,.14)
        strip(p,x+sign*w*.32,.075,5.4,steel,.12)
    if a==9945:x,w=6.65,8.5
    for j in range(a+6,b-2,6):
        if a in (1295,3514,6808,13969,oi.A):x,w=centers[j-a,0],widths[j-a,0]
        for sign in (-1,1):
            lamp=main[j]+right[j]*(x+sign*w*.32)
            block(lamp+[0,0,5.2],right[j],.19,2.45,.09,0x08fff1cb)
    # Connect the stairs directly to the overhead halls at Kawasaki and Kamata.
    stair_sites={25230:(25320,25400),26484:(26591,26611),26503:(26591,26611),26436:(26591,26611),22412:(22539,22557),22420:(22539,22557),23765:(23861,23881),oi.A:(19201,19236),9945:(10117,10151),10025:(10117,10151),10051:(10117,10151),13969:(14052,14078)}
    for j in stair_sites.get(a,range(a+42,b-24,95)):
        if a in (13969,oi.A):x=centers[j-a,0]
        if a in stair_sites:
            block(main[j+8]+right[j+8]*x+[0,0,5.37],right[j+8],3.1,3.8,2.12,cement)
        for k in range(24):
            m=j+k*.32
            v=main[int(m)]*(1-m%1)+main[int(m)+1]*(m%1)
            block(v+right[j]*x+[0,0,1.1],right[j],2.55,.34,.18*(k+1),0x0b99958b)
            for sign in (-1,1):
                block(v+right[j]*(x+sign*1.3)+[0,0,1.1],right[j],.12,.34,1+.18*k,0x0bbbb8af)
        for k in (-16,18):
            bench=main[j+k]+right[j]*x
            block(bench+[0,0,1.12],right[j],.46,2.8,.34,steel)
            block(bench+[0,0,1.46],right[j],1.1,3,.13,0x315463)
            block(bench+[0,0,1.56],right[j],.13,3,.55,0x355069)
# Train-station footprints in Local/M455/map.json. Widths are limited
# to the JR platforms. Heights are provisional where OSM has no levels.
for envelope in [(25329,-30,40,16,4.4),(25408,-18,32,15,4.2),(22557,-19,49,30,5.1),(23880,-17,40,32,5.1),(14074,-15,36,33,4.6),(1421,22,32,29,4.2),(6902,-6,37,34,4.4),
                 (10146,-9,62,51,7.6),(19227,-11,26,51,24.6)]:
    hall(main,right,vec,*envelope)
# Station concourses and road overpasses
for j,x,w,l in [(17214,-10,29,20),
                    (26610,-12,68,45)]:
    block(main[j]+right[j]*x+[0,0,7.7],right[j],w,l,4.6,cement)
    if j>=21590:
        for k in range(-int(l/2)+1,int(l/2),4):
            block(main[j+k]+right[j+k]*x+[0,0,7.16],right[j+k],w,.42,.56,0x13435155)
        for sign in (-1,1):
            face=main[j]+right[j]*x+np.r_[vec[j],0]*sign*(l/2+.09)
            block(face+[0,0,9],right[j],w,.16,2.32,0x133f5664)
            block(face+[0,0,11.32],right[j],w,.62,.17,steel)
            for y in np.arange(-w/2,w/2,2.4):
                block(face+right[j]*y+[0,0,9],right[j],.12,.26,2.32,cement)
    for k in range(-int(l/2)+2,int(l/2),4):
        block(main[j+k]+right[j+k]*x+[0,0,9],right[j+k],w+.2,3.5,2,0x4c5965)
mapped_crossings=[]
for key,(a,t) in ways.items():
    kind=t.get('highway')
    if kind not in ('primary','secondary','tertiary','trunk','motorway','residential','footway','pedestrian','unclassified'):continue
    points=poly(a)
    i,u=project(points)
    if i.max()<2 or min(u)>0 or max(u)<0:continue
    for at,center,along in crossings(q,points,max(0,i.min()-40),i.max()+40):
        j=round(at)
        if abs(along@normal[j])<.36:continue
        elevated=t.get('bridge') in ('yes','viaduct')
        if not elevated and (j<25800 or kind in ('footway','pedestrian') or t.get('tunnel')=='yes'):continue
        if any(abs(j-other)<4 and abs(axis@along)>.96 for other,axis in mapped_crossings):continue
        if 7578<j<7706 or 10740<j<11180:continue
        width=3 if kind in ('footway','pedestrian') else 6 if kind in ('residential','unclassified') else 10
        span=min(115,max(34,(max(-lo[j],hi[j])+6)/abs(along@normal[j])))
        across=np.r_[along[1],-along[0],0]
        travel=np.r_[along,0]
        # Road soffits must clear the highest deck, even on oblique crossings.
        top=z[j]
        if elevated:
            for _,start,path,_ in routes:
                if not start<=j<start+len(path):continue
                near=path[max(0,j-start-130):j-start+131]
                under=np.abs((near[:,:2]-center)@across[:2])<width/2+4
                if under.any():top=max(top,near[under,2].max())
            for point,_,_,pos,_ in piers:
                if abs(j-pos)<105 and abs((point[:2]-center)@across[:2])<width/2+20:
                    top=max(top,point[2])
        mid=np.r_[center,top+8.1 if elevated else floor[j]+.06]
        if elevated:
            block(mid,across,width,span*2,1.1,cement)
            for sign in (-1,1):
                edge=mid+across*sign*(width/2-.12)
                block(edge+[0,0,1.1],across,.24,span*2,.81,cement)
                block(edge+[0,0,2.15],across,.09,span*2,.08,steel)
                for l in np.arange(-span,span,3):
                    block(edge+travel*l+[0,0,1.91],across,.09,.09,.27,steel)
                foot=mid+travel*sign*(span-2)
                if min(np.linalg.norm(v[max(0,j-130):j+131,:2]-foot[:2],axis=1).min() for v in (main,td))>width/2+3:
                    height=mid[2]-floor[j]+.45
                    block(foot-[0,0,height],across,width*.72,1.55,height,cement)
        else:
            block(mid,across,width,span*2,.06,0x1d515558)
            if 25800<=j<=26880:
                underpasses.append((j,center,across[:2],width))
                for sign in (-1,1):
                    curb=mid+across*sign*(width/2-.52)
                    block(curb+[0,0,.06],across,1,span*2,.16,0x0b999791)
                    block(curb-across*sign*.72+[0,0,.064],across,.10,span*2,.01,0x1ddad7c7)
                for k in range(-int(span)+3,int(span)-2,6):
                    block(mid+travel*k+[0,0,.064],across,.12,2.8,.01,0x1de7e1cb)
        mapped_crossings.append((j,along))
        print('Mapped crossing',j+17541,kind,elevated,flush=True)
# Test each column against oblique streets, including both carriageways.
for j in range(25300,26767,22):
    d=street[j-25100]
    for x in np.arange(lo[j]+2,hi[j]-1,9):
        cap=main[j]+right[j]*x
        if any(abs(j-at)<120 and abs((cap[:2]-origin)@axis)<width/2+2
               for at,origin,axis,width in underpasses):
            continue
        block(cap-[0,0,d],right[j],1.7,2,d-1.94,cement)
        block(cap-[0,0,2.52],right[j],3.45,2.12,.6,cement)
        block(cap-[0,0,d],right[j],2.18,2.4,.56,0x0b737575)
        block(cap-[0,0,1.26],right[j],1.38,1.6,.26,steel)
# Continuous edge girders with stiffeners across road openings.
for edge in (lo,hi):
    path=main[25800:26767]+right[25800:26767]*edge[25800:26767,None]
    strip(path,0,.18,-1.12,0x13445b61,1.22)
    strip(path,0,.34,-2.34,steel,.1)
    boxes(path[::3]-[0,0,2.34],right[25800:26767:3],.56,.12,1.22,steel)
# Retain measured LOD2 walls and roofs. Project the existing tiled facade
# in metres; no photographic imagery is embedded from the CityGML archive.
import m4529_surfaces as appearance
city=appearance.city
models=np.split(city['faces'],city['ends'][:-1])
centers=np.array([m.reshape(-1,3).mean(0)[:2] for m in models])
station,across=project(centers)
occupied=np.zeros((N,361),bool)
def reserve(start,end,left,right):
    occupied[max(0,int(start)-1):min(N,int(end)+2),
             max(0,int(left)+179):max(0,int(right)+182)]=True
covered=[]
photo_count=0
face_start=0
for m,j,x in zip(models,station,across):
    base=face_start
    face_start+=len(m)
    if abs(x)>400 or (j==0 and (m[0,0,:2]-q[0])@vec[0]<-350):continue
    if j==N-1:
        ahead=(m[0,0,:2]-q[-1])@vec[-1]
        if not 0<ahead<850 or abs(x)<55:continue
    xyz=m.reshape(-1,3)
    left,bottom=xyz[:,:2].min(0)
    east,top=xyz[:,:2].max(0)
    ii,xx=project(xyz[:,:2])
    m[:,:,2]+=ground_delta(j,x)+floor[j]-.2-m[:,:,2].min()
    if j<1600 and (xx>=kk_left[ii]).any() and (xx<=kk_right[ii]).any():continue
    if overhead(j,x,m) and not ((xx<lo[ii]-1).all() or (xx>hi[ii]+1).all()):
        # Preserve the original upper envelope and project the lower storeys
        # onto the concourse deck, leaving wire and vehicle clearances.
        low=m[:,:,2].min()
        deck=z[ii].max()+7.85
        roof=max(deck+3,m[:,:,2].max())
        m[:,:,2]=deck+(m[:,:,2]-low)*(roof-deck)/np.ptp(m[:,:,2])
        print('Station envelope',j,round(x,1),len(m))
        selected=appearance.surfaces(m,base,np.ones_like(xx),xx-photo_hi[ii]-1,z[ii],'jt')
    else:
        selected=appearance.surfaces(m,base,lo[ii]-1-xx,xx-photo_hi[ii]-1,z[ii],'jt')
    if selected is None:continue
    m,paint=selected
    reserve(ii.min(),ii.max(),xx.min(),xx.max())
    covered.append((left,bottom,east,top))
    photo_count+=city_facade(m,j,z[j],base,paint)
appearance.finish('jt')
covered=np.array(covered)
print('LOD2',len(covered),'photo triangles',photo_count,flush=True)
buildings=[(poly(a),t) for a,t in ways.values() if 'building' in t and len(a)>=4]
ii,uu=project(np.array([p.mean(0) for p,t in buildings]))
for (p,t),j,x in zip(buildings,ii,uu):
    if 10840<j<11080 or not 300<j<N-1 or abs(x)>260:continue
    w,l=np.clip(np.ptp(p@np.array([normal[j],vec[j]]).T,axis=0)*.76,4,65)
    if lo[j]-5-w/2<x<hi[j]+5+w/2:continue
    if kk_left[j]-w/2<x<kk_right[j]+w/2:continue
    if len(covered):
        cx,cy=p.mean(0)
        a,b,c,d=covered.T
        if ((a<cx+w*.35)&(c>cx-w*.35)&(b<cy+l*.35)&(d>cy-l*.35)).any():continue
    levels=t.get('building:levels','')
    h=3.1*min(30,int(levels) if levels.isdigit() else 2+int(w/9)+j%3)
    if 10740<j<11180 and abs(x)<48:continue
    base=main[j]+right[j]*x+[0,0,ground_delta(j,x)]-[0,0,street[j-25100]+2 if j>=25100 else 3]
    reserve(j-l/2,j+l/2,x-w/2,x+w/2)
    # Use tiled station-area facades on OSM fallback buildings too.
    block(base,right[j],w,l,h+3,steel)
    kind=facade_kind(j+round(x*10)) if h>=13 else 23
    uv=parts[-1][2:,:,3].reshape(4,6)
    for k,width in enumerate((w,l,w,l)):
        u1=min(4095,round(max(1,width/(13 if kind!=23 else 9))*256))
        v1=round((h+3)/12*256)
        uv[k]=(kind<<24)|np.array([0,u1,u1+(v1<<12),0,u1+(v1<<12),v1<<12])
    block(base+[0,0,h+3],right[j],w+.2,l+.2,.38,steel)
    if abs(x)<105 and l>8 and w>6:
        face=base-right[j]*np.sign(x)*w/2
        trim=(0x13a89a88,0x13515c63,0x13c0bdb4)[j%3]
        block(face+[0,0,3.5],right[j],1.6,l*.92,.24,trim)
        if j%4!=0 and h<32:
            for floor in range(6,int(h+2),3):
                block(face+[0,0,floor],right[j],1.1,l*.96,.21,trim)
                block(face-right[j]*np.sign(x)*.49+[0,0,floor+.2],right[j],.12,l*.96,.72,trim)
        else:
            for y in (-.46,0,.46):
                block(face+np.r_[vec[j],0]*y*l,right[j],.65,.42,h+3,trim)
    if h>12:block(base+[0,0,h+3.38],right[j],w*.28,l*.34,2.6,cement)
# Reserve mapped footprints before placing street trees or service roads.
from m4512_streets import margins
street_rng=np.random.default_rng(4512)
depth=np.r_[np.full(25100,1.1),street]
def vacant(j,x,padding):
    rows=np.asarray(j,dtype=int)
    cols=np.rint(x+180).astype(int)
    free=(cols>padding)&(cols<360-padding)
    for delta in (-padding,0,padding):
        for shift in (-padding,0,padding):
            free &= ~occupied[np.clip(rows+delta,0,N-1),np.clip(cols+shift,0,360)]
    return free

# Reserve the existing ballast-side trees before extending the mapped street layer.
for j,x in verge_trees:
    reserve(j-1,j+1,x-1,x+1)
road_count=0
plant_count=0
widths={'primary':10,'secondary':9,'tertiary':7,'residential':5,'unclassified':5,'service':3.6}
for key,(a,t) in ways.items():
    width=widths.get(t.get('highway'))
    if not width or len(a)<2 or t.get('bridge')=='yes' or t.get('tunnel')=='yes':continue
    points=poly(a)
    if points[:,1].max()<q[:,1].min()-200:continue
    dist=arc(points)
    if dist[-1]<6:continue
    xy=interp(np.linspace(0,dist[-1],int(dist[-1]/4)+2),dist,points)
    j,x=project(xy)
    margin=width/2+2
    keep=(j>=15)&(j<N-1)&(abs(x)<145)&((x<lo[j]-margin)|(x>hi[j]+margin))
    # No surface road across the Tsurumi or Tama channel or Keikyu formation.
    keep &= ((j<7570)|(j>7714)) & ((j<10732)|(j>11188))
    keep &= (x<kk_left[j]-margin)|(x>kk_right[j]+margin)
    keep &= vacant(j,x,int(width/2))
    ok=np.flatnonzero(keep)
    for seg in np.split(ok,np.flatnonzero(np.diff(ok)>1)+1):
        if len(seg)<3:continue
        k=j[seg]
        road=np.c_[xy[seg],z[k]-depth[k]+ground_delta(k,x[seg])+.095]
        if np.any(np.linalg.norm(np.gradient(road[:,:2],axis=0),axis=1)<.5):continue
        road_count+=1
        strip(road,0,width/2,0,0x1d515558)
        u=side(road)
        if width>=5:
            for edge1,edge2,color in margins(np.stack([road-u*width/2,road+u*width/2],1)):
                ribbon(edge1,edge2,color)
        if width>=7:
            for side_sign in (-1,1):
                strip(road,side_sign*(width/2+.56),.56,.13,0x0b9d998f,.18)
            for n in range(1,len(road)-1,3):
                strip(road[n:n+2],0,.065,.023,0x1dd8d3bb)
        # Keep the carriageway clear of later planting.
        for row,col in zip(k,np.rint(x[seg]+180).astype(int)):
            r=int(width/2)+2
            occupied[row-r:row+r+1,col-r:col+r+1]=True
print('Urban road sections',road_count,flush=True)
for flank in (-1,1):
    for j in range(21000,N-10,9):
        if street_rng.random()<.35:continue
        edge=hi[j] if flank>0 else lo[j]
        x=edge+flank*street_rng.uniform(4.5,15)
        if not vacant(j,x,3):continue
        origin=main[j]+right[j]*x-[0,0,depth[j]+.08-ground_delta(j,x)]
        h=street_rng.uniform(4,8.5)
        tree(origin,right[j],h,street_rng)
        plant_count+=1
        for along in (-1,1):
            tree(origin+np.r_[vec[j],0]*along*1.4,right[j],street_rng.uniform(1.3,2.4),street_rng)
print('Urban tree groups',plant_count,flush=True)
# Non-drivable continuation beyond Tokyo avoids a visible hard cut at the stop.
d=np.arange(0,701,2)
tail=main[-1]+d[:,None]*np.r_[vec[-1],0]+right[-1]*(-.00024*d*d)[:,None]
strip(tail,0,68,-.55,0x0a70685f,1.4)
strip(tail,0,350,-8.1,0x02777a72)
# Continue the exact endpoints of each route; merge the two inner roads
# into the Ueno-Tokyo pair rather than starting phantom tracks at the stop.
for x in (0,29.8,*express_roads,*(off[-1] for k,_,_,off in routes if k[:2] in ('JK','JY'))):
    taper=np.clip((d-200)/420,0,1)
    dx=x-25.5*taper*taper*(3-2*taper) if x==29.8 else np.full(len(d),x)
    road=tail+side(tail)*dx[:,None]
    road[0]=main[-1]+right[-1]*x
    track(road,True,standard=x>=35)
for x,target in ((12.8,0),(17,29.8)):
    u=d[:101]/200
    road=tail[:101]+side(tail)[:101]*(x+(target-x)*u*u*(3-2*u))[:,None]
    road[0]=main[-1]+right[-1]*x
    track(road,True)
strip(tail+[0,0,8.5],-36,9,-.55,cement,1.48)
for x in (-42.4,-29.6):
    track(tail+side(tail)*x+[0,0,8.5],True)
for j in range(8,len(tail),20):
    u=side(tail)[j]
    for x in (-2.2,32.2):
        block(tail[j]+u*x-[0,0,.56],u,.3,.3,7.5,steel)
    block(tail[j]+u*15+[0,0,6.5],u,34.7,.24,.4,steel)
from rail_equipment import Signal,build
def signals():
    dst=bytearray()
    def emit(buf,points,color,kind=0):
        for p in points:buf.extend(struct.pack('<fffI',*p,color|(kind<<24)))
    def beam(x,h,s,w,height,end,col,kind=0):
        v=[point(x+dx*w,h+dh*height,z) for z in (s,end) for dx,dh in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]]
        for a,b,c,d in [(0,1,2,3),(7,6,5,4)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]:
            emit(dst,[v[a],v[b],v[c],v[a],v[c],v[d]],col,kind)
    for slot,m in enumerate([18400,19500,20600,21700,22800,23900,25000,26100,26900,27400,27820,28700,29800,30900,32000,33100,34200,35300,36400,37500,38300,39000,39465,40300,41200,42100,43000,43750,44315,44950,45500,45850,46180,27794,39438,44283,46145]):
        x,n,dx,dn,z=profile[m-17541,:5]
        def point(u,h,s):return x+dn*u+dx*s,z+h,n-dx*u+dn*s
        if m in (27794,39438,44283,46145):
            build(beam,point,emit,dst,None,None,[],None,{},[],stop=(0,-2.12 if m==39438 else 2.12,1.1))
        else:
            sig=Signal('T','TU',0,-1,'four',0,plate=['4','3','2','1','場','出','1','場','場','出'][slot-23] if slot>=23 else str(8-slot) if slot<8 else str(20-slot) if 11<=slot<20 else '出' if slot in (10,22) else '場',slot=80+slot,centre=4.38)
            build(beam,point,emit,dst,lambda *_:0,lambda *_:0,[],lambda _:['TU'],{('T','TU'):'TU'},[sig])
    return np.frombuffer(dst,'<u4').reshape(-1,3,4)
parts.append(signals())
del nodes,ways,buildings
a=np.concatenate(parts)
parts.clear()
# Screen the provisional train envelope for scenery overlaps, including
# platform edges and viaduct supports. This is a visual regression check.
assert np.all(np.abs(np.diff(arc(q))-1)<.005)
bins=np.empty(len(a),dtype=np.int32)
for start in range(0,len(a),100000):
    v=a[start:start+100000].view('<f4')
    for road in (main,td):
        center=v[:,:,:3].mean(1)
        i,_=project(center[:,[0,2]])
        lateral=(v[:,:,0]-road[i,0,None])*vec[i,1,None]-(v[:,:,2]-road[i,1,None])*vec[i,0,None]
        h=v[:,:,1]-road[i,2,None]
        clash=(i>0)&(i<N-1)&(lateral.min(1)<1.56)&(lateral.max(1)>-1.56)&(h.max(1)>.13)&(h.min(1)<4.3)
        if clash.any():raise ValueError(("track clearance",np.unique(i[clash])[:20],np.unique(a[start:start+len(v)][clash,0,3])))
    bins[start:start+len(v)]=(np.searchsorted(axis,(v[:,:,2]+.65*v[:,:,0]).mean(1))//100).clip(0,N//100)
table=np.r_[0,np.cumsum(np.bincount(bins,minlength=N//100+1))*3]
out=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/Kawasaki.m3pack')
tmp=out.with_suffix('.tmp')
with tmp.open('wb') as f:
    f.write(struct.pack('<4sIII',b'KW01',N,len(a)*3,N//100+1))
    profile.astype('<f4').tofile(f)
    td[:,[0,2,1]].astype('<f4').tofile(f)
    table.astype('<u4').tofile(f)
    order=np.argsort(bins,kind='stable')
    for start in range(0,len(order),100000):
        a[order[start:start+100000]].tofile(f)
assert tmp.stat().st_size==16+44*N+len(table)*4+a.nbytes
tmp.replace(out)
print(out.stat().st_size)
