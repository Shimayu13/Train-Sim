"""Estimated structural details. All dimensions in local track metres."""

def deck(beam,section,s,end,bent):
    x,w=section(s)
    u,v=section(end)
    for side in (-1,1):
        for inset,y,width,h,color in ((.47,.665,.31,.33,0x706f69),
                                      (.13,.954,.261,.22,0xc9c6bc),
                                      (.76,.54,.12,.11,0x454b4d)):
            beam(x+side*(w/2-inset),y,s,width,h,end,color,
                 ex=u+side*(v/2-inset),kind=11)
        if bent:
            p=x+side*(w/2-.47)
            beam(p,.10,s,.36,.8,s+.34,0x83827b,kind=11)
            beam(p,-.21,s-.09,.59,.22,s+.43,0x676864,kind=11)
    if bent:
        beam(x,.68,s,w-.62,.30,s+.34,0x87867f,kind=11)


def frame(h,x,w,s,ofuna):
    beam=h.beam
    def rafter(a,y,b,z,depth,width):
        def ring(dx,dy):
            return [h.point(dx,dy+i*depth/2,s+.1+j*width/2)
                    for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        left,right=ring(a,y),ring(b,z)
        for i in range(4):
            h.quad(left[i-1],left[i],right[i],right[i-1],0x657478,19)
        for end in (left,right):
            h.quad(*end,0x556469,19)
    for side in (-1,1):
        p=x+side*(1.3 if ofuna else 0)
        reach=min(w*.34,w/2-.38)
        q=x+side*reach
        top=4.57 if ofuna else 4.83+.115*reach
        rafter(p,3.71,q,top,.13,.14)
        if not ofuna:
            rafter(x,4.81,x+side*w/2,4.81+.115*w/2,.24,.18)
        if ofuna or side<0: beam(p,1.25,s-.04,.46,.32,s+.40,0x858881,kind=11)


def supports(h,s,left,right,tracks):
    # Use existing wire joints. No new mast inside a turnout or on an island.
    if not (286<=s<480 or 864<=s<1112 or 2484<=s<4572 or 4958<s<5350):
        return False
    xs=sorted(tracks)
    gaps=[i for i in range(2,len(xs)-1) if xs[i]-xs[i-1]>=4.25]
    if not gaps:
        return False
    cut=min(gaps,key=lambda i:abs(i-2))
    mid=(xs[cut-1]+xs[cut])/2
    h.mast(mid,s)
    h.mast(right,s)
    h.portal(mid,right,s)
    if not getattr(h,'paired',False) and cut==2 and mid-xs[0]<8:
        # Two-track bracket, with a tension stay back to the mast head.
        tip=xs[0]-.52
        h.beam((mid+tip)/2,7.2,s-.09,mid-tip,.14,s+.09,0x697575,kind=19)
        for z in (s-.06,s+.06):
            h.brace(mid,8.07,tip+.45,7.2,z,.065)
            h.brace(mid,6.38,mid-1.56,7.2,z,.11)
        style='bracket'
    else:
        h.mast(left,s)
        h.portal(left,mid,s)
        style='split'
    print('STRUCTURE',s,style,round(mid,2))
    return True
