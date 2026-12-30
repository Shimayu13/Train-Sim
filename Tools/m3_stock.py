"""Parametric visual approximations. Local +Z is the leading end."""
# body, lower belt, upper belt, mask
paints={
 '233-3000':(0xc1c8cc,0x268349,0xf58923,0x303e46),
 '231':(0xb5bbbe,0x248544,0xf79130,0xedefe9),
 '235-1000':(0xcbd0cf,0x235783,0xeee1c0,0x224968),
 '233-1000':(0xc1c8cc,0x24aade,0x24aade,0x303e46),
 '233-6000':(0xc1c8cc,0x178549,0x91c52c,0x303e46),
 '257-2000':(0xeceeea,0x163e66,0x318db1,0x163e66),
 '257-2500':(0xeceeea,0x163e66,0x318db1,0x163e66),
 '259':(0xe2e5e5,0x33373c,0xd52822,0xbcc1c6),
 '261':(0x123653,0x145780,0xbda878,0x0b2538),
 'engine':(0x264775,0xe2e5dc,0x7394ab,0x254678)}
# Studio centres in metres, measured away from the Ofuna end of the train.
CENTRES=(9.82,29.82,49.82,70.07,90.57,110.82,130.82,150.82,170.82,190.82,
         210.948,230.948,250.948,270.948,290.948)
IMPORTED=('233-3000','231')

def spacing(series,i):
    if series == '261':
        import m3_saphir
        if m3_saphir.available():
            return m3_saphir.spacing(i)
    return CENTRES[i]-CENTRES[0] if series in IMPORTED else 20*i

def consist(series,n):
    if series == '261':
        import m3_saphir
        if m3_saphir.available():
            assert n == 8
            yield from (f'261:{i:02}' for i in range(1, 9))
            return
    from m3_commuter import PROFILES,members
    if series in PROFILES:
        yield from members(series,n)
        return
    if series in IMPORTED:
        assert n in (10,15)
        for i in range(1,n+1):
            yield f'{series}:10tail' if i==n==10 else f'{series}:{i:02}'
        return
    units={('257-2000',14):[('257-2000',9),('257-2500',5)],
           ('259',12):[('259',6)]*2}.get((series,n),[(series,n)])
    if n==15:
        main=11 if series.startswith('235') else 10
        units=[(series,n-main),(series,main)] if series.startswith("235") else [(series,main),(series,n-main)]
    for code,length in units:
        for i in range(length):
            green=code in ('233-3000','231','235-1000') and length>=10 and i in (3,4)
            role='front' if i==0 else 'rear' if i==length-1 else 'green' if green else 'motor' if i%3==1 else 'coach'
            yield code+':'+role

