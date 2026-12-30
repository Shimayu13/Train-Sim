"""Extract only connected up roads, platform edges and terrain. OSM © contributors ODbL."""
from pathlib import Path
import json, math, subprocess, xml.etree.ElementTree as ET
import numpy as np
from functools import lru_cache

cache=Path('Local/M453')
cache.mkdir(exist_ok=True,parents=True)
def fetch(url,file):
    if not file.exists():
        tmp=file.with_suffix('.part')
        subprocess.run(['curl','-fsSL','--retry','2',url,'-o',str(tmp)],check=True)
        tmp.replace(file)
    return file

@lru_cache(None)
def tile(x,y):
    path=fetch(f'https://cyberjapandata.gsi.go.jp/xyz/dem5a/14/{x}/{y}.txt',cache/f'{x}-{y}.txt')
    return np.genfromtxt(path,delimiter=',',missing_values='e')

def terrain(coords):
    result=[]
    for lon,lat in coords:
        x=int((lon+180)*16384/360*256)
        y=int(8192*(1-math.asinh(math.tan(math.radians(lat)))/math.pi)*256)
        patch=[tile(i//256,j//256)[j%256,i%256] for i in range(x-1,x+2) for j in range(y-1,y+2)]
        result.append(round(float(np.nanmedian(patch)),2) if np.isfinite(patch).any() else None)
    return result

def load():
    nodes,ways={},{}
    boxes=['532,401,546,417','538,416,551,430','545,425,561,436','557,426,574,436','571,426,587,437','584,426,598,437','593,428,605,444','594,441,606,454','599,451,610,462','539,405,550,417','550,435,563,445','560,436,576,447','574,439,590,449','588,441,604,453','600,447,615,458','608,453,623,463','614,460,627,470','623,459,632,470','574,448,591,457','591,451,604,461']
    for i,box in enumerate(boxes):
        a,b,c,d=box.split(',')
        url=f'https://api.openstreetmap.org/api/0.6/map?bbox=139.{a},35.{b},139.{c},35.{d}'
        r=ET.parse(fetch(url,cache/f'b{i}.osm'))
        for node in r.iter('node'):
            nodes[node.get('id')]=[float(node.get('lon')),float(node.get('lat'))]
        for w in r.iter('way'):
            tags={t.get('k'):t.get('v') for t in w.iter('tag')}
            if tags.get('railway') in ('rail','platform'):
                ways[w.get('id')]=([n.get('ref') for n in w.iter('nd')],tags)
    return nodes,ways

origin=[139.531,35.354]
scale=[90900,110950]
def xy(coords):return (np.array(coords)-origin)*scale
def arc(p):return np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
def interp(x,s,p):return np.column_stack([np.interp(x,s,v) for v in p.T])

if __name__=='__main__':
    n,w=load()
    data={'credit':'© OpenStreetMap contributors, ODbL 1.0 / 国土地理院 標高タイル DEM5A 加工'}
    for line,start,end,platforms in [('tokaido','136035888','909264168',['247826818']),('yokosuka','1055581524','909264164',['161956150','165965852','247826817'])]:
        ids=[]; parts=[];key=start
        while True:
            a,t=w[key]
            assert t.get('oneway','yes')=='yes' and key not in [p[0] for p in parts],(key,t.get('oneway'))
            parts.append((key,len(ids),t.get('tunnel')=='yes'))
            ids+=a[:-1]
            if key==end:
                ids.append(a[-1]);break
            key,=[i for i,(b,s) in w.items() if b[0]==a[-1] and s.get('name')==t['name'] and not s.get('service')]
        coords=[n[i] for i in ids]
        s=arc(xy(coords))
        dem=terrain(interp(np.arange(0,s[-1],10),s,np.array(coords)))
        data[line]=dict(nodes=coords,parts=parts,dem10m=dem,platforms={k:[n[i] for i in w[k][0]] for k in platforms})
    Path('Tools/m453_data.json').write_text(json.dumps(data,ensure_ascii=False,allow_nan=False))
