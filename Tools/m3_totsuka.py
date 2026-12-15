"""Check model chainages against a local OSM extract. © OpenStreetMap contributors."""
import xml.etree.ElementTree as ET
from m3_survey import folder, sample
from m3_alignment import totsuka_crossings

def check():
    root=ET.parse(folder/'totsuka.osm')
    nodes={n.get('id'):n for n in root.findall('node')}
    ways={int(w.get('id')):w for w in root.findall('way')}
    route={s:sample(s)[:2] for s in range(4400,5201)}

    def stations(key):
        result=[]
        for ref in ways[key].findall('nd'):
            node=nodes[ref.get('ref')]
            x=(float(node.get('lon'))-139.531)*90900
            y=(float(node.get('lat'))-35.354)*110950
            result.append(min(route,key=lambda s:(route[s][0]-x)**2+(route[s][1]-y)**2))
        return sorted(result)

    # Explicit way pairs avoid treating every crossover or yard lead as a diamond.
    pairs=((254608628,254608629),(254608631,254608632))
    for pair,(_,_,a,b) in zip(pairs,totsuka_crossings,strict=True):
        for key in pair:
            actual=stations(key)
            expected=[a,(a+b)//2,b]
            print(key,actual,expected)
            assert len(actual)==3 and max(abs(x-y) for x,y in zip(actual,expected))<=2
    for key in (1370477629,1370477630):
        assert ways[key].find("tag[@k='service']").get('v')=='yard'
        print('yard',key,stations(key))

if __name__=='__main__':
    check()
