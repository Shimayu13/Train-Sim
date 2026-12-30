"""Video 0WU0jGJ3AAw, user annotations. Metres and post sides are estimates."""
from m3_alignment import active, roads, freight, negishi, yard
from rail_equipment import Signal, build as equipment

T,Y,F,N='tokaido','yokosuka','freight','negishi'
tracks={(T,'up'):roads[1],(T,'1'):roads[0],(Y,'up'):roads[4],
        (F,'up'):freight[0],(N,'up'):negishi[0]}
three,four,five,relay='three','four','five','relay'


def entry(time,m,line,name,model,side=1,track='up',lower=''):
    minute,second=map(int,time.split(':'))
    digits=''.join(c for c in name if c.isdigit())
    mark='中' if model==relay else '出' if name.endswith('出') else '場' if '場内' in name else ''
    return Signal(line,track,m,side,model,3600+minute*60+second,
                  name=name,lower_destination=lower,plate=digits+mark)


signals=(
    # Departure head counts at Ofuna are placeholders.
    entry('02:40',32,T,'大船2出',four),
    entry('05:00',46,T,'大船1出',four,-1,'1'),
    entry('05:00',58,Y,'大船5出',four,-1),
    entry('06:13',255,F,'中継',relay,-1),
    entry('06:18',340,T,'5閉',three),
    entry('06:33',610,Y,'5閉',four),
    entry('06:48',760,T,'4閉中継',relay),
    entry('07:03',1030,F,'15閉',three,-1),
    entry('07:03',1030,T,'4閉',four),
    entry('07:03',1030,Y,'4閉',four),
    entry('07:03',1030,N,'番号未確認',three),
    entry('07:22',1400,F,'14閉',three,-1),
    entry('07:22',1400,Y,'3閉',three,-1),
    entry('07:22',1400,T,'3閉',three),
    entry('08:06',2700,Y,'2閉中継',relay,-1),
    entry('08:14',2910,F,'13閉',three,-1),
    entry('08:14',2910,Y,'2閉',four,-1),
    entry('08:14',2910,T,'2閉',four),
    entry('08:52',3920,F,'12閉',three,-1),
    entry('08:52',3920,Y,'1閉',four,-1),
    entry('08:52',3920,T,'1閉',four),
    entry('09:20',4510,Y,'戸塚1場内',five,-1,lower=T),
    entry('09:20',4510,T,'戸塚1場内',five,lower=Y),
    entry('09:27',4640,Y,'戸塚2場内中継',relay,-1),
    entry('09:27',4640,T,'戸塚2場内中継',relay),
    entry('09:38',4800,Y,'戸塚2場内',four,-1),
    entry('09:38',4800,T,'戸塚2場内',five),
    entry('09:48',5170,T,'戸塚3場内',five),
    entry('10:20',5390,Y,'戸塚1出',four,-1),
    entry('10:20',5390,T,'戸塚2出',four),
)


def build(beam,point,emit,casters,lateral,elevation,poles,corrected=True,m4=False,m45=False,a2=False,ring=False,entry=False):
    from dataclasses import replace
    layout=signals
    if corrected:
        # Visual station landmarks only. Clear the platform ends and bridge lip.
        sites={'大船2出':39,'大船5出':93,'戸塚3場内':5154,'戸塚1出':5375,'戸塚2出':5375}
        layout=tuple(replace(h,metre=sites.get(h.name,h.metre)) for h in signals)
    if m45:
        # Site anchor and owner are independent. Positive side faces right from Ofuna.
        changes={
            (F,'中継'):(232,roads[1],-1),
            (T,'5閉'):(340,roads[1],-1), (Y,'5閉'):(610,roads[2],1),
            (T,'4閉中継'):(760,freight[1],-1), (T,'4閉'):(1030,freight[1],-1),
            (Y,'4閉'):(1030,roads[7],1), (N,'番号未確認'):(1140,negishi[1],1),
            (F,'14閉'):(1575,freight[0],-1), (T,'3閉'):(1575,roads[1],-1),
            (Y,'3閉'):(1575,roads[4],1), (Y,'2閉中継'):(2540,roads[4],-1),
            (F,'13閉'):(2700,freight[0],-1), (Y,'2閉'):(2760,roads[4],-1),
            (T,'2閉'):(2760,roads[1],1),
            (Y,'戸塚2場内中継'):(4640,yard,1), (T,'戸塚2場内中継'):(4640,yard,1),
            (T,'戸塚2出'):(5375,roads[1],-1),
        }
        def revise(h):
            m=3790 if h.metre==3920 else 4975 if h.metre==4800 else h.metre
            m,anchor,side=changes.get((h.line,h.name),(m,tracks[h.line,h.track],h.side))
            slot=-1
            if h.line in (T,Y) and h.track=='up':
                names=['大船2出' if h.line==T else '大船5出','5閉','4閉','3閉','2閉','1閉',
                       '戸塚1場内','戸塚2場内']
                names+=['戸塚3場内','戸塚2出'] if h.line==T else ['戸塚1出']
                slot=names.index(h.name.removesuffix('中継'))+(16 if h.line==Y else 0)
            return replace(h,metre=m,anchor=anchor,side=side,slot=slot)
        layout=tuple(map(revise,layout))
    stops=[(5350,-2.12,1.1)]
    if m4: stops.append((5350,lateral(roads[4],5350)+2.12,1.1))
    equipment(beam,point,emit,casters,lateral,elevation,poles,active,tracks,
              layout,range(1,6),stops,ofuna_exit=a2,ring=ring,entry=entry)

# Visual placeholders only, independent of signal logic.
ats_sites=(12,306,988,1358,2870,3880,4470,4750,5130,5330)
