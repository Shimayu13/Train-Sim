"""Run only our own Debug process. Sample RSS (KiB) and Metal timestamps."""
import os,subprocess,time,csv
from pathlib import Path
root=Path('Local/M453')
root.mkdir(parents=True,exist_ok=True)
log=root/'survey.log'
samples=[]
with log.open('w') as stream:
    p=subprocess.Popen(['Local/DerivedData/Build/Products/Debug/TrainSimMac.app/Contents/MacOS/TrainSimMac'],
                       env=dict(os.environ,M454_SURVEY='1',M3_TIMING='1',M3_DRIVE_BENCH='0'),stderr=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
    start=time.monotonic()
    try:
        with log.open() as reader:
            meters=None
            while p.poll() is None:
                if time.monotonic()-start>110:raise TimeoutError('survey did not finish')
                for row in reader:
                    if row.startswith('gpu '):meters=float(row.split()[1])
                if meters is not None:
                    rss=subprocess.run(['ps','-o','rss=','-p',str(p.pid)],capture_output=True,text=True).stdout.strip()
                    if rss:samples.append((meters,int(rss)/1024))
                time.sleep(.15)
    finally:
        if p.poll() is None:p.terminate();p.wait()
if p.returncode:raise RuntimeError(log)
lines=[s.split() for s in log.read_text().splitlines() if s.startswith(('present ','gpu '))]
with (root/'survey.csv').open('w') as f:
    out=csv.writer(f)
    out.writerow(['metres','presented_frames','presented_fps','gpu_frames','gpu_p95_ms','peak_RSS_MiB','width','height'])
    for m in (880,5100,5800,8900,10800,13700,15000,17150):
        frames=sorted(float(r[1]) for r in lines if r[0]=='present' and m+8<=float(r[2])<m+72 and float(r[1])>0)
        gpu=sorted(float(r[2]) for r in lines if r[0]=='gpu' and m+8<=float(r[1])<m+72)
        mem=[rss for d,rss in samples if m<=d<m+72]
        sizes={tuple(r[4:6]) for r in lines if r[0]=='present' and m+8<=float(r[2])<m+72}
        if len(gpu)<10 or not mem or len(sizes)!=1:raise ValueError((m,len(frames),len(gpu),len(mem),sizes))
        out.writerow([m,len(frames),round((len(frames)-1)/(frames[-1]-frames[0]),1) if len(frames)>1 else 'N/A',len(gpu),round(gpu[int(.95*(len(gpu)-1))],2),round(max(mem)),*sizes.pop()])
