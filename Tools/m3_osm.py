"""Ofuna-Totsuka OSM rail survey. © OpenStreetMap contributors, ODbL 1.0."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np

asset=Path(__file__).with_name('m3_osm.json')
keys=[
[136014448,396750661,1370477617,1370477618,136024648,525540615,525540607,136035888],
[741932698,1370477613,1370477614,136027733,525540655,1317073975],
[364725268,1370477615,1370477616,136027732,525540633,1317073973],
[136014424,396750662,749385246,1370477619,1370477620,254608630,749385247,525540601,525540602,136014438],
[396750667,1366706582,1370477621,1370477622,136035895,136035890,136035902,254608627,525540628,525540622,1055581524],
[396750665,1366706581,1370477623,1370477625,136024643,525540600,525540599,332755285],
[24301682,140756381,295121067,1370477628,1370477624],[136014427,1370477627,1370477626],[136017844,136017847]]

groups=dict(zip(('main','west','east','down','yu','yd','n9','n10','link'),keys))
groups.update(switches=[136017852,136015848,382829619,217548318,136014432,136014433,
    396750664,396750663,136014445,136014447,364965050,1370477631,1370477629,1370477630,
    254608628,254608629,254608631,254608632])
platforms=[157326274,157326277,136014444,157326279,157326280,136024642,136024641]
boxes={'south':'139.5278,35.3532,139.5338,35.3686','middle':'139.5282,35.3684,139.5362,35.382',
       'north':'139.5320,35.3818,139.5375,35.396','station':'139.5320,35.3995,139.5368,35.4035',
       'totsuka':'139.5340,35.3955,139.5368,35.3996'}

def extract():
    nodes,ways={},{}
    wanted=set(sum(groups.values(),[])+platforms)
    for name in boxes:
        file='totsuka.osm' if name=='totsuka' else 'rail-'+name+'.osm'
        for _,a in ET.iterparse(Path('Local/M3')/file):
            if a.tag=='node':
                nodes[a.get('id')]=[round((float(a.get('lon'))-139.531)*90900,3),
                                   round((float(a.get('lat'))-35.354)*110950,3)]
                a.clear()
            elif a.tag=='way':
                k=int(a.get('id'))
                if k in wanted: ways[k]=[b.get('ref') for b in a.findall('nd')]
                a.clear()
    for branch,parents in [(136017852,[1370477615,136017844]),(136015848,[1370477613,136017844]),
                           (382829619,[24301682,136014427]),(217548318,[136014427,24301682]),
                           (1370477631,[525540615,525540601])]:
        for end,parent in zip((0,-1),parents):
            assert ways[branch][end] in ways[parent]
    data={k:[nodes[i] for i in ways[k]] for k in sorted(wanted)}
    asset.write_text(json.dumps(data,ensure_ascii=False).replace(']], "',']],\n"')+'\n')

def survey(line):
    ways=json.loads(asset.read_text())
    x,y=line.T
    e,n=np.gradient(line,axis=0).T
    result={}
    for name,ids in groups.items():
        if name=='switches':continue
        p=np.array(sorted({tuple(pt) for k in ids for pt in ways[str(k)]},key=lambda a:a[1]))
        u=0
        for _ in range(6):
            u=(np.interp(y-u*e,p[:,1],p[:,0])-x)*n+u*e*e
        result[name]=u
    for k in groups['switches']:
        pts=np.array(ways[str(k)])
        result[k]=[int(np.argmin(np.sum((line-pt)**2,axis=1)))-50 for pt in pts]
    # Slice the closed platform outlines along track normals. Keep only full
    # sections, excluding clipped slivers at the oblique platform ends.
    result['islands']=[]
    for key in platforms:
        poly=np.array(ways[str(key)])
        samples=[]
        for i in (range(1,150) if key not in platforms[-2:] else range(5050,5450)):
            dx,dy=(poly-line[i]).T
            t=dx*e[i]+dy*n[i]
            u=dx*n[i]-dy*e[i]
            hits=np.where((t[:-1]<0)!=(t[1:]<0))[0]
            if len(hits)!=2:continue
            cross=u[hits]-t[hits]*np.diff(u)[hits]/np.diff(t)[hits]
            width=abs(cross[1]-cross[0])
            if width>4: samples.append((i-50,width))
        stations,widths=np.array(samples).T
        result['islands'].append((int(stations[0]),int(stations[-1]),
            smooth(np.interp(np.arange(len(line))-50,stations,widths),15)))
    return result

def smooth(values,size):
    w=np.hanning(size)
    return np.convolve(np.pad(values,size//2,mode='edge'),w/w.sum(),'valid')

def correct(corridor):
    line=corridor[250:].copy()
    data=survey(line)
    d=np.arange(len(line))-50
    # Ease into fixed platform endpoints. Suppress single-node errors and retain
    # the RailCL curvature where OSM spans a bend with a long straight chord.
    delta=smooth(data['main'],141)
    weight=np.interp(d,[0,130,4750,5100,5260,5400],[0,1,1,.65,.65,0])
    shift=smooth(delta*weight,151)
    axis=np.gradient(line,axis=0)
    moved=line+shift[:,None]*axis[:,::-1]*[1,-1]
    # Remove short waves from the combined map traces without shrinking
    # long circular arcs. Reflect each end about its tangent extension.
    def lowpass(points):
        pad=np.pad(points,((100,100),(0,0)),mode='reflect',reflect_type='odd')
        w=np.hanning(201)
        return np.column_stack([np.convolve(v,w/w.sum(),'valid') for v in pad.T])
    filtered=lowpass(moved)
    moved=2*filtered-lowpass(filtered)
    dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(moved,axis=0),axis=1))]
    dist-=dist[50]
    new=np.column_stack([np.interp(d,dist,col) for col in moved.T])
    new+=np.maximum(d-dist[-1],0)[:,None]*axis[-1]
    corridor[250:]=new
    return survey(new)

if __name__=='__main__':
    extract()
