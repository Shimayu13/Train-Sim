"""Cache OSM snapshots, then project nodes into the M453 coordinate system."""
from pathlib import Path
from urllib.request import urlopen
import time
base=Path("Local/M455")
base.mkdir(exist_ok=True,parents=True)
boxes=['139.6190000,35.4670000,139.6350000,35.4780000',
       '139.6290000,35.4750000,139.6450000,35.4860000',
       '139.6370000,35.4830000,139.6540000,35.4950000',
       '139.6460000,35.4920000,139.6620000,35.5040000',
       '139.6560000,35.5010000,139.6730000,35.5130000',
       '139.6670000,35.5080000,139.6830000,35.5190000',
       '139.6770000,35.5150000,139.6930000,35.5260000',
       '139.6870000,35.5210000,139.7010000,35.5320000',
       '139.6940000,35.5290000,139.7040000,35.5380000',
       '139.6520000,35.4840000,139.6660000,35.4950000',
       '139.6610000,35.4910000,139.6760000,35.5030000',
       '139.6700000,35.4990000,139.6830000,35.5110000',
       '139.6900000,35.5240000,139.7010000,35.5350000']
# Kawasaki to Shinagawa
for west,south in [(694,535),(702,542),(708,549),(710,556),(710,563),(713,570),(717,577),(721,584),(724,591),(727,598),(730,605),(731,612),(732,619),(733,626),(734,633)]:
    boxes.append(f"139.{west},35.{south},139.{west+16},35.{south+10}")
# Shinagawa to Tokyo and the northern throat
for west,south in [(739,640),(743,647),(748,654),(751,661),(754,668),(758,675),(762,682)]:
    boxes.append(f"139.{west},35.{south},139.{west+14},35.{south+10}")
for i,bounds in enumerate(boxes):
    path=base/f"{i}.osm"
    if not path.exists():
        with urlopen("https://api.openstreetmap.org/api/0.6/map?bbox="+bounds,timeout=90) as response:
            data=response.read()
        path.write_bytes(data)
        time.sleep(2)
import xml.etree.ElementTree as ET,glob,json
n={};w={}
for f in [str(base/f'{i}.osm') for i in range(len(boxes))]+['Local/M453/b17.osm','Local/M453/b16.osm']:
 for _,e in ET.iterparse(f):
  if e.tag=='node':
   n[e.get('id')]=[round((float(e.get('lon'))-139.531)*90900,2),round((float(e.get('lat'))-35.354)*110950,2)]
   e.clear()
  if e.tag=='way':
   t={a.get('k'):a.get('v') for a in e.findall('tag')}
   if t.get('railway') in ['platform','rail'] or 'building' in t or 'highway' in t or 'waterway' in t:
    w[e.get('id')]=[[a.get('ref') for a in e.findall('nd')],t]
   e.clear()
json.dump([n,w],open('Local/M455/map.json','w'))
