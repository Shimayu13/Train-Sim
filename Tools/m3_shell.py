"""Shared wide-body commuter shell. Metres, railhead datum, local Z along car."""
from math import sin,cos,pi
from m3_faces import GLASS,STEEL,cab_face

def shell(code,end,double,low,high,verts,box):
    early=code=='231'
    flush=code.startswith('235')
    w=1.45 if double else 1.475
    steel=STEEL|0xbfc4c6
    frame=STEEL|0x90999e
    glass=GLASS|(0x213d40 if early else 0x1e313b)
    seal=0x252c31
    za=-9.24 if end==-1 else -9.75
    zb=9.24 if end==1 else 9.75
    def quad(a,b,c,d,color):
        verts.extend((*p,color) for p in (a,b,c,a,c,d))
    def sweep(a,b,color):
        quad((*a,za),(*a,zb),(*b,zb),(*b,za),color)
    # Narrow sill, straight window belt, curved shoulder and shallow crowned roof.
    top=4.07 if double else 3.86
    eave=top-.325
    profile=[(1.35,.99),(1.36,1.14),(w-.014,1.75),(w,1.91),(w,eave)]
    if double:
        profile=[(w,.99),(w,eave)]
    for i in range(1,7):
        t=i*pi/12
        profile.append((w-.33+.33*cos(t),eave+.245*sin(t)))
    for i in range(1,6):
        u=1-i/5
        profile.append(((w-.33)*u,top-.08*u*u))
    for sign in (-1,1):
        arc=[(sign*x,y) for x,y in profile]
        for i,(a,b) in enumerate(zip(arc,arc[1:])):
            sweep(a,b,steel if i<9 else 0x959ea2)
            for z in (za,zb):
                verts.extend([(*a,z,frame),(*b,z,frame),(0,2.25,z,frame)])
        sweep((0,.99),arc[0],seal)
        for z in (za,zb):
            verts.extend([(0,.99,z,frame),(*arc[0],z,frame),(0,2.25,z,frame)])
    if end:cab_face(code,end,low,high,verts,box)
    for s in (-1,1):
        if s!=end:box(0,2.24,s*9.875,1.23,2.25,.25,seal)
    if double:
        box(0,.712,0,2.9,.56,10.6,steel)
    for sign in (-1,1):
        # Apply overlays along the tapered wall so lower stripes don't float.
        def surf(z,y,d):
            x=w
            if y<1.91 and not double:
                x=w-.014*(1.91-y)/.16 if y>=1.75 else 1.36+(w-.014-1.36)*(y-1.14)/.61
            return (sign*(x+d),y,z)
        def bar(a,b,h,t,c,d):
            cuts=[h]+[k for k in (1.75,1.91) if h<k<t]+[t]
            for y,Y in zip(cuts,cuts[1:]):
                quad(surf(a,y,d),surf(b,y,d),surf(b,Y,d),surf(a,Y,d),c)
        def pane(z,y,width,height,door=False):
            radius=(.094 if early or double else .035) if door else (.078 if early else .049)
            # Rounded perimeter, reveal, rubber gasket and inset tinted pane.
            def loop(inset,depth):
                points=[]
                for j,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                    for i in range(3):
                        angle=(j+i*.5)*pi/2
                        points.append(surf(z+u*(width/2-radius)+(radius-inset)*cos(angle),
                                           y+v*(height/2-radius)+(radius-inset)*sin(angle),depth))
                return points
            outer=loop(0,.016)
            rim=loop(.012,.021)
            inner=loop(.026,.009)
            for i in range(len(outer)):
                quad(outer[i-1],outer[i],rim[i],rim[i-1],steel if door or early else frame)
                quad(rim[i-1],rim[i],inner[i],inner[i-1],seal)
                verts.extend([(*inner[i-1],glass),(*inner[i],glass),(*surf(z,y,.009),glass)])
        if not flush:
            box(sign*(w+.009),eave,(za+zb)/2,.034,.052,zb-za,frame)
            box(sign*(w+.018),eave+.024,(za+zb)/2,.032,.014,zb-za,steel)
        else:
            bar(za,zb,eave-.027,eave-.012,frame,.001)
        bar(za,zb,eave-.202,eave-.039,high if flush else low,.003)
        if flush:bar(za,zb,eave-.072,eave-.04,low,.004)
        if double:
            doors=[-7.85,7.85]
            for y in (1.17,3.04):
                for i in range(-3,4):pane(i*1.45,y,1.365,.79)
            for s in (-1,1):
                for u in (5.97,6.88,9.01):pane(s*u,2.61,.74,.88)
        else:
            doors=[-6.9,-2.3,2.3,6.9]
            if end:doors[0 if end<0 else -1]-=.69*end
            for a,b in zip(doors,doors[1:]):
                center=(a+b)/2
                span=b-a-1.94
                for j in (-1,1):
                    pane(center+j*span/4,2.651,span/2-.025,.97)
                bar(center-.023,center+.023,2.17,3.135,frame if early else seal,.018)
                bar(center-span/2,center+span/2,2.133,2.157,frame,.012)
            for s in (-1,1):
                if s!=end:pane(s*8.62,2.651,1.08,.97)
                else:
                    a=s*7.72
                    bar(a-.38,a+.38,1.15,3.23,seal,.004)
                    bar(a-.35,a+.35,1.17,3.2,steel,.006)
                    pane(a,2.69,.47,.91,True)
                    pane(s*8.71,2.72,.83,.93)
                    bar(a-.25,a-.222,1.99,2.2,frame,.015)
            bar(4.05,5.03,3.31,3.52,seal,.01)
            bar(4.18,4.83,3.39,3.43,0xf5ac65,.012)
        for z in doors:
            half=.405 if double else .65
            bar(z-half-.045,z+half+.045,1.125,3.22,seal,.003)
            bar(z-half,z+half,1.14,3.19,STEEL|0xa6afb3,.005)
            bar(z-half-.04,z+half+.04,1.12,1.15,frame,.013)
            if double:pane(z,2.61,.47,.935,True)
            else:
                for j in (-1,1):pane(z+j*.325,2.63,.405,.925,True)
                bar(z-.014,z+.014,1.15,3.19,seal,.014)
            for j in (-1,1):
                a=z+j*(half+.052)
                bar(a-.015,a+.015,1.16,3.21,steel,.012)
        # Break the livery at the meeting rails of the sliding doors.
        edges=[za,zb] if double else [za]+[v for z in doors for v in (z-.016,z+.016)]+[zb]
        for a,b in zip(edges[::2],edges[1::2]):
            bar(a,b,1.69,1.895,low,.007)
            bar(a,b,1.895,2.003,high,.007)