def body(model,box,verts):
    from m3_faces import GLASS
    code,_,role=model.partition(':')
    base,low,high,mask=paints[code]
    loco=code=='engine'
    express=code.startswith(('257','259','261'))
    double=role=='green'
    end=1 if role=='front' or loco else -1 if role=='rear' else 0
    glass=GLASS|0x152834
    commuter=not express and not loco
    dark=0x282f34
    # Taper and rake the cab, retaining a straight equipment bay behind it.
    nose=2.35 if code=='261' else 1.45 if express else .58
    def ring(z,w,top):
        return [(x,y,z) for x,y in [(-w+.09,1.03),(-w,1.34),(-w,top-.23),(-w+.23,top),(w-.23,top),(w,top-.23),(w,1.34),(w-.09,1.03)]]
    def panel(p,c):
        for i in (0,1,2,0,2,3):verts.append((*p[i],c))
    roof=4.02 if double else 3.86
    if commuter:
        from m3_shell import shell
        shell(code,end,double,low,high,verts,box)
    else:
        for s in (-1,1):
            cab=s==end or loco
            length=9.82-nose if cab else 9.82
            a=ring(0,1.44,roof)
            b=ring(s*length,1.44,roof)
            for j in range(8):
                k=(j+1)%8
                panel([a[j],a[k],b[k],b[j]],(base,base,0xabb3b6,0x929da2,0xabb3b6,base,base,dark)[j])
            if cab:
                width=1.07 if express else 1.35
                c=ring(s*9.84,width,2.45 if code=='261' else 3.66)
                for j in range(8):
                    k=(j+1)%8
                    panel([b[j],b[k],c[k],c[j]],mask if j!=3 or code=='261' else high)
                b=c
            for j in range(1,7):
                verts.extend((*v,mask if cab else base) for v in (b[0],b[j],b[j+1]))
            if not cab:
                box(0,2.25,s*9.91,1.23,2.31,.18,dark)
                continue
            def face(x,y,w,h,col,d=.05,kind=0):
                box(x,y,s*(9.84+d/2),w,h,d,col,kind)
            face(0,1.15,width*1.91,.13,0x454c53,.068)
            face(0,.84,.42,.26,0x24282b,.14)
            if code=='261':
                def windshield(u,v):
                    return (u*(1.17-.36*v),roof-(roof-2.45)*v+.018,s*(length+(9.84-length)*v))
                for left,right in [(-1,-.017),(.017,1)]:
                    panel([windshield(left,.17),windshield(right,.17),windshield(right,.84),windshield(left,.84)],GLASS|0x284558)
                    panel([windshield(left,.06),windshield(right,.06),windshield(right,.17),windshield(left,.17)],GLASS|0x486578)
                face(0,2.26,1.69,.04,high)
            else:
                face(0,2.82,width*1.88,1.34,glass)
                face(0,3.35,1.34,.28,0x091115,.07)
                for i in range(8):face((i-3.5)*.095,3.35,.066,.09,0xfda948,.085,9)
                face(0,2.68,.048,1.01,dark,.08)
                for side in (-1,1):
                    face(side*.61,2.27,.59,.035,0x070f15,.085)
                    if not express:
                        panel([(side*x,y,s*9.934) for x,y in [(.38,2.24),(.42,2.24),(.86,2.81),(.82,2.81)]],0x11181c)
                        face(side*1.29,2.8,.065,1.41,0xb7bfc0,.072)
            if code.startswith('257') or code=='259':
                face(0,2.38,.85,2.42,mask,.10)
                face(0,2.82,.63,.87,glass,.13)
                face(0,1.61,.73,.13,high,.13)
            for side in (-1,1):
                x=side*width*.78
                y=3.36 if code.startswith('233') or loco else 2.26 if code=='231' else 1.55
                face(x,y,.46,.24,0x11171c,.09)
                for dx in (-.09,.09):face(x+dx,y,.11,.12,0xfff7d6 if s==end else 0xde281b,.115,8)
                box(side*.84,.87,s*9.68,.91,.57,.39,0x646f75)
                for dy in (0,.095):face(side*.87,.87+dy,.56,.045,dark,.035)
                if code=='257-2500':face(side*.79,2.06,.46,.06,0xc9e4ed,.10)
    for center in ([-6.9,6.9] if double else [0]):
        box(0,roof+.103,center,1.83,.24,3.2 if double else 5.3,0x858e92)
        for i in range(-6,7):box(0,roof+.236,center+i*(.22 if double else .36),1.61,.026,.17,0x48535a)
    if role=='motor' or loco:
        for z in ([-5,5] if loco else [5]):
            for side in (-1,1):
                for a,b in [((z-.8,3.87),(z+.7,4.5)),((z+.7,4.5),(z-.6,5.22))]:
                    panel([(side*.32,h+dh,t) for (t,h),dh in [(a,0),(b,0),(b,.079),(a,.079)]],dark)
            box(0,5.31,z-.6,1.62,.065,.11,dark)
    for i in range(5):box(0,.67,(i-2)*1.93,2.24,.6,1.79,0x41494d if i%2 else 0x626769)
    if commuter:return
    for s in (-1,1):
        def side(z,y,d,h,c,depth=.024):
            box(s*(1.44+depth/2),y,z,depth,h,d,c)
        L=19.6-nose*(2 if loco else abs(end))
        center=0 if loco else -end*nose/2
        side(center,1.73,L,.21,low,.06)
        side(center,3.52 if express or loco else 1.925,L,.15,high,.06)
        if loco:
            for i in range(-8,9):side(i*.84,2.66,.7,1.1,0x172a43)
            for i in range(7):side(0,2.22+i*.145,14.2,.028,0x53677e,.04)
            continue
        if express:
            for i in range(-5,6):
                side(i*1.26,2.7,1.205,1.29 if code=='261' else 1.06,glass)
                if code=='261':side(i*1.26,3.46,1.205,.14,0x45667c,.075)
            doors=[v for v in (-8.1,8.1) if v*end<7]
        for z in doors:
            w=.94
            side(z,2.23,w,2.25,base,.037)
            side(z,2.23,.032,2.23,dark,.045)
            for j in (-1,1):side(z+j*w*.24,2.71,w*.34,.9,glass,.05)
