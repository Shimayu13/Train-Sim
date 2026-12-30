"""Metres along the RailCL/OSM running path. Platform and vertical constraints are estimates."""
import numpy as np
from m3_osm import smooth,survey

roads=(-11.2,0,4.4,15.6,20,31.2,35.6,46.8)
freight=(-21.2,-16.7)
negishi=(51.2,62.4)
up=roads[4]
yard=14.9
platform_gap=1.65
# Even stations for 2 m switch mesh, centres from OSM shared nodes.
totsuka_crossings=((up,0,4838,4902),(roads[2],roads[7],4892,4958))
ends={roads[0]:164,roads[3]:164,roads[6]:272,roads[5]:284}
def active(s):
    return freight+tuple(r for r in roads if s<ends.get(r,6000))+(negishi if s<1320 else ()) + ((yard,) if 4580<=s<4888 else ())

def sample(a,s):
    u=s+50
    i=int(u)
    return a[i]+(u-i)*(a[i+1]-a[i])

JO_HEIGHT=9.15

def alignment(line,stations=True,refine_approach=True,compact=True):
    d=np.arange(len(line))-50
    def ramp(a,b):
        t=np.clip((d-a)/(b-a),0,1)
        return t**3*(10+t*(-15+6*t))
    def spline(*knots):
        y=np.full(len(d),float(knots[0][1]))
        for (a,x),(b,z) in zip(knots,knots[1:]):
            y+=(z-x)*ramp(a,b)
        return y
    osm=survey(line)
    if stations:
        from m4_stations import taper
        taper(osm)
    def measured(name):
        return smooth(osm[name]-osm['main'],81)
    def blend(a,b,t):
        return a+(b-a)*t
    # Anchor the running road, then fit both edges of each surveyed island.
    spans=[width+2*platform_gap for _,_,width in osm['islands']]
    first,third,fifth,seventh_span,ninth,t_up,t_down=spans
    run=ramp(60,300)*(1-ramp(4958,5032))
    down=blend(4.4,measured('down').clip(4,5.3),run)
    fourth=down+blend(third,spline((28,10.5),(90,5.3),(164,0)),ramp(26,90))
    yu=blend(np.maximum(fourth+4,measured('yu')),measured('yu'),ramp(80,162))
    yu=blend(np.maximum(yu,down+4),yu,ramp(1860,1910))
    yu=blend(yu,np.minimum(yu,-4.05),ramp(1990,2040))
    yu=blend(yu,-t_up,ramp(4904,5048))
    if stations and refine_approach:
        # Ease the reverse bend between the crossover and the Kashio bridge.
        # Keep the adjacent freight pair, turnout toe and bridge staircase fixed.
        k=np.exp(-.5*(np.arange(-135,136)/45)**2)
        eased=np.convolve(yu,k/k.sum(),mode='same')
        f=np.clip(np.minimum(d-4902,5172-d)/75,0,1)
        approach=(eased-yu)*f*f*(3-2*f)
    yd=np.maximum(measured('yd'),down+4)
    yd=blend(np.maximum(yd,yu+4),yd,ramp(1860,1910))
    yd=blend(yd,down+t_down,ramp(4960,5039))

    one=blend(-first,spline((26,-9.6),(84,-4.15),(164,0)),ramp(27,84))
    east=blend(-first-4.25,np.minimum(measured('east'),-4.05),ramp(16,168))
    east=np.minimum(east,np.minimum(yu,0)-4.05)
    east=blend(east,yu-4.5,ramp(4860,5020))
    east=np.minimum(east,one-4.05)
    west=blend(east-4.4,measured('west'),ramp(12,150))
    west=np.minimum(west,east-4.05)
    west=blend(west,east-4.5,ramp(4860,5020))
    if stations and refine_approach: yu=yu+approach
    sixth=blend(yu+fifth,spline((80,28),(144,21.4),(182,18.7)),ramp(80,144))
    sixth=blend(sixth,yu,ramp(182,284))
    sixth=np.maximum(sixth,yu+4*(1-ramp(182,284)))
    seventh=np.maximum(sixth+4,blend(spline((38,34),(144,24.2),(182,22.7)),yd,ramp(182,272)))
    eighth=blend(seventh+seventh_span,yd,ramp(38,130))
    n9=np.maximum(eighth+4,measured('n9'))
    n10=np.maximum(n9+4,blend(n9+ninth,measured('n10'),ramp(-30,78)))
    lateral={
        yard:yd+spline((4580,6.9),(4772,6.2),(4888,6.4)),
        freight[0]:west,freight[1]:east,negishi[0]:n9,negishi[1]:n10,
        roads[0]:one,
        roads[1]:np.zeros(len(d)),roads[2]:down,
        roads[3]:fourth,
        up:yu,roads[5]:sixth,roads[6]:seventh,roads[7]:eighth,
    }
    # Filter after clipping and blending: taking a min/max of smooth paths
    # can create a kink where the controlling path changes. Use the same
    # positive weights for adjacent roads to preserve their separation.
    parents={roads[0]:0,roads[3]:4.4,roads[5]:up,roads[6]:roads[7]}
    for r in lateral:
        lateral[r]=smooth(lateral[r],145)
    for r,parent in parents.items():
        end=ends[r]
        # Match both the position and tangent of the stock road at the toe.
        gap=lateral[r]-lateral[parent]
        length=76
        i=end-length+50
        t=np.clip((d-end+length)/length,0,1)
        slope=(gap[i+1]-gap[i-1])*.5
        closing=(1-t)**2*((1+2*t)*gap[i]+t*length*slope)
        lateral[r][i:]=(lateral[parent]+closing)[i:]
    peak=JO_HEIGHT if compact else 10.0
    lift=spline((1410,0),(1860,peak),(2070,peak),(2480,0))
    # GSI DEM5A ground medians (Tools/m3_survey.py), not railhead surveys.
    # Bridge voids and isolated peaks omitted. Round the vertical transitions.
    terrain=np.interp(d,[0,300,800,1200,1600,2400,3400,4400,4750,5030,5350],
                      [10.32,10.32,11.4,10.75,11.5,11.6,11.6,13.1,13.1,14.0,14.0])
    window=np.hanning(241)
    height=np.convolve(np.pad(terrain,120,mode='edge'),window/window.sum(),'valid')-10.32
    tangent=np.gradient(line,axis=0)
    angle=np.unwrap(np.arctan2(tangent[:,0],tangent[:,1]))
    kernel=np.hanning(105)
    curvature=np.convolve(np.gradient(angle),kernel/kernel.sum(),'same')
    bank=-np.clip(curvature*28,-.068,.068)*ramp(245,430)*(1-ramp(4050,4180))
    profile=np.column_stack((height,np.gradient(height),bank,curvature))
    assert np.max(abs(np.diff(yu)))<.25
    for road,end in ends.items():
        parent=parents[road]
        assert abs(lateral[road][end+50]-lateral[parent][end+50])<1e-6
    assert np.isfinite(profile).all() and abs(profile[:,1]).max()<.006
    for i in range(50,5401):
        live=active(i-50)
        assert len(live)==(8 if i<1370 else 6)+(yard in live) or i<530
        for j,x in enumerate(live):
            for y in live[j+1:]:
                if x in ends or y in ends:
                    if (x,y) in [(roads[0],0),(4.4,roads[3]),(roads[4],roads[5]),(roads[6],roads[7])]: continue
                if abs(lateral[x][i]-lateral[y][i])<3.9:
                    assert up in (x,y) and lift[i]>=peak-.05,(i-50,x,y,lateral[x][i],lateral[y][i])
    print('ALIGNMENT peak grade/cant',abs(profile[:,1]).max(),abs(bank).max())
    return lateral,lift,profile
