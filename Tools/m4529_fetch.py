"""Range-fetch PLATEAU CityGML corridor tiles and their referenced textures."""
import gzip, json, struct, subprocess, sys, zipfile, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from m456_sources import URLS

root = Path('Local/M4529')
root.mkdir(exist_ok=True)
URLS.update(
    kawasaki='https://assets.cms.plateau.reearth.io/assets/c9/0af534-9cf3-41ad-b0aa-cec9f4844a3a/14130_kawasaki-shi_2020_citygml_6_op.zip',
    yokohama='https://assets.cms.plateau.reearth.io/assets/04/96d45a-a30b-4c9f-88c0-c1323b5a0f86/14100_yokohama-shi_city_2024_citygml_2_op.zip',
    ota='https://assets.cms.plateau.reearth.io/assets/4d/0c7256-c7e6-40b9-ae86-5fd6d2d6bfd9/13111_ota-ku_pref_2025_citygml_1_op.zip',
    chuo='https://assets.cms.plateau.reearth.io/assets/42/16c58f-1b9f-459d-976b-1f47fcdbbea7/13102_chuo-ku_pref_2025_citygml_1_op.zip')

def get(ward, span):
    return subprocess.check_output(['curl','-fsSL','--retry','3','--max-time','120','-r',span,URLS[ward]])

def index(ward):
    out=root/ward
    out.mkdir(exist_ok=True)
    for folder in (out,Path('Local/M456')/ward if ward!='yokohama' else Path('Local/M453/D')):
        path=folder/'index.zip'
        if path.exists(): return path
    end=get(ward,'-65536')
    last=end.rindex(b'PK\x05\x06')
    size,start=struct.unpack_from('<II',end,last+12)
    if start==0xffffffff:
        last=end.rindex(b'PK\x06\x06')
        size,start=struct.unpack_from('<QQ',end,last+40)
    raw=get(ward,f'{start}-{start+size-1}')
    with (out/'index.zip').open('wb') as f:
        f.seek(start)
        f.write(raw)
        f.write(end[last:])
    return out/'index.zip'

def batch(group):
    ward,first,_=group[0]
    last=group[-1][1]
    data=get(ward,f'{first.header_offset}-{last.header_offset+last.compress_size+1023}')
    for job in group:
        m=job[1]
        start=m.header_offset-first.header_offset
        fetch(job,data[start:start+m.compress_size+1024])

def fetch(job,raw=None):
    ward,m,dst=job
    if dst.exists(): return
    if raw is None: raw=get(ward,f'{m.header_offset}-{m.header_offset+m.compress_size+1023}')
    assert raw[:4]==b'PK\x03\x04'
    pos=30+sum(struct.unpack_from('<HH',raw,26))
    body=raw[pos:pos+m.compress_size]
    if m.compress_type==8: body=zlib.decompress(body,-15)
    assert zlib.crc32(body)==m.CRC
    dst.parent.mkdir(exist_ok=True,parents=True)
    tmp=dst.with_suffix('.part')
    tmp.write_bytes(gzip.compress(body,1) if dst.suffix=='.gz' else body)
    tmp.replace(dst)

def corridor():
    resources=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')
    tiles=set()
    for name in ['Kawasaki','YokosukaTokyo']:
        with (resources/(name+'.m3pack')).open('rb') as f:
            _,n,_,_=struct.unpack('<4sIII',f.read(16))
            road=np.fromfile(f,'<f4',n*8).reshape(n,8)
        for x,y in road[::80,:2]:
            for dx in (-500,0,500):
                for dy in (-500,0,500):
                    a=int((35.354+(y+dy)/110950)*120)
                    b=int((39.531+(x+dx)/90900)*80)
                    tiles.add(f'{a//80}{b//80}{a//10%8}{b//10%8}{a%10}{b%10}')
    return tiles

if __name__=='__main__':
    photos='photos' in sys.argv
    targets=[]
    if photos:
        sources=json.loads((root/'sources.json').read_text())
        tex=np.load(root/'city.npz')['tex']
        ids=np.union1d(np.load(root/'jt.npy'),np.load(root/'jo.npy'))
        targets=[sources[i] for i in np.unique(tex[ids]) if i>=0]
        (root/'photos.json').write_text(json.dumps(targets))
    tiles=corridor()
    jobs=[]
    for ward in URLS:
        path=index(ward)
        with zipfile.ZipFile(path) as archive:
            if photos:
                for w,name in targets:
                    if w==ward:
                        jobs.append((ward,archive.getinfo('udx/bldg/'+name),root/ward/name))
            else:
                for m in archive.infolist():
                    name=Path(m.filename).name
                    if '/bldg/' not in m.filename or not name.endswith('.gml') or name[:8] not in tiles: continue
                    dst=root/ward/(name+'.gz')
                    if not dst.exists():
                        old=path.parent/name
                        if old.exists(): dst.symlink_to(old.resolve())
                        elif old.with_suffix('.gml.gz').exists(): dst.symlink_to(old.with_suffix('.gml.gz').resolve())
                        else: jobs.append((ward,m,dst))
        print(ward,len(jobs),sum(m.compress_size for _,m,_ in jobs),flush=True)
    groups=[]
    for job in sorted(jobs,key=lambda item:(item[0],item[1].header_offset)):
        ward,m,dst=job
        if dst.exists(): continue
        if not groups or groups[-1][0][0]!=ward or m.header_offset-start>6000000 or m.header_offset-end>150000:
            groups.append([])
            start=m.header_offset
        groups[-1].append(job)
        end=m.header_offset+m.compress_size
    print('ranges',len(groups),flush=True)
    with ThreadPoolExecutor(5) as pool:
        for i,_ in enumerate(pool.map(batch,groups)):
            if i%100==0: print(i,flush=True)
