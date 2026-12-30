"""Make a self-contained before/after viewer from corresponding Blender cameras."""
from pathlib import Path
import base64,json
root=Path(__file__).resolve().parents[1]/'Local/M453'
pairs=[
    ('戸塚北側の立体交差','driver'),
    ('東戸塚駅','C/platform'),
    ('東海道線の坑口','C/tokaido'),
    ('横須賀線の坑口','C/yokosuka'),
    ('保土ケ谷駅','D/approach'),
    ('横浜駅・東海道線','E/tokaido'),
    ('横浜駅・横須賀線','E/yokosuka')]
def image(path):
    data=path.read_bytes()
    assert data.startswith(b'\x89PNG')
    return 'data:image/png;base64,'+base64.b64encode(data).decode()
views=[]
for title,path in pairs:
    old=root/(path+'.png')
    views.append([title,image(old),image(old.parent/'E1'/old.name)])
(root/'E1'/'comparison.html').write_text('''<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>戸塚〜横浜　描画比較</title>
<style>
body{background:#101720;color:#f6f7fa;font:16px system-ui;margin:4vh auto;width:min(94%,1280px)}
header,footer{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
h1{font-size:clamp(20px,3vw,28px)}select{background:#243342;border:1px solid #586674;color:white;border-radius:8px;padding:9px;font:inherit}
main{position:relative;aspect-ratio:16/9;margin:16px 0;overflow:hidden;--split:45%;touch-action:pan-y;cursor:ew-resize}
img{position:absolute;width:100%;height:100%;pointer-events:none}
#after{clip-path:inset(0 0 0 var(--split))}
main:after{content:"";position:absolute;left:var(--split);height:100%;width:2px;background:white}
input{flex:1;min-width:80px;accent-color:#65dbc4}small{color:#aabcca}footer{font-weight:600}
</style>
<header><h1>戸塚〜横浜　描画比較</h1><select aria-label="視点"></select></header>
<main><img id="before" alt="変更前"><img id="after" alt="共通化後"></main>
<footer>変更前<input aria-label="比較境界" type="range" value="45">E1 適用後</footer>
<p><small>画像を左右にドラッグして比較できます。両側とも同じカメラ位置からの Blender 確認画像です。</small></p>
<script>
const views='''+json.dumps(views,ensure_ascii=False)+''';
const select=document.querySelector("select"), slider=document.querySelector("input"), stage=document.querySelector("main");
views.forEach(([name],i)=>select.add(new Option(name,i)));
select.onchange=()=>{const [,a,b]=views[select.value];document.querySelector("#before").src=a;document.querySelector("#after").src=b};
slider.oninput=()=>stage.style.setProperty("--split",slider.value+"%");
function drag(e){slider.value=100*(e.clientX-stage.getBoundingClientRect().left)/stage.clientWidth;slider.oninput()}
stage.onpointerdown=e=>{stage.setPointerCapture(e.pointerId);drag(e)};
stage.onpointermove=e=>{if(stage.hasPointerCapture(e.pointerId))drag(e)};
select.onchange();
</script></html>''',encoding='utf8')
