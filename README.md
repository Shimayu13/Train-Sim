# Train-Sim

Swift 6 と Metal による電車運転シミュレーターの開発版。Mac版はM1の直線運転、子機はM0の単体試験です。端末間通信はM2で実装します。

## 起動

Xcode で TrainSim.xcodeproj を開き、次の共有 Scheme と実行先を選んで Run します。

| Scheme | 実行先 | 確認する内容 |
|---|---|---|
| TrainSimMac | My Mac | 1,000 mの架空試験線と運転計器 |
| TrainSimPad | iPad シミュレーター | 拡張車窓用の三角形 |
| TrainSimPhone | iPhone シミュレーター | B1・N・P1 のローカル切替 |

開発基準は Xcode 27.2。Metal Toolchain と iOS Simulator ランタイムが必要です。実機へのインストール時は署名チームと固有の Bundle ID を設定してください。必要に応じて Git 管理外の Config/Local.xcconfig で DEVELOPMENT_TEAM と TRAINSIM_PREFIX を上書きできます。

## Mac の運転方法

発車前に右上で車両を選びます。E231系は指針式の例、E233系・E235系は液晶式の試作です。走行中に変更する場合はRで初期位置に戻ります。[性能値と近似の範囲](docs/physics.md#profiles)も参照してください。

↓で力行側、↑でブレーキ側へ一段ずつ変更します。Nで切、Spaceで一時停止、画面の「再開」で続行、Rで再試行です。段数は試作用にP5〜N〜B8としています。

左ホームの黄色い停止位置標を目指します。目標の前後25 m以内で0.1 km/h未満を2秒保つと停止誤差を表示します。手前で止まったら再び力行できます。奥へ25 mを越えると通過です。操作履歴は試行中のみメモリ上に保持します。

## ターミナルでの確認

リポジトリ直下で実行します。外部の Swift Package や Git LFS、実路線素材は不要です。

```sh
swift test --package-path Packages/TrainSimKit
./Tools/build-m0.sh
```

スクリプトは Apple Silicon Mac と iOS シミュレーター用の署名なし Debug ビルドを実行します。ログは Local/TrainSim*.log、生成物は Local/DerivedData/ 以下です。起動と画面確認は Xcode から別に行います。

[開発ロードマップ](ROADMAP.md) · [基本仕様](SPEC.md) · [Xcode構成](docs/xcode.md) · [開発環境](docs/development.md)

### M1 運転台の確認（Mac）

出発前に形式を選択し、↓で力行、Nで惰行、↑で制動を試す。左の計器と手前のハンドルが同じ指令段を示し、中央の残距離が走行に伴って減り、右の状態表示が切り替わることを確認する。Rで初期位置に戻る。

窓枠は形式別に描き分けた概形。左画面の電圧は固定例、BC・MRは走行物理から独立した表示用の近似値。E235系は外周がMR、内周がBC。中央画面は経過時間と試験線の位置を表示。戸閉表示は固定例で、画面内ボタンや受話器は外観のみ。

出発前に上部の両数メニューで付属・基本・併結を選択する。編成は表示用で走行性能は変化しない。基本4・5号車の緑の二段表示はグリーン車。モハのみ力行加速で水色、ブレーキ減速で黄色に点灯し、惰行・停止で消灯する。配置は[東海道線（E231系は国府津タイプ）](https://4gousya.net/pu_e/line/8101.php)と[横須賀線](https://4gousya.net/page/line/8102.php)の編成表を参照。
