"""M3.1. Metres along RailCL-derived running path. Local control points are estimates."""
import numpy as np

roads=(-11.2,0,4.4,15.6,20,31.2,35.6,46.8)
freight=(-21.2,-16.7)
negishi=(51.2,62.4)
up=roads[4]
yard=14.9
# Even stations for 2 m switch mesh, centres from OSM shared nodes.
totsuka_crossings=((up,0,4834,4898),(roads[2],roads[6],4888,4954))
ends={roads[0]:236,roads[3]:452,roads[7]:480,roads[5]:436}
def active(s):
    return freight+tuple(r for r in roads if s<ends.get(r,6000))+(negishi if s<1240 else ()) + ((yard,) if 4576<=s<4884 else ())

def sample(a,s):
    u=s+50
    i=int(u)
    return a[i]+(u-i)*(a[i+1]-a[i])

def alignment(line):
    d=np.arange(len(line))-50
    def ramp(a,b):
        t=np.clip((d-a)/(b-a),0,1)
        return t**3*(10+t*(-15+6*t))
    def spline(*knots):
        y=np.full(len(d),float(knots[0][1]))
        for (a,x),(b,z) in zip(knots,knots[1:]):
            y+=(z-x)*ramp(a,b)
        return y
    # Each road has its own horizontal and vertical profile; end on parent tangent.
    # Through freight tracks fan out to admit the Negishi freight connector.
    # Keep the freight pair beside the nearest passenger road through the station fan.
    east=spline((80,-16.7),(290,-8.4),(530,-4.8),(1490,-4.8),(1910,-10.5),
                (4720,-10.5),(4830,-8.6),(4900,-8.6),(5032,-16.5))
    spread=spline((70,4.5),(320,10.4),(880,10.4),(1190,4.5))
    lateral={
        yard:spline((4576,15.7),(4660,16.2),(4768,14.9),(4884,15)),
        freight[0]:east-spread,
        freight[1]:east,
        negishi[0]:spline((105,51.2),(480,29),(800,22),(940,22))+24*(np.clip((d-940)/300,0,1)**2),
        negishi[1]:spline((105,62.4),(480,33.5),(800,26.5),(940,26.5))+24*(np.clip((d-940)/300,0,1)**2),
        roads[0]:spline((16,-11.2),(236,0)),
        roads[1]:np.zeros(len(d)),
        roads[2]:spline((480,4.4),(1250,4.65),(2400,4.4),(4210,4.65),(4900,4.4)),
        roads[3]:spline((84,15.6),(452,4.4)),
        up:spline((84,20),(530,12),(1640,11),(2080,-6),(4720,-6),(4830,-4.1),(4900,-4.1),(5032,-12)),
        roads[6]:spline((84,35.6),(530,17),(1660,16),(2400,9.3),(4210,9.3),(4560,9.1),(4820,8.6),(4954,8.6),(5032,16.4)),
    }
    approach=d>=2080
    assert np.allclose((lateral[up]-east)[approach],4.5)
    lateral[roads[5]]=lateral[up]+11.2*(1-ramp(80,436))
    for i,a,b in [(7,320,480)]:
        road=spline((84,roads[i]),(415,26))
        lateral[roads[i]]=road+(lateral[roads[i-1]]-road)*ramp(a,b)
    lift=spline((1270,0),(1710,10),(1990,10),(2460,0))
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
    for road,end in ends.items():
        parent={roads[0]:0,roads[3]:4.4,roads[5]:20,roads[7]:35.6}[road]
        assert abs(lateral[road][end+50]-lateral[parent][end+50])<1e-6
    assert np.isfinite(profile).all() and abs(profile[:,1]).max()<.006
    for i in range(50,5401):
        live=active(i-50)
        assert len(live)==(8 if i<1290 else 6)+(yard in live) or i<530
        for j,x in enumerate(live):
            for y in live[j+1:]:
                if x in ends or y in ends:
                    if (x,y) in [(roads[0],0),(4.4,roads[3]),(roads[4],roads[5]),(roads[6],roads[7])]: continue
                if abs(lateral[x][i]-lateral[y][i])<3.9:
                    assert up in (x,y) and lift[i]>=9.5,(i-50,x,y)
    print('ALIGNMENT peak grade/cant',abs(profile[:,1]).max(),abs(bank).max())
    return lateral,lift,profile
