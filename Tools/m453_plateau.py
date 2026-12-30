"""Selective download of MLIT PLATEAU Yokohama 2024 CityGML v4."""
from pathlib import Path
import subprocess,struct,zipfile,zlib
from concurrent.futures import ThreadPoolExecutor
out=Path('Local/M453/D')
out.mkdir(exist_ok=True,parents=True)
url='https://assets.cms.plateau.reearth.io/assets/04/96d45a-a30b-4c9f-88c0-c1323b5a0f86/14100_yokohama-shi_city_2024_citygml_2_op.zip'
def get(spec):
    return subprocess.check_output(['curl','-fsSL','--retry','3','-r',spec,url])
end=get('-65536')
size,start=struct.unpack_from('<II',end,end.rindex(b'PK\x05\x06')+12)
with (out/'index.zip').open('wb') as f:
    f.seek(start)
    f.write(get(f'{start}-{start+size-1}'))
    f.write(end[end.rindex(b'PK\x05\x06'):])
def fetch(i):
    dst=out/Path(i.filename).name
    if dst.exists() and dst.stat().st_size==i.file_size:return
    raw=get(f'{i.header_offset}-{i.header_offset+i.compress_size+1023}')
    assert raw[:4]==b'PK\x03\x04',raw[:4]
    pos=30+sum(struct.unpack_from('<HH',raw,26))
    body=raw[pos:pos+i.compress_size]
    if i.compress_type==8:body=zlib.decompress(body,-15)
    assert zlib.crc32(body)==i.CRC
    dst.write_bytes(body)
    print(dst.name,len(body),body.count(b'lod2Solid'),flush=True)
tiles=['533914'+str(i) for i in [27,28,37,38,39,48,49,58,59,69]]+['53391550','53391560']
with zipfile.ZipFile(out/'index.zip') as z:
    items=[i for i in z.infolist() if '/bldg/' in i.filename and i.filename.endswith('.gml') and Path(i.filename).name[:8] in tiles]
    print(len(items),flush=True)
    with ThreadPoolExecutor(4) as pool:list(pool.map(fetch,items))
