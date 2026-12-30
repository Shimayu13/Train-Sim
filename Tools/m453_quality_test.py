"""Small deterministic failure cases. Run with Blender's Python."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from m453_quality import compare,terrain_hits,require
import numpy as np

for tag in ('walls','rail','leaves'):
    ref={tag:[50,80,0]}
    require(not compare({tag:[30,80,1]},ref),'threshold boundary')
    require(compare({tag:[50,0,1]},ref)==[f'{tag} 100m 80 -> 0'],'missing geometry')

# A triangle spanning the cab, a valid tunnel roof, a horizontal miss and
# a degenerate projection (vertical wall).
probe=np.array([[10300,.25,.25,0],[10301,1,1,0]])
face=np.array([[[0,2,0],[1,2,0],[0,2,1]]],dtype=float)
for tri in (face,face[:,::-1]):
    require(terrain_hits(tri,probe)==[10300],'intrusion')
    require(not terrain_hits(tri+[0,5,0],probe),'roof')
    require(not terrain_hits(tri-[0,3,0],probe),'subgrade')
require(not terrain_hits(face*[1,1,0],probe),'vertical')
print('PASS quality checks')

from route_sections import splice, boundaries, island, verify_piers
from route_audit import surface, strike
from m3_track import bed_profile
def rejects(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('invalid geometry accepted')

r=np.column_stack((np.arange(500),np.zeros((500,2))))
require(np.allclose(splice(r[:340],r[200:]),r),'join')
rejects(lambda:splice(r[:300],r[200:]+[0,8,0]))
rejects(lambda:boundaries(np.arange(500),[(40,'a'),(20,'b')]))
platform=np.stack([r,r+[0,6,0]],1)
require(len(island(platform))==332,'301 m formation')
rejects(lambda:island(platform[:300]))
rejects(lambda:island(platform*[1,.3,1]))
corners=np.array([[x,y,z] for x in (-.66,.66) for y in (-.66,.66) for z in (0,6)])
verify_piers(corners,[(0,0,0,6)])
rejects(lambda:verify_piers(corners[:-1],[(0,0,0,6)]))
require(bed_profile()[1][1]==-.184,'bed height')
for h,hit in [(-.184,True),(-1.,False)]:
    require(strike(surface(face+[0,h-2,0]),(.2,0,.2),(0,-1,0),.63)==hit,'unsupported track')
print('PASS section, platform, pier and bed checks')
