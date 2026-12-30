"""Compare staged rail and overhead surfaces with the installed Kasama revision."""
import numpy as np
from m46_apply import read,res,root

stage=root.with_name('Flyover')
for name in ('Ofuna.m3pack','Yokohama.m3pack'):
    source=read(res/name)
    result=read(stage/name)
    assert source[0]==result[0]
    for k,kind in ((0,21),(1,15)):
        def surfaces(pack):
            _,mesh,bins=pack
            tri=mesh[bins[k,13]:bins[k,26]].view('<u4').reshape(-1,3,4)
            return tri[tri[:,0,3]>>24==kind]
        old=surfaces(source)
        assert len(old)>0 and np.array_equal(old,surfaces(result)),(name,k)
    _,mesh,bins=result
    triangles=mesh[bins[0,13]:bins[0,26]].view('<u4').reshape(-1,3,4)
    tags=triangles[:,0,3]
    for rgb in (0x88b6c4,0xb1b0a7,0xa4aeb0,0x949f9e):
        assert np.any(tags==rgb)
    arcs=triangles[tags==0x587887].view('<f4')[:,:,:3]
    assert len(arcs)==6*2*8*2
    assert np.all(np.linalg.norm(np.cross(arcs[:,1]-arcs[:,0],arcs[:,2]-arcs[:,0]),axis=1)>.01)
    print(name,'6 portals, 12 haunches, handrails, screens, identical rails and copper')
