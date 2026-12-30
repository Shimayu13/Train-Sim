"""Compare coverage in delivered packs. Keep the Yokohama seam at native bin boundaries."""
import struct
import json
from pathlib import Path
import numpy as np
from m453_quality import BASE, RES, GROUPS, compare, inspect
from m453_quality_report import report


def north(name, stride):
    path = RES / (name + ".m3pack")
    with path.open("rb") as f:
        tag, n, c, b = struct.unpack("<4sIII", f.read(16))
        f.seek(n * stride, 1)
        offsets = np.fromfile(f, "<u4", b + 1).astype(int)
        assert offsets[0] == 0 and offsets[-1] == c and not np.any(offsets % 3)
        assert np.all(np.diff(offsets) >= 0) and path.stat().st_size == f.tell()+16*c
        faces = np.memmap(path, "<u4", "r", offset=f.tell(), shape=(c//3, 3, 4))
    bins = np.array([np.bincount(faces[a//3:z//3,0,3] >> 24, minlength=256)
                     for a,z in zip(offsets,offsets[1:])])
    if tag == b"JO01":
        # joReference gives distance from Ofuna for the common surface mesh.
        ref = np.fromfile(path,"<f4",n,offset=16+n*32)
        shared = np.flatnonzero(ref[99::100]>=17541)
        source = np.rint((ref[shared*100]-17541)/100).astype(int)
        jt = north("Kawasaki",44)
    groups = dict(GROUPS, walls=GROUPS["walls"]+[37,45,46,47])
    result = {k: bins[:(n-1)//100, ids].sum(1).tolist() for k,ids in groups.items()}


    if tag == b"JO01":
        for k,values in result.items():
            for i,j in zip(shared,source):
                if i<len(values):
                    values[i]+=jt[k][j]
    return result


if __name__ == "__main__":
    out = Path("Local/M4537")
    out.mkdir(parents=True, exist_ok=True)
    south, hits = inspect(RES)
    errors = compare(south,json.loads(BASE.read_text()))
    errors.extend(f"{k} terrain {len(v)}" for k,v in hits.items() if v)
    comparison = ["# 大船〜戸塚との描画密度比較", "",
        "100 m ごとの三角形数の中央値。括弧内は該当材質がない区画数。路線数、地下区間、建物の形状や材質の違いも反映されるため、実景との一致率や品質の合否には使わない。", ""]
    for name,stride,label in [("Kawasaki",44,"東海道線・京浜東北線"),("YokosukaTokyo",36,"横須賀線")]:
        data = north(name,stride)
        stats = {k: south[k][:175]+v for k,v in data.items()}
        end = len(stats["rail"])
        sections = [("大船〜戸塚（参考）",0,54),("戸塚〜東戸塚",54,95),("東戸塚〜保土ケ谷",95,143),("保土ケ谷〜横浜",143,175)]
        if stride==44:
            sections += [("横浜〜川崎",175,276),("川崎〜品川",276,392),("品川〜田町",392,414),
                         ("田町〜新橋",414,441),("新橋〜東京",441,end)]
        else:
            sections += [("横浜〜共用区間終端（東海道線参照）",175,256),("別線区間〜品川",256,422),("品川〜東京（地下を含む）",422,end)]
        report(out/(name+".html"),stats,errors,sections,"大船〜東京 "+label+"（基準比較は横浜まで）")
        comparison.extend(["## "+label, "", "| 区間 | 区画数 | レール | 枕木 | バラスト | 架線 | 外壁 | 枝葉 | 道路 | コンクリート |",
                           "|---|" + "---:|" * 9])
        for title,a,b in sections:
            values = [f"{np.median(v[a:b]):,.0f} ({v[a:b].count(0)})" for v in stats.values()]
            comparison.append(f"| {title} | {b-a} | " + " | ".join(values) + " |")
            print(title,b-a,{k:v[a:b].count(0) for k,v in stats.items()})
        comparison.append("")
    (out/"density.md").write_text("\n".join(comparison),encoding="utf-8")
    if errors:
        raise SystemExit(errors[:10])
