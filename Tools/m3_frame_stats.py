"""Compare macOS M3_TIMING logs over the same part of the drive replay."""
import statistics
import sys
from math import ceil
from pathlib import Path

def summarize(path):
    frames=[]
    gpu=[]
    sizes=set()
    missing=0
    for line in Path(path).read_text().splitlines():
        fields=line.split()
        if fields[:1]==['present'] and 780<=float(fields[2])<1200:
            sizes.add(tuple(map(int,map(float,fields[4:6]))))
            stamp=float(fields[1])
            if stamp>0:
                frames.append((stamp,float(fields[2])))
            else:
                missing+=1
        if fields[:1]==['gpu'] and 780<=float(fields[1])<1200:
            gpu.append(float(fields[2]))
    frames.sort()
    if len(frames)<2 or not gpu or frames[0][1]>783 or frames[-1][1]<1197 or len(sizes)!=1:
        raise ValueError(f'{path}: missing frames or resized window')
    intervals=sorted(1000*(b[0]-a[0]) for a,b in zip(frames,frames[1:]))
    def p95(values):
        return sorted(values)[ceil(len(values)*.95)-1]
    size=sizes.pop()
    print(f'{path} {size} {len(frames)} presented, {missing} unpresented, '
          f'{1000/statistics.mean(intervals):.2f} FPS, p95 interval {p95(intervals):.2f} ms, '
          f'GPU mean {statistics.mean(gpu):.3f} ms, p95 {p95(gpu):.3f} ms')
    return size

if __name__=='__main__':
    if len({summarize(p) for p in sys.argv[1:]})!=1:
        sys.exit('Supply M3_TIMING logs at a single resolution.')
