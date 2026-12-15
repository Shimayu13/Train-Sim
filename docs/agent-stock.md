# すれ違い・並走列車のモデル作成手順

[分担・納品・統合](agent-guide.md) ｜ [現行モデルと出典](M3.md)

対象は外から見える列車。自列車の運転台や走行性能は別工程。車両だけなら沿線の3D都市データは不要。Python 3＋NumPyで形状を検査し、Blender 4.4.3で比較画像を作れる。

## 1. 資料と仕様をそろえる

対象形式・番台・年代・編成長・走行線・方向を決め、正面、両側面、屋根、台車と連結部の資料を集める。改造前後を混ぜない。車体長と連結面間距離、車体幅と窓枠などを含む最大幅を区別する。確定値と写真からの推定値を分けて記録。

| 現行コード | 編成例 | 特徴 |
|---|---|---|
| 231、233-3000 | 10・15両 | 2階建てグリーン車、15両は10+5 |
| 233-1000、233-6000 | 10両、8両 | 京浜東北・根岸線と横浜・根岸線 |
| 235-1000 | 11・15両 | 15両は11+4、外に出ない雨樋 |
| 257-2000、257-2500 | 9・14両 | 14両は9+5 |
| 259、261 | 6・12両、8両 | 259の12両は6+6 |
| engine、freight0〜2 | 機関車＋貨車8両 | コンテナの配色違い |

## 2. どこを変更するか

すべて Tools/ 配下。車両単独の作業には次の先頭5ファイルを同じディレクトリにそろえる。

| ファイル | 担当部分 |
|---|---|
| m3_stock.py | paints、consist、body。配色、編成順、車体・屋根機器 |
| m3_shell.py | 普通車・グリーン車の側面、扉、窓、屋根断面 |
| m3_faces.py | E231・E233・E235の前面曲面、灯具、ワイパー、表示 |
| m3_traffic.py | vehicle、box、wheel、足回り、貨車、走行経路、書き出し |
| m3_fleet.py | 形式比較用Blenderシーン、カメラ、材質 |
| m3_check_stock.py | 同梱バイナリと編成定義、共通形状、寸法の回帰検査 |

1. 既存番台の改良なら共通部と専用部を切り分ける。E233系3区分は比較用Blenderで頂点順まで共有する。表示の点灯差は色で表す。個別部品を増やす場合は別オブジェクト化するか、共有メッシュの前提とテストを先に見直す。
2. 新形式は固有コードを決め、paintsに車体・下帯・上帯・前面の色を追加。bodyの形式分類、shell、cab_faceの表示番号辞書、consistのグリーン車・併結条件も確認する。塗色の追加だけでは専用形状にはならない。
3. consistは先頭から順に「形式:役割」を返す。front、rear、motor、coach、greenを使う。例は `233-3000:front`。貨物は専用名を使用。増結部の先頭車向きと前照灯・尾灯の扱いを確認。実車通りの中間運転台消灯や番台差は未完成。
4. 現行の標準寸法は普通車外板幅2.950 m、中間車構体長19.500 m、乗降口幅1.300 m。新形式には当該形式の資料を優先。ローカル座標はXが左右、Yが上、Zが長手、原点は車両中央のレール面。先頭は+Z、後尾は−Z。Blenderでは (X,Z,Y) に変換する。
5. vehicleは三角形を構成する16バイト頂点の列を返す。各頂点はリトルエンディアンの `<fffI`、最後の整数は上位8ビットが素材、下位24ビットがRGB。0は通常、8は発光、9は反射表示、13は車体金属、14は着色ガラス。boxのkind引数と色への素材ビット付与は重複させない。追加時はShaders/Calibration.metal、m3_scene.py、m3_fleet.pyの対応も確認。

## 3. 車両単独で検査する

リポジトリ直下で実行。例を担当形式と両数に置き換える。

```sh
PYTHONPATH=Tools python3 - <<'PY'
import numpy as np
from m3_stock import consist
from m3_traffic import vehicle
cars=list(consist('233-3000',15))
assert len(cars)==15 and cars.count('233-3000:green')==2
for name in sorted(set(cars)):
    buf=vehicle(name)
    assert buf and len(buf)%48==0
    xyz=np.frombuffer(buf,'<f4').reshape(-1,4)[:,:3]
    assert np.isfinite(xyz).all()
    print(name,len(buf)//48,xyz.min(0),xyz.max(0))
PY
```

```sh
mkdir -p Local/M3
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 -P Tools/m3_fleet.py
```

Local/M3/Fleet.blend と Fleet.png、Cab-E*.png、Sides.png、GreenCar.png を確認。比較対象は固定リスト。新形式は専用の比較用スクリプトかリストとカメラ配置を追加する。Fleet.blendは比較用で全編成を収録していない。手作業で作る場合は単位、原点、軸、材質対応、変換スクリプト、原本をセットで渡す。任意のBlendをアプリが直接読む仕組みはない。

## 4. 走行線に登録する（統合担当）

m3_pack.py の export_traffic 呼出しと m3_traffic.py の export 内の経路順をセットで確認する。以下は現行区間だけの番号。

| path | 対象 | 走行設定 |
|---|---|---|
| 0 | 東海道線下り | −23 m/s |
| 1 | 貨物線上り | +17 m/s |
| 2 | 横須賀線下り | −21 m/s |
| 3 | 根岸線側の大船寄り | −15 m/s、約1.32 kmまで |
| 4以降 | 道路 | 列車登録対象外 |

- rotateのvariantsに形式と両数を追加。既存の運行枠に重ねて同じ列車を二重登録しない。走行は演出用の等速ループ。実ダイヤ、駅停車、信号連動は未対応。
- 経路は約1 m間隔で再標本化。各車中心距離は `(start + time * speed + offset) % period`。startとoffsetはm、timeは秒、periodは秒数ではなく周回距離m。経路長を超える位置では非表示。下りは後続車を+20 mずつ、上りは−20 mずつずらす。
- 車長が違う場合は前後車の連結面までの距離を積算。現行は20 mピッチ、車両中心から台車まで6.8 mの近似。m3_traffic.snapshot と TrainSimGraphics/RouteTraffic.swift の両方をそろえる。短い新線は経路長による自動車判別にも注意する。
- m3_check_stock.py の期待編成・対象経路を更新し、[統合手順](agent-guide.md)を実行。OfunaTraffic.bin は m3_pack.py から生成される。車両だけを変更して古いバイナリに対して検査すると不一致になる。
- Ofuna.blendは経過141秒の静止例。全形式の出現確認には該当する時刻を選ぶ。前後の向き、編成端、パンタグラフ、ホームや柱との干渉、カーブでの連結間隔、近距離と遠距離のちらつき、夜間の灯具を確認する。
