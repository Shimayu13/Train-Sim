"""Read-only checks against packed Metal triangles. Run with Blender Python."""
from pathlib import Path
import json, struct
import numpy as np
from mathutils.bvhtree import BVHTree

def surface(tri):
    if not len(tri):return None
    return BVHTree.FromPolygons(tri.reshape(-1,3).tolist(),np.arange(len(tri)*3).reshape(-1,3).tolist(),all_triangles=True)

def strike(tree,point,direction,length):
    return tree is not None and tree.ray_cast(point,direction,length)[0] is not None

def survey(folder, output):
    file=folder/'Yokohama.m3pack'
    with file.open('rb') as f: _,n,c,g=struct.unpack('<4sIII',f.read(16))
    path=np.memmap(file,'<f4','r',offset=16,shape=(2,n,4))
    branch=np.memmap(folder/'YokohamaUp.bin','<f4','r',offset=16).reshape(-1,2,4).transpose(1,0,2)
    table=np.fromfile(file,'<u4',offset=file.stat().st_size-362*4).astype(int).reshape(2,181)
    raw=np.memmap(file,'<u4','r',offset=16+n*32,shape=((c+g)//3,3,4))
    axis=path[0,:,1]+.65*path[0,:,0]
    lines={}
    for name,p,end in [('T',path,17392),('Y',branch,17598)]:
        q=p[0,50:end+51]
        bins=np.clip((np.searchsorted(axis,q[:,1]+.65*q[:,0])-50)//100,0,179)
        lines[name]=(bins,q,p[1,50:end+51,0])
    def chunk(i):
        layers=[]
        for row in table:
            a=raw[row[i]//3:row[i+1]//3]
            kind=a[:,0,3]>>24
            mapped=(kind>=38)&(kind<=40)&np.any(a[:,:,3]!=a[:,0:1,3],axis=1)
            layers.append(a[mapped|np.isin(kind,[10,11,19,23,24,1,7])])
        return np.concatenate(layers)
    # The descending Yokosuka track crosses above both up lines. Probe the
    # lower formation independently of the nearest elevated track.
    yd=np.loadtxt(output.parent/'YD.csv',delimiter=',',skiprows=1)[:,1:]
    from m4520_alignment import smooth
    from m46_a4 import transition
    yd=transition(smooth('YD',yd))
    deck_indices=np.searchsorted(axis,yd[:,1]+.65*yd[:,0])
    deck_bins=(deck_indices-50)//100
    crossing=[]
    chunks={}
    missing={}; clearance={}; loads=[]
    for i in range(175):
        for j in range(max(0,i-1),i+2):
            if j not in chunks:chunks[j]=chunk(j)
        chunks.pop(i-2,None)
        block=np.concatenate(list(chunks.values()))
        kind=block[:,0,3]>>24
        tri=block.view('<f4')[:,:,:3]
        bed=surface(tri[kind==10])
        walls=surface(tri[kind!=10])
        if 53<=i<=65:
            for j in np.flatnonzero((deck_bins==i)&(np.arange(len(yd))>=80)&(np.arange(len(yd))<1035)):
                x,y,h=yd[j]
                if not strike(walls,(x,h-.47,y),(0,-1,0),.38):
                    crossing.append(['deck',int(j)])
            for m in np.flatnonzero(lines['T'][0]==i):
                if not 5700<=m<=6280:continue
                x,y=path[0,m+50,:2]
                p=branch[0,m-25:m+125,:2]
                j=np.linalg.norm(p-[x,y],axis=1).argmin()
                h=float(path[1,m+50,0])
                for w in (.25,.5,.75):
                    a,b=(1-w)*np.array([x,y])+w*p[j]
                    if not strike(bed,(a,h+.1,b),(0,-1,0),1.0):
                        crossing.append(['intertrack',int(m),w])
        for name,(bins,q,z) in lines.items():
            for m in np.flatnonzero(bins==i):
                x,y,tx,ty=map(float,q[m]);h=float(z[m])
                if not strike(bed,(x,h+.04,y),(0,-1,0),.67):
                    missing.setdefault(name,[]).append(int(m))
                # Sweep horizontal sections at three heights inside the train body.
                if any(strike(walls,(x-1.45*ty,h+dz,y+1.45*tx),(ty,0,-tx),2.9) for dz in (.65,2.,3.6)):
                    clearance.setdefault(name,[]).append(int(m))
        vertices=sum(row[min(180,i+ahead)]-row[max(0,i-4)] for row,ahead in zip(table,(8,11)))
        loads.append((int(vertices//3),round(vertices*16/1048576,2)))
    report=dict(crossing=crossing,ballast=missing,clearance=clearance,draw_upper_bounds=loads)
    output.write_text(json.dumps(report))
    print("crossing",len(crossing),crossing[:10],flush=True)
    for key,group in list(report.items())[1:3]:
        for name,values in group.items():print(key,name,len(values),values[:12],values[-6:],flush=True)
    return report

if __name__=='__main__':
    import sys
    sys.path.insert(0,str(Path(__file__).parent))
    survey(Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources'),Path('Local/M453/route-audit.json'))
