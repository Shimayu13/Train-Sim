"""Build an offline comparison page from m3_inspect output."""
import json,sys
from pathlib import Path
root=Path(sys.argv[1] if len(sys.argv)>1 else 'Local/M3/Review')
rows={}
for path in sorted(root.glob('[TY]-*-*.json')):
    d=json.loads(path.read_text())
    assert (root/d['img']).read_bytes()[:8]==b'\x89PNG\r\n\x1a\n'
    rows[d['line'],d['view'],d['m']]=d
assert rows
refs={}
for line,points in [('T',[4970,5000,5060,5100,5160,5220,5250,5300,5330]),
                    ('Y',[5000,5060,5120,5180,5220,5250,5300,5330])]:
    refs[line]=[dict(img=f'{line}{i}.jpg',m=m) for i,m in enumerate(points,1)
                if (root/f'{line}{i}.jpg').exists()]
page=Path(__file__).with_suffix('.html').read_text()
(root/'index.html').write_text(page.replace('/*DATA*/',json.dumps([list(rows.values()),refs])))
print(len(rows),'views',sum(map(len,refs.values())),'photos')
