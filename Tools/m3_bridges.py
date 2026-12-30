"""OSM centreline control points (© OpenStreetMap contributors, ODbL).
Coordinates: lateral offset and distance from Ofuna. Width and height estimated.
"""
import numpy as np

# way, deck width, surface height, lanes animated, plan
plans=[
 (286898751,12,18,True,[(-175,891),(-76,895),(-36,897),(52,901),(79,906),(120,921)]),
 (808326960,11,20,False,[(-141,1278),(-88,1260),(-35,1246),(57,1228),(115,1218),(165,1210)]),
 (927835531,11,20,False,[(-141,1291),(-88,1272),(-32,1258),(59,1242),(116,1230),(165,1222)]),
 (125895157,6,9,True,[(-74,1536),(5,1548),(72,1556)]),
 (189366475,3,8,False,[(-27,2458),(19,2458)]),
 (125845204,14,10,True,[(-134,2810),(-83,2813),(-64,2816),(-43,2821),(-22,2827),(6,2838),(36,2850),(125,2882)]),
 (266066957,10,9,True,[(-183,3846),(-17,3842),(3,3842),(11,3841),(17,3839),(25,3834),(32,3827),(36,3819),(39,3808),(40,3799),(41,3756),(41,3743),(45,3728)]),
 (189344167,3,8,False,[(-24,4452),(21,4451)]),
 (525291166,5,9,False,[(-52,5244),(-47,5337),(-43.6,5361),(-18,5369),(21,5382),(25,5384),(24,5396)])]

def build(point,tracks,quad,dst,ring=False,entry=False):
    traffic=[]
    for way,w,h,cars,knots in plans:
        if entry and way==189344167: knots=[(-19.9,4452),(15.8,4451)]
        p=np.array([point(x,h,t) for x,t in knots])
        if way==125845204:
            # Opposite carriageway 377816369, shared slab and sidewalks.
            p=(p+np.array([point(x,h,t) for x,t in [(-134,2801),(-83,2804),(-64,2807),(-43,2812),(-22,2819),(6,2829),(36,2840),(125,2871)]]))/2
            w=24
        arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
        u=np.linspace(0,arc[-1],int(arc[-1]/2)+2)
        path=np.column_stack([np.interp(u,arc,c) for c in p.T])
        # Soften the road bends and lower the long approach spans.
        for _ in range(4):
            path[1:-1]=(path[2:]+2*path[1:-1]+path[:-2])/4
        if cars and way!=286898751:
            path[:,1]-=np.maximum(0,65-np.minimum(u,u[-1]-u))*.055
        right=np.cross(np.gradient(path,axis=0),[0,1,0])
        right/=np.linalg.norm(right,axis=1)[:,None]
        def strip(x,y,width,depth,color,start=0,stop=len(path)-1,post=False):
            corners=[path+right*(x+dx*width/2)+[0,y+dy*depth/2,0] for dx,dy in [(-1,-1),(-1,1),(1,1),(1,-1)]]
            if post:
                assert stop==start+1
                for row in corners:
                    row[stop]=row[start]+.04*(row[stop]-row[start])
            for a,b in zip(corners,corners[1:]+corners[:1]):
                for i in range(start,stop):quad(dst,a[i],a[i+1],b[i+1],b[i],color)
            for i in (start,stop):quad(dst,*(a[i] for a in corners),color)
        strip(0,-.45,w,.9,0x686f76)
        for s in (-1,1):
            # Keep a landing opening on the south-west and north-east sides.
            landing=entry and way==189344167
            span=(2 if landing and s<0 else 0,len(path)-1-(2 if landing and s>0 else 0))
            strip(s*(w/2-.14),.43,.27,.86,0xbac0bf,*span)
            strip(s*(w/2-.28),-.84,.49,.89,0x44708a)
            strip(s*(w/2-.12),.96,.12,.15,0x929fa4,*span)
            if cars:
                strip(s*(w/2-.57),.013,.11,.02,0xe3e1d5)
                traffic.append((path+right*s*w*.22,s))
        if cars:
            for i in range(0,len(path)-1,4):strip(0,.016,.15,.024,0xfff9da,i,min(i+2,len(path)-1))
        # Check the whole cross-section against every active track, including the link.
        piers=[]
        # Place both abutments first. Sample both ends of every pier footprint.
        def clear(i):
            for j in (i,i+1):
                samples=path[j]+right[j]*np.linspace(-w*.41,w*.41,round(w)+2)[:,None]
                if any(np.min(np.sum((tracks-a[[0,2]])**2,axis=1))<4.5**2 for a in samples):
                    return False
            return True
        for i in [0,len(path)-2,*range(1,len(path)-2)]:
            if any(abs(u[i]-u[k])<24 for k in piers):continue
            if not clear(i):continue
            piers.append(i)
            tall=path[i,1]+2
            strip(0,-tall/2-.9,min(w*.65,9),tall,0x999c9a,i,i+1)
            strip(0,-1.34,w*.82,.88,0xa9aca9,i,i+1)
        assert len(piers)>=2 and np.isfinite(path).all(),way
        assert max(np.linalg.norm(np.diff(path,axis=0),axis=1))<2.1
        if ring and way==125845204:
            from m46_ring import ring_road
            ring_road(strip,path,w,piers)
        if entry and way in (266066957,189344167):
            from m46_entry import overpass
            overpass(way,strip,path,w,piers)
        elif way in (189366475,189344167):
            for j,sign in [(0,1),(-1,-1)]:
                a=path[j]
                for k in range(40):
                    start=a+[0,-.2*k,sign*k*.31]
                    stop=start+[0,0,sign*.31]
                    for y,color in [(0,0xafb6b9),(-.22,0x747e85)]:
                        left=np.array([-1.25,y,0])
                        r=np.array([1.25,y,0])
                        quad(dst,start+left,stop+left,stop+r,start+r,color)
                    quad(dst,stop+left,stop+r,stop+r+[0,.22,0],stop+left+[0,.22,0],0x808487)
        print('DECK',way,w,len(piers),round(arc[-1],1))
    return traffic
