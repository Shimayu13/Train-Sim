"""Replay the A1 or A2 triangle delta in the two M3A4 packs. Stage before installation."""
from pathlib import Path
from collections import Counter
import struct
import numpy as np

root=Path('Local/M46/A1')
res=Path('Packages/TrainSimKit/Sources/TrainSimGraphics/Resources')

def read(file):
    with file.open('rb') as f:
        magic,n,c,g=struct.unpack('<4sIII',f.read(16))
        assert magic==b'M3A4'
        route=f.read(32*n)
    data=np.memmap(file,'V48','r',offset=16+32*n,shape=((c+g)//3,))
    table=np.fromfile(file,'<u4',offset=data.offset+data.nbytes).reshape(2,-1)
    assert table[0,-1]==table[1,0]==c and table[1,-1]==c+g
    return route,data,table//3

def apply(root=root, count=1, restore_islands=False, structure=False):
    baseline=root.with_name('A3')/'after.m3pack' if structure else root/'before.m3pack'
    old,new=read(baseline),read(root/'after.m3pack')
    assert old[0]==new[0]
    def bucket(pack,k,i):
        _,data,table=pack
        return Counter(data[table[k,i]:table[k,i+1]].tolist())
    for name in ('Ofuna','Yokohama'):
        filename=name+'.m3pack'
        route,data,table=read(res/filename)
        out=table.copy()
        with (root/filename).open('wb') as f:
            f.write(bytes(16)+route)
            for k in range(2):
                for _,source,bounds in (old,new):
                    assert np.array_equal(source[bounds[k,count]:bounds[k,-1]],old[1][old[2][k,count]:old[2][k,-1]])
                drop=Counter()
                removals=[[] for _ in range(count)]
                additions=[[] for _ in range(count)]
                for i in range(count):
                    before,after=bucket(old,k,i),bucket(new,k,i)
                    if structure and name=='Yokohama':
                        removals[i].extend((before-after).elements())
                    else:
                        drop.update(before-after)
                    extra=list((after-before).elements())
                    if count==1 or name=='Ofuna':
                        additions[i].extend(extra)
                    else:
                        # JO and JT use different distance bins for identical geometry.
                        north=np.frombuffer(route,'<f4').reshape(2,-1,4)[0,:,1]
                        z=np.frombuffer(b''.join(extra),'<f4').reshape(-1,3,4)[:,:,2].mean(1)
                        bins=np.maximum(0,(np.interp(z,north,np.arange(len(north))-50)//100).astype(int))
                        for j,face in zip(bins,extra):
                            additions[j].append(face)
                if structure and name=='Yokohama':
                    from m46_totsuka import fit_extension
                    for groups,folder in ((removals,root.with_name('A3')),(additions,root)):
                        island=set(np.fromfile(folder/f'island{k}.bin','V48').tolist())
                        fit_extension(groups,island,route)
                    for group in removals:
                        drop.update(group)
                if restore_islands:
                    # The extension clips the station diagonally across the
                    # two platforms. Restore only absent station triangles.
                    target=Counter(np.fromfile(root/f'island{k}.bin','V48').tolist())
                    island=set(target)
                    if k==1:
                        target.update(np.fromfile(root/'seam.bin','V48').tolist())
                    existing=Counter(data[table[k,49]:table[k,count]].tolist())
                    for group in additions:
                        existing.update(group)
                    if k==1 and name=='Yokohama':
                        from m46_totsuka import ballast_join
                        target.update(ballast_join(new[1][new[2][k,53]:new[2][k,54]],existing,route))
                    missing=target-existing
                    print('platform infill',name,k,missing.total())
                    if missing:
                        xyz=np.frombuffer(b''.join(missing.elements()),'<f4').reshape(-1,3,4)
                        north=np.frombuffer(route,'<f4').reshape(2,-1,4)[0,:,1]
                        metres=np.interp(xyz[:,:,2].mean(1),north,np.arange(len(north))-50)
                        assert min(metres)>5310 and max(metres)<5380
                        for s,face in zip(metres,missing.elements()):
                            additions[int(s//100)].append(face)
                    if name=='Yokohama':
                        from m46_totsuka import fit_extension
                        fit_extension(additions,island,route)
                print(name,k,drop.total(),sum(map(len,additions)),flush=True)
                for i in range(count):
                    out[k,i]=(f.tell()-16-len(route))//48
                    for face in data[table[k,i]:table[k,i+1]].tolist():
                        if drop[face]:drop[face]-=1
                        else:f.write(face)
                    f.write(b''.join(additions[i]))
                assert not drop.total(),(name,k,drop.total())
                shift=(f.tell()-16-len(route))//48-int(table[k,count])
                out[k,count:]=table[k,count:].astype(int)+shift
                data[table[k,count]:table[k,-1]].tofile(f)
            (out*3).astype('<u4').tofile(f)
            f.seek(0)
            f.write(struct.pack('<4sIII',b'M3A4',len(route)//32,out[0,-1]*3,(out[1,-1]-out[0,-1])*3))
        assert read(root/filename)[0]==route

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--a2',action='store_true')
    parser.add_argument('--a2-bridges',action='store_true')
    parser.add_argument('--a2-ring',action='store_true')
    parser.add_argument('--a2-entry',action='store_true')
    parser.add_argument('--a3',action='store_true')
    parser.add_argument('--structure',action='store_true')
    parser.add_argument('--branch-detail',action='store_true')
    parser.add_argument('--kasama',action='store_true')
    parser.add_argument('--flyover',action='store_true')
    parser.add_argument('--wire',action='store_true')
    args=parser.parse_args()
    if args.wire:
        apply(root.with_name('Wire'),55)
    elif args.flyover:
        apply(root.with_name('Flyover'),26)
    elif args.kasama:
        apply(root.with_name('Kasama'),26)
    elif args.branch_detail:
        apply(root.with_name('Branch'),26)
    elif args.structure:
        apply(root.with_name('Approach'),55,structure=True)
    elif args.a3:
        apply(root.with_name('A3'),55,restore_islands=True)
    elif args.a2_entry:
        apply(root.with_name('A2Entry'),54)
    elif args.a2_ring:
        apply(root.with_name('A2Ring'),31)
    elif args.a2_bridges:
        apply(root.with_name('A2Bridges'),26)
    elif args.a2:
        apply(root.with_name('A2'),5)
    else:
        apply()
