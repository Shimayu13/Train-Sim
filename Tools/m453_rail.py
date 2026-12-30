"""E.2 railway geometry. Input coordinates are east, north, railhead metres."""
import json
from pathlib import Path
import numpy as np
from mathutils.kdtree import KDTree
from m3_track import bed_profile, HALF_SPACING, SLEEPER, SLEEPER_LENGTH, RAIL,RAIL_SURFACES,CROWN
from m3_overhead import Overhead

def add_yard(data,root):
    info=json.loads((root.parent/'yard.json').read_text())
    mask=set(info['omit'])
    if root.name=='C':
        data['building']=[v for i,v in enumerate(data['building']) if i not in mask]
        data['trees']=[v for i,v in enumerate(data['trees']) if i not in info['plant']]
    for key,v in info.items():
        if not key.startswith('yard'):continue
        p=np.array(v)
        if root.name=='C':p=p[p[:,1]<=10485]
        if len(p)>1:data['tracks'][key]=p.tolist()
    data['yard']=info

def grade(grid,data):
    if 'yard' not in data:return grid
    # Lower terrain at siding centres and feather the embankment over 6 m.
    for key,r in data['tracks'].items():
        if not key.startswith('yard'):continue
        for x,y,z in r[::2]:
            col=int(round((x-grid[0,0,0])/(grid[0,1,0]-grid[0,0,0])))
            row=int(round((y-grid[0,0,1])/(grid[1,0,1]-grid[0,0,1])))
            local=grid[max(0,row-2):row+3,max(0,col-2):col+3]
            local[:,:,2]=np.minimum(local[:,:,2],z-.7+np.maximum(0,np.linalg.norm(local[:,:,:2]-[x,y],axis=2)-6)*.45)
    return grid

def chain(r):
    return np.r_[0,np.cumsum(np.linalg.norm(np.diff(r,axis=0),axis=1))]

def sample(r,d,t):
    return np.column_stack([np.interp(t,d,c) for c in r.T])

