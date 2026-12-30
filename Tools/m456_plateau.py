"""Selective download of MLIT PLATEAU Tokyo 2025 CityGML v4."""
from pathlib import Path
import subprocess,struct,zipfile,zlib
from concurrent.futures import ThreadPoolExecutor
import sys
out=Path('Local/M456')/sys.argv[1]
out.mkdir(exist_ok=True,parents=True)
from m456_sources import URLS
url=URLS[sys.argv[1]]
def get(spec):
    return subprocess.check_output(['curl','-fsSL','--retry','3','-r',spec,url])
end=get('-65536')
size,start=struct.unpack_from('<II',end,end.rindex(b'PK\x05\x06')+12)
if start==0xffffffff:
    size,start=struct.unpack_from('<QQ',end,end.rindex(b'PK\x06\x06')+40)
with (out/'index.zip').open('wb') as f:
    f.seek(start)
    f.write(get(f'{start}-{start+size-1}'))
    f.write(end[end.rindex(b'PK\x06\x06' if b'PK\x06\x06' in end else b'PK\x05\x06'):])
def fetch(i):
    dst=out/Path(i.filename).name
    if dst.with_suffix('.gml.gz').exists():return
    if dst.exists() and dst.stat().st_size==i.file_size:return
    raw=get(f'{i.header_offset}-{i.header_offset+i.compress_size+1023}')
    assert raw[:4]==b'PK\x03\x04',raw[:4]
    pos=30+sum(struct.unpack_from('<HH',raw,26))
    body=raw[pos:pos+i.compress_size]
    if i.compress_type==8:body=zlib.decompress(body,-15)
    assert zlib.crc32(body)==i.CRC
    dst.write_bytes(body)
    print(dst.name,len(body),body.count(b'lod2Solid'),flush=True)
tiles=['53393558','53393559','53393548','53393549','53393528','53393518']
tiles+=[ '53393569','53393579','53393670','53393680','53393690','53394600','53394601','53394610','53394611','53394621']
with zipfile.ZipFile(out/'index.zip') as z:
    items=[i for i in z.infolist() if '/bldg/' in i.filename and i.filename.endswith('.gml') and Path(i.filename).name[:8] in tiles]
    print(len(items),flush=True)
    with ThreadPoolExecutor(4) as pool:list(pool.map(fetch,items))
