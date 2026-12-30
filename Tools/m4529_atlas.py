"""Pack the whole visible set into a bounded 8192² texture, with mip gutters."""
import json, struct
from pathlib import Path
import numpy as np
from PIL import Image
import sys

root=Path("Local/M4529")
resources=Path("Packages/TrainSimKit/Sources/TrainSimGraphics/Resources")
data=np.load(root/"city.npz")
chosen=np.union1d(np.load(root/"jt.npy"),np.load(root/"jo.npy"))
tex=data["tex"]
ids=chosen[tex[chosen]>=0]
keys=tex[ids]
names=json.loads((root/"sources.json").read_text())
paths=[root/w/name for w,name in names]
faces=data["faces"][ids]
roads=[]
for pack in ("Kawasaki","YokosukaTokyo"):
    with (resources/(pack+".m3pack")).open("rb") as f:
        _,n,_,_=struct.unpack("<4sIII",f.read(16))
        roads.append(np.fromfile(f,"<f4",n*8).reshape(n,8)[::5,:2])
centers=faces.mean(1)[:,:2]
dist=np.full(len(ids),np.inf)
for road in roads:
    axis=road[:,1]+.65*road[:,0]
    j=np.searchsorted(np.maximum.accumulate(axis),centers[:,1]+.65*centers[:,0]).clip(0,len(road)-1)
    tangent=np.gradient(road,axis=0)
    for _ in range(4):
        j=(j+np.rint(((centers-road[j])*tangent[j]).sum(1)/25).astype(int)).clip(0,len(road)-1)
    dist=np.minimum(dist,np.linalg.norm(centers-road[j],axis=1))
normal=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
area=np.linalg.norm(normal[:,:2],axis=1)+.12*np.abs(normal[:,2])
score=np.bincount(keys,area/(15+dist)**2,minlength=len(names))
order=sorted(np.unique(keys), key=lambda i:-score[i])

# Quadtree in Morton order, larger squares first. Never straddle a 4096 page.

sizes=np.full(len(names),32,int)
budget=8192**2-32**2*len(order)
assert budget>=0
for edge,portion in [(64,.52),(128,.30),(256,.14),(512,.04)]:
    sizes[order[:int(budget*portion/(edge**2-(edge//2)**2))]]=edge
offset=np.zeros((len(names),2),int)
cursor=0
for i in order:
    edge=sizes[i]
    offset[i]=[sum(((cursor>>(2*j+k))&1)<<j for j in range(8))*32 for k in (0,1)]
    assert (offset[i]%edge==0).all()
    cursor+=(edge//32)**2
assert cursor<=65536
uv=data["uv"][ids].copy()
uv[:,:,1]=1-uv[:,:,1]
xy=np.rint(uv*(sizes[keys,None,None]-9)).astype(int)+offset[keys,None,:]+4
page=xy[:,0,0]//4096+2*(xy[:,0,1]//4096)
tags=np.array([37,45,46,47],dtype=np.uint32)
words=(tags[page,None]<<24)|((xy[:,:,0]&4095).astype('u4'))|((xy[:,:,1]&4095).astype('u4')<<12)
# Subpixel triangles must still be distinct from flat crowd pigments.
words[(words==words[:,:1]).all(1),2]^=1
packed=np.zeros((len(tex),3),'u4')
packed[ids]=words
np.save(root/'packed.npy',packed)
np.savez(root/'layout.npz',offset=offset,sizes=sizes)
print(len(order),len(ids),np.unique(sizes[order],return_counts=True),flush=True)
if "--layout" in sys.argv: raise SystemExit
assert all(paths[i].is_file() for i in order)
atlas=Image.new('RGB',(8192,8192))
for rank,i in enumerate(order):
    edge=int(sizes[i])
    with Image.open(paths[i]) as src:
        src.draft('RGB',(edge,edge))
        tile=src.convert('RGB').resize((edge-8,edge-8),Image.Resampling.LANCZOS)
        atlas.paste(Image.fromarray(np.pad(np.asarray(tile),((4,4),(4,4),(0,0)),mode='edge')),tuple(offset[i]))
    if rank%2000==0: print(rank,flush=True)
atlas.save(root/'Plateau.png',compress_level=2)
