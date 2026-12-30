"""A4 civil works. Blender coordinates are east, north, height in metres."""
import numpy as np

def facade(a,mesh,v,ix,refine=True):
    # The original exporter tiled each triangle. Keep its phase and floor datum.
    mask=np.isin(a[:,0,3]>>24,[23,24])
    loops=np.empty_like(ix)
    mesh.loop_triangles.foreach_get('loops',loops.ravel())
    uv=np.empty((len(mesh.loops),2),'f')
    mesh.uv_layers.active.data.foreach_get('uv',uv.ravel())
    tiled=uv[loops[mask]]
    codes=a[mask,0,3]>>24
    if refine:
        # Each footprint has a bottom and top ring; roof polygons terminate
        # the prism. Assign one bay spacing and skin to all of its elevations.
        normals=np.empty((len(mesh.polygons),3),'f')
        mesh.polygons.foreach_get('normal',normals.ravel())
        roofs=np.flatnonzero(abs(normals[:,2])>.5)
        counts=np.diff(np.r_[-1,roofs])-1
        assert 2*counts.sum()==len(v)
        starts=np.cumsum(counts)*2-2*counts
        owner=np.repeat(np.arange(len(counts)),counts*2)[ix[mask,0]]
        rng=np.random.default_rng(4604)
        choice=rng.random(len(counts))[owner]
        height=(v[starts+counts,2]-v[starts,2])[owner]
        low=codes==23
        codes=np.select([(height>17)&(choice<.23), (~low)&(choice<.46),
                         (choice>.78)&(height>=6)], [38,39,40],default=codes.astype(int)).astype('<u4')
        tiled[:,:,0]*=rng.choice([.75,1,1.25,1.5],len(counts))[owner,None]
        tiled[:,:,1]+=rng.integers(0,4,len(counts))[owner,None]*.25
        print('A4 walls',np.unique(codes,return_counts=True))
    tiled-=np.floor(tiled.min(axis=1,keepdims=True))
    scale=np.maximum(1,tiled.max(axis=1,keepdims=True)*256/4095)
    q=np.rint(tiled*256/scale).astype('<u4')
    packed=(codes[:,None]<<24)|q[:,:,0]|(q[:,:,1]<<12)
    if refine:
        flat=np.all(packed==packed[:,0,None],axis=1)
        packed[flat]=(packed[flat]&0xffffff)|(a[mask,0,3][flat,None]&0xff000000)
    a[mask,:,3]=packed

def corridor(ctx):
    strip,box,finish=ctx['strip'],ctx['box'],ctx['finish']
    tracks=ctx['tracks']
    # A narrow drain follows the outside of the up main beneath the flyover.
    main=tracks['TU'][602:1030]
    channel=main-ctx['normals'](main)*2.18
    strip(channel,.23,-.31,'drain',depth=.36)
    for sign in (-1,1):strip(channel,.045,-.225,'duct',sign*.205,.09)
    for i in range(0,len(channel)-2,12):
        strip(channel[i:i+2],.23,-.21,'steel',depth=.055)
    # Use the measured widening of the freight/passenger interval.
    fd=tracks['FD'][3660:4100]
    normal=ctx['normals'](fd)
    yu=tracks['YU']
    gap=[]
    for p,u in zip(fd,normal):
        q=yu[np.linalg.norm(yu[:,:2]-p[:2],axis=1).argmin()]
        gap.append((q-p)@u)
    gap=np.array(gap)
    i=np.flatnonzero(gap>5.9)[0]
    assert gap[i:].min()>5.85
    mid=(fd+normal*gap[:,None]*.5)[i:]
    strip(mid,.62,-.29,'duct',depth=.24)
    strip(mid,.15,-.255,'drain',-.48,.06)
    for v in mid[::4]:box(v-[0,0,.31],.04,1.24,'steel')
    for h in (.22,.86):strip(mid,.025,h,'steel',depth=.05)
    print('A4 freight separation',3660+i,gap[i:].min(),gap[i:].max())
    finish('A4 civil')