def track(ctx,name,r):
    add,finish,normals=ctx['add'],ctx['finish'],ctx['normals']
    d=chain(r)
    # Keep the original curve samples for the sweep. Sample sleepers by arc length.
    u=normals(r)
    turnout=name in ('JT5','JT8','JTlink')
    def sweep(profile,surfaces):
        p=np.stack([r+u*x+[0,0,z] for x,z in profile],axis=1)
        if turnout and len(profile)==len(RAIL):
            # Taper the switch rail into the stock rail at each toe.
            centre=np.sign(profile[0][0])*half
            taper=np.clip(np.minimum(d,d[-1]-d)/4,.05,1)
            p+=u[:,None,:]*((1-taper[:,None,None])*(centre-np.array(profile)[None,:,0,None]))
        n=len(profile)
        for k in set(surfaces):
            idx=np.nonzero(np.array(surfaces)==k)[0]
            j=(np.arange(len(r)-1)[:,None]*n+idx).ravel()
            faces=np.stack([j,j+1,j+n+1,j+n],axis=1)
            used,rev=np.unique(faces,return_inverse=True)
            add(p.reshape(-1,3)[used].tolist(),rev.reshape(-1,4).tolist(),k)
    half=.751 if name.startswith('KK') else HALF_SPACING
    wide=half-HALF_SPACING
    shoulder='shoulder' if ctx['finish_pass'].e3 else 'ballast'
    sweep([(-1.74-wide,-.96),*bed_profile(wide),(1.74+wide,-.96)],[shoulder,shoulder,'ballast',shoulder,shoulder])
    if ctx["finish_pass"].e3:
        from m453_support import foundation
        foundation(ctx,name,r)
    for sign in (-1,1):
        sweep([(sign*half+x,z) for x,z in RAIL],['crown' if k==CROWN else 'oxide' for _,k in RAIL_SURFACES])
    t=np.arange(.13,d[-1]-.12,.65)
    if turnout:
        # Long bearers on the through track support both branches.
        t=t[(t>23)&(t<d[-1]-23)]
    p=sample(r,d,t)
    side=normals(p)
    along=side[:,[1,0,2]]*[-1,1,0]
    def slabs(x,w,l,z,bottom,k):
        mid=p+side*x
        top=np.stack([mid+side*(a*w)+along*(b*l)+[0,0,z] for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]],1)
        v=np.concatenate((top,top+[0,0,bottom-z]),axis=1)
        faces=np.array([[0,1,2,3],[4,5,1,0],[5,6,2,1],[6,7,3,2],[7,4,0,3]])
        f=np.arange(len(p))[:,None,None]*8+faces
        add(v.reshape(-1,3).tolist(),f.reshape(-1,4).tolist(),k)
    extension=np.zeros((len(p),1))
    shift=np.zeros_like(extension)
    if name in ('TU','TD') and 'JTlink' in ctx['tracks']:
        for key in ('JT5','JT8','JTlink'):
            for branch in (ctx['tracks'][key],ctx['tracks'][key][::-1]):
                k=np.linalg.norm(r-branch[0],axis=1).argmin()
                if np.linalg.norm(r[k]-branch[0])>.1:continue
                direction=np.sign((branch[3]-branch[0])@(r[k+1]-r[k-1]))
                delta=(t-d[k])*direction
                chosen=(delta>=0)&(delta<=23)
                gap=((sample(branch,chain(branch),delta[chosen])-p[chosen])*side[chosen]).sum(axis=1)
                extension[chosen,0]=abs(gap)/2
                shift[chosen,0]=gap/2
    slabs(shift,SLEEPER[2][0]+wide+extension,SLEEPER_LENGTH/2,SLEEPER[2][1],SLEEPER[0][1],'tie')
    for sign in [-1,1]:
        slabs(sign*half,.128,.095,-.141,-.144,'pad')
        for delta in [-.097,.097]:
            slabs(sign*half+delta,.028,.047,-.118,-.142,'clip')
    if turnout:
        for branch in (r,r[::-1]):
            line=min((ctx['tracks'][k] for k in ('TU','TD')),key=lambda q:np.linalg.norm(q-branch[0],axis=1).min())
            k=np.linalg.norm(line-branch[0],axis=1).argmin()
            step=1 if (branch[3]-branch[0])@(line[k+1]-line[k-1])>0 else -1
            base=line[k+step*np.arange(24)]
            across=normals(base)
            gap=((branch[:24]-base)*across).sum(axis=1)
            frog=int(np.argmin(abs(abs(gap)-2*half)))
            assert 5<=frog<=18
            s=np.sign(gap[frog])
            for road,flank in [(base,-s),(branch[:24],s)]:
                trackside=road[frog-4:frog+5]
                flare=np.array([.09,.015,0,0,0,0,0,.015,.09])[:,None]
                guard=trackside+normals(trackside)*flank*(half-.115-flare)
                ctx['strip'](guard,.032,-.012,'oxide',depth=.112)
            for n in (2,5):
                ctx['strip'](base[n:n+2],.04,-.10,'steel',x=-s*1.28,depth=.05)
            motor=base[3]-across[3]*s*1.66
            ctx['box'](motor-[0,0,.32],.25,.38,'steel')
            ctx['box'](motor+[0,0,.06],.27,.05,'edge')
            print('Turnout',name,k,frog)
    finish(name+' • track')
    if name.startswith('yard'):
        for end in [0,-1]:
            if min(np.linalg.norm(r[end]-s) for s in ctx['data']['yard']['stops'])>.01:continue
            v=r[1 if end==0 else -2]
            for x in (-.567,.567):ctx['box'](v+x*u[end],.09,.91,'beam')
            ctx['strip'](np.array([v-u[end]*1.05,v+u[end]*1.05]),.1,.94,'wall',depth=.26)
            ctx['strip'](np.array([v-u[end]*.55,v+u[end]*.55]),.115,.91,'edge',depth=.2)
            finish(name+' • stop')

