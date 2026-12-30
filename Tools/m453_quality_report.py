"""Standalone report generated with every pack check."""
import html
import json

def report(path, stats, errors, sections=None, title="大船〜横浜"):
    labels=['レール','枕木','バラスト','架線','外壁','樹木・枝葉','道路','コンクリート']
    page="""<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>大船〜横浜　景観の確認</title>
<style>body{background:#101b26;color:#eef5f8;font:16px/1.7 system-ui;margin:4% auto;width:min(94%,1100px)}
h1{font-size:26px}h2{font-size:18px;margin:24px 0 6px}p{color:#b4c9d5}
.grid{display:grid;gap:3px;grid-template-columns:92px 1fr 60px;align-items:center;font-size:13px}
.row{display:flex;gap:2px}button{border:0;background:#45bda8;flex:1;padding:0;height:23px;border-radius:2px;cursor:pointer}
button.zero{background:#dc9854}button:hover,button:focus{outline:2px solid white}
output{display:block;position:sticky;top:0;background:#203345;padding:12px;z-index:1}
pre{color:#ffd195;white-space:pre-wrap}</style>
<h1>大船〜横浜　景観の確認</h1>
<p>100 mごとの描画区画。緑は該当する面あり、橙はゼロ。右端は面のある区画数。色は実景の再現度を表しません。距離は東海道線を基準に投影した概算です。</p>
<output id="detail">区画を選ぶと距離と三角形の数を表示します。</output>"""
    page+='<pre>'+html.escape('\n'.join(errors) or '検査合格')+'</pre>'
    page=page.replace('大船〜横浜',html.escape(title))
    for name,a,b in sections or [('大船〜戸塚',0,54),('戸塚〜東戸塚',54,95),('東戸塚〜保土ケ谷',95,143),('保土ケ谷〜横浜',143,175)]:
        page+=f'<h2>{name}　{a/10:.1f}〜{b/10:.1f} km</h2><div class="grid">'
        for title,values in zip(labels,stats.values()):
            page+=f'<span>{title}</span><div class="row">'
            for i in range(a,b):
                desc=f'{title}　{i/10:.1f}〜{(i+1)/10:.1f} km　{values[i]:,} 面'
                page+=f'<button class="{"" if values[i] else "zero"}" aria-label="{desc}" title="{desc}"></button>'
            page+=f'</div><span>{sum(v>0 for v in values[a:b])} / {b-a}</span>'
        page+='</div>'
    page+="""<p>端数のある駅境界は隣接区間に含めています。終端の部分区画は集計外。トンネル・駅・河川では空白が自然な場合もあります。</p>
<script>for(let b of document.querySelectorAll('button'))b.onfocus=b.onmouseover=b.onclick=()=>document.querySelector('output').textContent=b.title</script></html>"""
    path.write_text(page,encoding='utf-8')
