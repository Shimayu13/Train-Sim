"""Locate road crossings in cached OpenStreetMap data (© OSM contributors, ODbL)."""
import csv
import glob
import json
import math
import xml.etree.ElementTree as ET

t=list(csv.reader(open('Local/M453/tokaido.csv')))[1:]
t=[list(map(float,p)) for p in t][5400::10]
out={}
for file in sorted(glob.glob('Local/M453/b*.osm')):
    root=ET.parse(file)
    nodes={v.get('id'):((float(v.get('lon'))-139.531)*90900,(float(v.get('lat'))-35.354)*110950) for v in root.iter('node')}
    for w in root.iter('way'):
        tags={v.get('k'):v.get('v') for v in w.iter('tag')}
        if not tags.get('highway') or not (tags.get('bridge') or tags.get('tunnel')):continue
        p=[nodes[n.get('ref')] for n in w.iter('nd') if n.get('ref') in nodes]
        for a,b in zip(p,p[1:]):
            if max(a[1],b[1])<5270:continue
            q=min(t,key=lambda v:(v[1]-(a[0]+b[0])/2)**2+(v[2]-(a[1]+b[1])/2)**2)
            def lat(c):return (c[0]-q[1])*q[4]-(c[1]-q[2])*q[3]
            if lat(a)*lat(b)>0 or math.dist(a,q[1:3])>math.dist(a,b)+15:continue
            out[w.get('id')]=[q[0],tags.get('highway'),tags.get('bridge'),p]
json.dump(out,open('Local/M453/roads.json','w'))
for m,k,h,p in sorted(out.values()):print(m,k,h)
