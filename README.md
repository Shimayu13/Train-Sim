# Train-Sim

Swift 6 と Metal による電車運転シミュレーターの開発版。現在は M0 のビルド検証用です。走行と端末間通信はまだ実装していません。

## 起動

Xcode で TrainSim.xcodeproj を開き、次の共有 Scheme と実行先を選んで Run します。

| Scheme | 実行先 | 確認する内容 |
|---|---|---|
| TrainSimMac | My Mac | 正面車窓用の Metal テスト図形 |
| TrainSimPad | iPad シミュレーター | 同じシェーダーで描く拡張車窓用の図形 |
| TrainSimPhone | iPhone シミュレーター | B1・N・P1 のローカル切替 |

開発基準は Xcode 27.2。Metal Toolchain と iOS Simulator ランタイムが必要です。実機へのインストール時は署名チームと固有の Bundle ID を設定してください。必要に応じて Git 管理外の Config/Local.xcconfig で DEVELOPMENT_TEAM と TRAINSIM_PREFIX を上書きできます。

## ターミナルでの確認

リポジトリ直下で実行します。外部の Swift Package や Git LFS、実路線素材は不要です。

```sh
swift test --package-path Packages/TrainSimKit
./Tools/build-m0.sh
```

スクリプトは Apple Silicon Mac と iOS シミュレーター用の署名なし Debug ビルドを実行します。ログは Local/TrainSim*.log、生成物は Local/DerivedData/ 以下です。起動と画面確認は Xcode から別に行います。

[開発ロードマップ](ROADMAP.md) · [基本仕様](SPEC.md) · [Xcode構成](docs/xcode.md) · [開発環境](docs/development.md)