def overhead(ctx):
    tracks=ctx['tracks']
    if ctx['finish_pass'].e3:formation(ctx,tracks)
    add,finish,box,strip=ctx['add'],ctx['finish'],ctx['box'],ctx['strip']
    data=ctx['data']
    points=np.vstack(list(tracks.values()))
    index=KDTree(len(points))
    for j,v in enumerate(points):index.insert((v[0],v[1],0),j)
    index.balance()
    # One sequence of portals for parallel tracks, split where alignments diverge.
    groups=[('TU',['TU','TD','YU','YD','FU','FD','JT5','JT8']),
            ('SO1',['SO1','SO2','SO3']),('KK2',['KK1','KK2']),('JK4',['JK3','JK4'])]
    flyover='YD' in tracks and 'FU' in tracks and 'tunnels' not in data and 'yard' not in data
    if flyover:
        groups=[('TU',['TU','TD','YU','FU','FD','YD']),('YU',['YU','FU','FD']),('YD',['YD'])]
    if 'tunnels' in data:
        groups=[('TU',['TU','TD']),('YU',['YU','YD']),('FU',['FU','FD'])]
    yard=[k for k in tracks if k.startswith('yard')]
    # In C the Yokosuka pair has its own gantries. D/E share them with Tokaido.
    if yard:groups[1 if 'tunnels' in data else 0][1].extend(yard)
    runs={k:[] for k in tracks}
    joins={}
    for key in yard+['YU']:
        for j,v in enumerate(tracks[key]):
            joins.setdefault(tuple(v.round(4)),[]).append((key,j))
    fixed={key:{} for key in tracks}
    for refs in joins.values():
        if len(refs)>1:
            k,i=refs[0]
            for key,j in refs:fixed[key][j]=tracks[k][i]+[0,0,5.1]
    from pathlib import Path
    axis=np.loadtxt(Path(__file__).resolve().parents[1]/'Local/M453/tokaido.csv',delimiter=',',skiprows=1)
    for master,group in groups:
        if master not in tracks:continue
        ref=tracks[master]
        d=chain(ref)
        step=48 if 'tunnels' in data else 40 if 'yard' in data else (36 if master!='TU' else 44)
        for count,t in enumerate(np.linspace(0,d[-1],int(np.ceil(d[-1]/step))+1)):
            j=np.argmin(abs(d-t))
            if flyover:
                # Separate booms once the descending line lies between the two corridors.
                if master=='YD' and not 110<=j<1010:continue
                if master=='YU' and not 580<=j<1010:continue
            center=ref[j]
            side=ref[min(j+1,len(ref)-1)]-ref[max(0,j-1)]
            side[2]=0
            side/=np.linalg.norm(side)
            u=side[[1,0,2]]*[1,-1,0]
            entries=[]
            station=np.interp(center[1]+.65*center[0],axis[:,2]+.65*axis[:,1],axis[:,0])
            shared='tunnels' in data and (station<9790 or station>13900)
            if shared and master!='TU':continue
            for key in (sum((g for _,g in groups),[]) if shared else group):
                if key not in tracks:continue
                if flyover and master=='TU':
                    if key=='YD' and 110<=j<1010:continue
                    if key in ('YU','FU','FD') and 580<=j<1010:continue
                r=tracks[key]
                near=np.argmin(np.linalg.norm(r[:,:2]-center[:2],axis=1))
                subset=np.arange(max(0,near-90),min(len(r),near+91))
                k=subset[np.argmin(abs((r[subset]-center)@side))]
                if abs((r[k]-center)@side)>1.2:continue
                off=(r[k]-center)@u+(.14 if count%2 else -.14)
                h=r[k,2]-center[2]
                entries.append((off,h,key,k))
                runs[key].append((k,center+off*u+[0,0,h+5.1]))
            if 'tunnels' in data and master[0] in data['tunnels']:
                a,b=data['tunnels'][master[0]]
                if a-10<=j<=b+10:continue
            if master=='SO1' and j>=1303:continue  # roof supports the contact wire
            if not entries:continue
            if flyover and master=='TU' and (abs(station-6800)<2 or abs(station-5702)<2):
                # A short transverse beam below the deck replaces the full portal.
                top=6.65
                beam((left+right)/2,top+.1,-.09,right-left,.2,.09,0,19)
                for off,h,key,k in entries:
                    model.suspension(off,h+5.1,0,1,top)
                for x in (left,right):
                    model.mast(x,0,-1.2,top+1.4)
                continue
            if abs(station-14300)<14:continue
            def pt(x,h,s):
                return center+u*x+side*s+[0,0,h]
            def quad(a,b,c,d,color,kind):
                add([a,b,c,d],[(0,1,2,3)],{11:'cement',19:'steel',20:'ceramic',21:'wire'}[kind])
            def beam(x,h,s,w,height,end,color,kind):
                v=[pt(x+a*w/2,h-height/2,b) for a,b in [(-1,s),(1,s),(1,end),(-1,end)]]
                ctx['prism']([p[:2] for p in v],v[0][2],v[0][2]+height,'steel' if kind==19 else 'cement')
            model=Overhead(pt,quad,beam,[])
            if master=='TU' and 9205<station<9770 and (flyover or shared):
                if 9425<station<9495:
                    for x,h,k,i in entries:
                        beam(x,h+6.43,-.14,.48,.39,.14,0,19)
                        model.suspension(x,h+5.1,0,1,6.59+h)
                else:
                    from m46_a5 import supports
                    supports(model,entries,ctx['grid'],station)
                continue
            if flyover and master=='YD':
                # Single-track cantilever on a corbel tied into the deck edge.
                x=2.55
                beam(1.96,-.84,-.42,1.88,.48,.42,0,11)
                model.mast(x,0,base=-.61,height=8.05)
                beam(1,7.2,-.09,3.32,.14,.09,0,19)
                model.brace(x,6.16,x-1.16,7.2,0,.085)
                model.suspension(entries[0][0],5.1,0,1 if count%2 else -1,7.2)
                continue
            top=max(e[1] for e in entries)
            if flyover and master=='TU' and 420<=j<580:
                # Low-profile structure under the girder.
                top=-.86
            def post(x,sign):
                for delta in np.arange(2.65 if flyover else 3,100,.5):
                    v=pt(x+sign*delta,0,0)
                    if index.find((v[0],v[1],0))[2]>2.5:return x+sign*delta
                raise ValueError((master,j,x))
            left=post(min(e[0] for e in entries),-1)
            right=post(max(e[0] for e in entries),1)
            if flyover:
                from m46_a4 import support
                limit=support(model,master,j,entries,left,right,tracks,center,u)
                for off,h,key,k in entries:
                    model.suspension(off,h+5.1,0,1 if count%2 else -1,limit)
                continue
            for x in (left,right):
                model.mast(x,0,base=-1.2,height=9.4+top)
                if shared:
                    # Stepped foundation and anchor plinth for wide joint portals.
                    beam(x,-.84,-.64,1.26,.86,.64,0,11)
                    beam(x,-.27,-.46,.90,.34,.46,0,11)
                    beam(x,-.05,-.38,.74,.12,.38,0,11)
            model.portal(left,right,0) if abs(top)<.01 else Overhead(lambda x,h,s:pt(x,h+top,s),quad,
                lambda x,h,*args,**kwargs:beam(x,h+top,*args,**kwargs),[]).portal(left,right,0)
            for off,h,key,k in entries:
                limit=top+7.2
                if any(abs(off-x)<2.6 and y>h+7 for x,y,_,_ in entries):limit=h+6.65
                model.suspension(off,h+5.1,0,1 if count%2 else -1,limit)
        finish(master+' • portals')
    for key,run in runs.items():
        r=tracks[key]
        d=chain(r)
        anchors={i:p for i,p in run}
        for i in [0,len(r)-1]:anchors.setdefault(i,r[i]+[0,0,5.1])
        # Extra curve anchors for branches or tight curves.
        anchors.update(fixed[key])
        if key in yard:
            for i,step in [(0,1),(len(r)-1,-1)]:
                if min(np.linalg.norm(r[i]-v) for v in data['yard']['stops'])>.01:continue
                away=r[i]-r[i+step]
                away[2]=0
                away/=np.linalg.norm(away)
                end=r[i]+away*2.4
                box(end-[0,0,1.3],.13,8.2,'cement')
                for h in [5.1,6.04]:
                    strip(np.array([anchors[i],end+[0,0,5.1]]),.011,h-5.1,'wire',depth=.022)
                    box(end+[0,0,h-.09],.16,.18,'ceramic')
        def span(a,b):
            start,end=anchors[a],anchors[b]
            part=(d[a:b+1]-d[a])/(d[b]-d[a])
            line=start+part[:,None]*(end-start)
            error=np.linalg.norm(line[:,:2]-r[a:b+1,:2],axis=1)
            if b-a>2 and (max(error)>.46 or d[b]-d[a]>51):
                m=(a+b)//2
                anchors[m]=r[m]+[0,0,5.1]
                span(a,m);span(m,b)
                return
            t=np.linspace(0,1,max(2,int(np.ceil((d[b]-d[a])/5))+1))
            wire=start+t[:,None]*(end-start)
            messenger=wire.copy()
            messenger[:,2]+=.94-.27*4*t*(1-t)
            strip(wire,.009,0,'wire',depth=.018)
            strip(messenger,.011,0,'wire',depth=.02)
            for v,w in zip(wire[1:-1],messenger[1:-1]):box(v,.005,w[2]-v[2],'wire')
        order=sorted(anchors)
        for a,b in zip(order,order[1:]):span(a,b)
        finish(key+' • contact')
        mesh=ctx['scene'].objects[key+' • contact']
        mesh['wire_anchors']=len(anchors)
        mesh['shared_anchors']=len(fixed[key])
        mesh['portal_supports']=len(run)
        if key in yard:assert run,key

