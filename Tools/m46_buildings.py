"""A4f. Yokohama City 2024 PLATEAU footprint additions, JT reference axis."""
from pathlib import Path
import json
import numpy as np

stage=Path('Local/M46/Buildings')
source=Path(__file__).with_suffix('.json')

def prepare():
    import shapely as sh
    from xml.etree import ElementTree as ET
    from m46_spacing import Corridor
    c=Corridor()
    root=Path('Local/M453')
    d=json.loads((root/'corridor.json').read_text())
    grid=np.array(d['grid'])
    obstacles=[sh.Polygon(p).buffer(.35) for p,_,_ in d['building']]
    obstacles.extend(sh.Polygon(p).buffer(.35) for p,_,_ in
        json.loads((root/'C/scene.json').read_text())['building'] if min(y for x,y in p)<=8650)
    for key in ('street','river'):
        obstacles.extend(sh.LineString(p).buffer(w/2) for p,w in d[key])
    obstacles.extend(sh.LineString(p).buffer(10) for p in d['tracks'].values())
    tree=sh.STRtree(obstacles)
    rows=[]
    for code in '53390482 53390483 53390492 53390493 53391403 53391404 53391413 53391414'.split():
        for _,e in ET.iterparse(stage/(code+'_bldg_6697_op.gml')):
            if not e.tag.endswith('}Building'):continue
            pos=e.findtext('.//{*}lod0FootPrint//{*}posList')
            h=float(e.findtext('{*}measuredHeight','0'))
            e.clear()
            if not pos or not 2.5<h<120:continue
            p=np.fromstring(pos,sep=' ').reshape(-1,3)[:,[1,0]]
            p=((p-[139.531,35.354])*[90900,110950]).round(2)
            n=p[:,1]+.65*p[:,0]
            if n.min()<c.p[0]@[.65,1] or n.max()>c.p[4100]@[.65,1]:continue
            poly=sh.Polygon(p)
            if not poly.is_valid or poly.area<14 or tree.query(poly,predicate='intersects').size:continue
            poly=sh.orient_polygons(poly.simplify(.2))
            p=np.array(poly.exterior.coords)[:-1]
            s,x=c.project(p)
            if abs(x).max()>210 or s.min()<5350 or s.max()>9450:continue
            j=np.rint(s-5350).astype(int)
            tracks=c.old[j]+c.delta[j]
            if not ((x<tracks.min(1)-9).all() or (x>tracks.max(1)+9).all()):continue
            z=grid[np.rint(j/5).astype(int),np.rint(x/4+60).astype(int),2]
            indices={tuple(v):i for i,v in enumerate(p)}
            roof=[[indices[v] for v in f.exterior.coords[:-1]] for f in
                  sh.orient_polygons(sh.constrained_delaunay_triangles(poly)).geoms]
            assert len(roof)==len(p)-2
            rows.append([p.tolist(),round(float(z.min())-.8,2),round(float(np.median(z)),2),h,roof])
    assert rows
    print('buildings',len(rows))
    source.write_text(json.dumps(rows,separators=(',',':')))

def buildings():
    parts=[]
    for i,(p,base,z,h,roof) in enumerate(json.loads(source.read_text())):
        xy=np.array(p)
        top=max(z+h,base+3)
        n=len(p)
        ring=np.column_stack([xy[:,0],np.full(n,top),xy[:,1]])
        a=np.zeros((2*n+len(roof),3,4),'<u4')
        v=a.view('<f4')[:,:,:3]
        v[2*n:]=ring[roof]
        a[2*n:,:,3]=(27<<24)|[0x73777a,0x525c69,0x948e85,0x777572][i%4]
        walls=np.stack([ring,np.roll(ring,-1,axis=0),np.roll(ring,-1,axis=0),ring],1)
        walls[:,:2,1]=base
        ix=[[0,1,2],[0,2,3]]
        v[:2*n]=walls[:,ix].reshape(-1,3,3)
        u=np.minimum(4095,np.rint(np.linalg.norm(np.roll(xy,-1,axis=0)-xy,axis=1)*32/3.1)).astype('<u4')
        code=[23,23,39,40,23][i%5] if h<11 else [24,38,39,40][i%4]
        uv=u[:,None]*np.array([0,1,1,0],'<u4')
        uv[:,2:]|=min(4095,round(h/3.1)*64)<<12
        a[:2*n,:,3]=(code<<24)|uv[:,ix].reshape(-1,3)
        parts.append(a)
    return np.concatenate(parts)

def stage_pack(a=None,stage=stage, *, last_bin=94, source_dir=None):
    from m46_apply import read,res,struct
    import shutil
    name='Yokohama.m3pack'
    if source_dir is not None:res=source_dir
    route,data,table=read(res/name)
    if a is None:a=buildings()
    t=np.loadtxt('Local/M453/tokaido.csv',delimiter=',',skiprows=1)
    streams=a if isinstance(a,tuple) else (a,())
    out=table.copy()
    count=0
    with (stage/name).open('wb') as f:
        f.write(struct.pack('<4sIII',b'M3A4',len(route)//32,3*(int(table[0,-1])+len(streams[0])),
                            3*(int(np.diff(table[1]).sum())+len(streams[1]))))
        f.write(route)
        for k,row in enumerate(table):
            a=streams[k]
            bins=np.array([],dtype=int)
            if len(a):
                v=a.view('<f4')
                bins=(np.interp((v[:,:,2]+.65*v[:,:,0]).mean(1),t[:,2]+.65*t[:,1],t[:,0])//100).astype(int)
                assert bins.min()>=53 and bins.max()<=last_bin
                print('triangles',k,len(a))
            for i,(l,r) in enumerate(zip(row,row[1:])):
                out[k,i]=count
                data[l:r].tofile(f)
                count+=int(r-l)
                if (bins==i).any():
                    add=a[bins==i]
                    assert add[:8].tobytes() not in data[l:r].tobytes(),'already installed'
                    add.tofile(f)
                    count+=len(add)
            out[k,-1]=count
        (out*3).tofile(f)
    assert read(stage/name)[0]==route
    for file in ['YokohamaUp.bin','DownRoads.bin']:shutil.copyfile(res/file,stage/file)

if __name__=='__main__':
    prepare()
    stage_pack()
