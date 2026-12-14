import json,math
from pathlib import Path
from urllib.parse import urljoin
folder=Path('Local/M3')
def leaves(node):
    a,b,c,d=map(math.degrees,node['boundingVolume']['region'][:4])
    if a>139.536 or c<139.526 or d<35.352 or b>35.365:return
    if not node.get('children') and 'content' in node:yield node['content']['uri']
    for child in node.get('children',[]):yield from leaves(child)
for city in ['14115','14204']:
    url=json.loads((folder/(city+'.json')).read_text())['root']['children'][0]['content']['uri']
    for file in leaves(json.loads((folder/(city+'-set.json')).read_text())['root']):
        print(folder/(city+'-'+Path(file).name),urljoin(url,file))
