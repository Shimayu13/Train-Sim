"""Chainages in metres. Section ownership is half-open, referenced to Tokaido."""
import numpy as np

SECTIONS=((5350,'E4/Totsuka-HigashiTotsuka'),(9450,'C/E4/HigashiTotsuka-Hodogaya'),
          (14300,'E/E4/Yokohama'))

def boundaries(axis, sections=SECTIONS):
    indexes=[m+50 for m,_ in sections]
    if not indexes or min(indexes)<0 or max(indexes)>=len(axis) or not np.all(np.diff(indexes)>0):
        raise ValueError('invalid section order or range')
    return [*axis[indexes],np.inf]

def splice(a,b):
    """Pick the best compatible metre sample in the middle half of the overlap."""
    start=np.linalg.norm(a-b[0],axis=1).argmin()
    overlap=len(a)-start
    if overlap<4:raise ValueError('insufficient route overlap')
    best=None
    for i in range(start+overlap//4,len(a)-overlap//4):
        j=np.linalg.norm(b-a[i],axis=1).argmin()
        if not 0<j<len(b)-1:continue
        mismatch=np.linalg.norm(a[i]-b[j])
        if mismatch>=3 or abs(a[i,2]-b[j,2])>.45:continue
        score=mismatch+abs(i-start-overlap/2)/overlap
        if best is None or score<best[0]:best=(score,i,j)
    if best is None:raise ValueError('disconnected alignments')
    _,i,j=best
    radius=min(30,i,j,len(a)-1-i,len(b)-1-j)
    if radius<2:raise ValueError('short join')
    weight=np.linspace(0,1,radius*2+1)[:,None]
    weight=weight**2*(3-2*weight)
    patch=(1-weight)*a[i-radius:i+radius+1]+weight*b[j-radius:j+radius+1]
    step=np.linalg.norm(np.diff(patch,axis=0),axis=1)
    if not np.all((step>.7)&(step<1.3)):raise ValueError('bad splice spacing')
    return np.vstack([a[:i-radius],patch,b[j+radius+1:]])

def island(edges, length=331, train=301):
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(edges.mean(1)[:,:2],axis=0),axis=1))]
    g=edges[np.argmin(abs(d-d[-1]+length)):]
    spans=np.linalg.norm(np.diff(g[:,:,:2],axis=0),axis=2).sum(0)
    widths=np.linalg.norm(g[:,0,:2]-g[:,1,:2],axis=1)
    if not np.all((spans>=train+20)&(spans<=train+40)) or widths.min()<3.5 or widths[0]<4:
        raise ValueError(('platform dimensions',spans,widths.min()))
    return g

def verify_piers(vertices,expected):
    # A rectangular pier must have all four corners at the footing and the cap.
    from mathutils.kdtree import KDTree
    tree=KDTree(len(vertices))
    for i,v in enumerate(vertices):tree.insert(v,i)
    tree.balance()
    for record in expected:
        if isinstance(record,dict):
            # Rotated and tapered sections supply their actual corner coordinates.
            for p in record['corners']:
                if tree.find(p)[2]>.01:raise ValueError(('missing frame corner',p))
            continue
        x,y,b,t=record
        for z in (b,t):
            for dx in (-.66,.66):
                for dy in (-.66,.66):
                    if tree.find((x+dx,y+dy,z))[2]>.01:
                        raise ValueError(('missing pier',x,y,z))
