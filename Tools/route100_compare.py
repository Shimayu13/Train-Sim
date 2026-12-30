"""Screen the two forward windows for review. No distance estimate from pixel counts."""
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image

@lru_cache(maxsize=2)
def board(path):
    with Image.open(path) as image:
        assert image.size==(800,450)
        return image.convert("RGB")


def window(image,box):
    # A narrow area above the vanishing point. Approximate sky exposure only.
    crop=image.crop(tuple(round(q*d) for q,d in zip(box,image.size*2))).resize((48,12))
    r,g,b=np.asarray(crop.convert("RGB"),dtype=float).transpose(2,0,1)
    # Hot highlights and pale sky at either colour temperature.
    return round(100*float(np.mean((np.maximum(b,r)>155)&(g>132)&(np.minimum(b,r)>85))),1)


def screen(rows,root):
    for row in rows:
        line,m=row["line"],row["m"]
        i,j=divmod(row["seconds"]//10,25)
        path=root/line/"Local/M458"/f"{m}.jpg"
        source=root/"refs"/f"{line}{i}.jpg"
        if not source.exists() or not path.exists():
            continue
        x,y=j%5*160,j//5*90
        ref=board(source).crop((x,y,x+160,y+90))
        a=window(ref,(.27,.22,.54,.37))
        with Image.open(path) as image:
            b=window(image,(.40,.215,.60,.30))
        row.update(preview_bright_pct=a,model_bright_pct=b,
                   light_review="明部率の差を確認" if abs(a-b)>=55 else "")


def save(rows,root):
    import csv,json
    with (root/"model.csv").open("w",encoding="utf-8-sig") as f:
        fields=list(dict.fromkeys(k for r in rows for k in r))
        writer=csv.DictWriter(f,fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    template=Path(__file__).with_name("route100.html").read_text()
    (root/"index.html").write_text(template.replace("__POINTS__",json.dumps(rows,ensure_ascii=False)))
