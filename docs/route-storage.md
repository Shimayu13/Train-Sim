# 路線データの容量と描画品質

Mac・iPad は Xcode の Bundle train models フェーズで Tools/bundle_routes.py を実行する。生成元の Resources は従来形式を維持し、アプリ内にだけ M3Z1 を書く。単体 SwiftPM の非圧縮形式も RoutePack が読み込める。Ofuna.m3pack は制作時の基準用に残し、アプリでは大船〜戸塚を含む Yokohama.m3pack を使う。

## 仕様

- ヘッダーは M3Z1、前置データ長、末尾表長、頂点列長（各長さはリトルエンディアン UInt32）。次に前置データと末尾表を連結したデータの SHA-256、次にその連結データを格納する。
- 頂点列は元の順番で最大4 MiBずつ分割する。圧縮後のバイト数（UInt32）、元データの SHA-256、LZ4_RAW データを格納する。圧縮後のバイト数が0なら元データをそのまま読む。
- ビルド時に各ブロックを展開して照合する。読み込み時には Metal 共有バッファに直接展開してハッシュを検査する。頂点数、色、UV、描画範囲、写真解像度を変更しない。展開後のGPU容量と制作元のGit LFS容量は削減対象外。ビルド時間と読み込み時間は別途計測する。
- 新規の独立パックは bundle_routes.py の対象リスト、layout、RoutePack の検証、check_route_pack.swift のテスト対象に追加する。現行の3ファイルへの追記はビルド時に再圧縮される。4 GiB 以上の単一頂点列や端末の最大バッファ長を超える前に区間分割が必要。

## 検査

両アプリを Local/DerivedData に Debug ビルドした後、プロジェクトのルートで実行する。

```sh
G=Packages/TrainSimKit/Sources/TrainSimGraphics
mkdir -p Local/PackTest
swiftc -O "$G/RoutePack.swift" Tools/check_route_pack.swift -o Local/PackTest/checkpack
Local/PackTest/checkpack "$G/Resources" Local/DerivedData/Build/Products/Debug/TrainSimMac.app/Contents/Resources/TrainSimKit_TrainSimGraphics.bundle/Contents/Resources
python3 Tools/check_shared_stock.py
Local/M3/Passing/env/bin/python Tools/m4537_quality.py
```

Local/M4537/density.md では大船〜戸塚を先頭に表示する。道路、外壁、枝葉などの空白区画を抽出し、駅や河川、地下区間を区別して運転画面で確認する。三角形数の一致を目標にしない。横須賀線は共用部以外に独自の生成処理がある。