def formation(ctx,tracks):
    """Recessed mineral bed between adjacent parallel lines at the same level."""
    e4=ctx['finish_pass'].e4
    if e4:
        import m453_margin as margin
        runs=[]
    if ctx['root'].name=='M453':
        # All except YU are sampled on the same TU chainage. Keep the lower
        # formation continuous where YD flies over a widening gap (>15 m).
        # Stop short of the skew road opening near local metre 1370.
        tu,td,fu,yd=(tracks[k][:1160] for k in ('TU','TD','FU','YD'))
        u=ctx['normals'](tu)
        outer=np.maximum(0,np.sum((yd-td)*u,axis=1))
        left=fu-u*2.25
        right=td+u*(outer+2.25)[:,None]
        bed=np.stack([left,tu,right],1)-[0,0,.56]
        assert np.all(np.diff(np.sum((bed-tu[:,None])*u[:,None],axis=2),axis=1)>0)
        if e4 and not ctx.get("legacy_bed"):
            # Divide the former full-width plane into gently cambered strips.
            for a,b in ((bed[:,0],bed[:,1]),(bed[:,1],bed[:,2])):
                for j in range(8):
                    def edge(k):
                        t=k/8
                        return (1-t)*a+t*b+[0,0,.055*np.sin(np.pi*t)]
                    ctx['rows'](np.stack([edge(j),edge(j+1)],1),
                                ('cinder','gravel','washed','gravel')[j%4])
        else:ctx['rows'](bed,'formation')
        for edge,sign in ((left,-1),(right,1)):
            ctx['rows'](np.stack([edge-[0,0,.56],edge+sign*.65*u-[0,0,1.4]],1)[:,::sign],'shoulder')
        ctx['finish']('Totsuka continuous lower formation')
    points=np.vstack(list(tracks.values()))
    ids=np.repeat(np.arange(len(tracks)),[len(r) for r in tracks.values()])
    widths=np.array([1.46+(.184 if k.startswith('KK') else 0) for k in tracks])
    tree=KDTree(len(points))
    for j,p in enumerate(points):tree.insert(p,j)
    tree.balance()
    for i,r in enumerate(tracks.values()):
        u=ctx['normals'](r)
        # Project the closest neighbouring sample onto each right-hand normal.
        target=np.full(len(r),-1)
        key=list(tracks)[i]
        tunnel=ctx['data'].get('tunnels',{}).get(key[0])
        # Paired tunnel approaches fan out beyond ordinary open-line spacing.
        limits=np.full(len(r),12.)
        if tunnel and key in ('TU','TD','YU','YD'):
            limits[max(0,tunnel[0]-125):tunnel[1]+125]=10.
        for j,p in enumerate(r):
            hits=[(d,k) for _,k,d in tree.find_range(p,limits[j]+.1)
                  if ids[k]!=i and abs(points[k,2]-p[2])<.55 and (points[k]-p)@u[j]>.25]
            if hits:target[j]=min(hits)[1]
        delta=points[target]-r
        w=np.sum(delta*u,axis=1)
        other=ids[target]
        mate=list(tracks).index(key[0]+('D' if key[-1]=='U' else 'U')) if tunnel and key in ('TU','TD','YU','YD') else -1
        if tunnel:limits[other!=mate]=8.
        ok=(target>=0)&(w>widths[i]+widths[other]+.1)&(w<limits)&(abs(delta[:,2])<.55)
        ok&=np.linalg.norm(delta[:,:2]-w[:,None]*u[:,:2],axis=1)<1.1
        segments=np.flatnonzero(ok[1:]&ok[:-1]&(other[1:]==other[:-1])&(abs(np.diff(w))<.25))
        if not len(segments):continue
        left=r+widths[i]*u-[0,0,.365]
        right=r+(w-widths[other])[:,None]*u
        right[:,2]+=delta[:,2]-.365
        mid=(left+right)*.5
        mid[:,2]-=.032
        v=np.stack([left,mid,right],axis=1).reshape(-1,3)
        a=(segments[:,None]*3+[0,1]).ravel()
        f=np.stack([a,a+1,a+4,a+3],axis=1)
        # At closely spaced turnout samples a rotating normal can reverse
        # one edge. Discard folded slivers instead of drawing overlapping faces.
        q=v[f]
        def forward(a,b):
            return a[:,0]*b[:,1]-a[:,1]*b[:,0]>1e-6
        f=f[forward(q[:,1]-q[:,0],q[:,3]-q[:,0]) &
            forward(q[:,3]-q[:,2],q[:,1]-q[:,2])]
        if e4:
            # Require both halves of the bed, with clearance to the next rail.
            valid=np.bincount(f[:,0]//3,minlength=len(r))==2
            names=list(tracks)
            indices=np.array([j for j in segments if valid[j] and min(w[j:j+2])>3.72
                              and margin.eligible(ctx,key,names[other[j]],j)],dtype=int)
            for run in np.split(indices,np.flatnonzero(np.diff(indices)>1)+1):
                if len(run)<12:continue
                sl=slice(run[0],run[-1]+2)
                runs.append((mid[sl],u[sl],w[sl]))
        used,rev=np.unique(f,return_inverse=True)
        if e4 and ctx['root'].name=='M453' and not ctx.get('legacy_bed'):
            # The central trough and shoulders have different weathering.
            for half,tone in enumerate(('gravel','cinder')):
                part=f[f[:,0]%3==half]
                used,rev=np.unique(part,return_inverse=True)
                ctx['add'](v[used].tolist(),rev.reshape(-1,4).tolist(),tone)
        else:ctx['add'](v[used].tolist(),rev.reshape(-1,4).tolist(),'formation')
    ctx['finish']('Intertrack formation')
    if e4:margin.build(ctx,runs)
