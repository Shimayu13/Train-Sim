"""Compare display-referred PNG statistics. No claim of photometric calibration."""
import csv
from pathlib import Path
import numpy as np
from PIL import Image
out=Path('Local/M3/Optics')
names=['YokosukaWest','Tokaido','Town','Platform','Access','YokosukaWest-16','Platform-16']
with (out/'levels.csv').open('w',newline='') as f:
    log=csv.writer(f)
    log.writerow(['view','stage','p05','p50','p95','dark_pct','white_pct','upper_fifth_blue_minus_red'])
    for name in names:
        for stage,folder in [('K',out/'before'),('L',out)]:
            with Image.open(folder/(name+'.png')) as image:
                assert image.size==(1024,576)
                rgb=np.asarray(image.convert('RGB'),dtype=float)
            lum=rgb@[.2126,.7152,.0722]
            low,mid,high=np.percentile(lum,[5,50,95])
            dark,white=100*(lum<=4).mean(),100*(lum>=251).mean()
            tint=(rgb[:115,:,2]-rgb[:115,:,0]).mean()
            row=[name,stage,*(round(x,3) for x in [low,mid,high,dark,white,tint])]
            log.writerow(row)
            print(*row)
            if stage=='K':reference=rgb
            else:assert np.abs(rgb-reference).mean()>.1
