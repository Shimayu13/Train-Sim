# Xcodeプロジェクト構成設計書

第0.1版・設計案 ｜ 2026年12月13日 ｜ [基本仕様](../SPEC.md) · [ロードマップ](../ROADMAP.md) · [開発環境](development.md) · [システム](architecture.md)

## 1. 採用する構成

リポジトリ直下の **TrainSim.xcodeproj** から3つのアプリを開発する。共通処理は **Packages/TrainSimKit** という1つのローカル Swift Package にまとめ、機能ごとにターゲットを分ける。最初は独立したワークスペース、外部パッケージ、プロジェクト生成ツールを追加しない。

走行計算と音響は Mac に集約する。iPad は同じ描画コードで別の視野を描き、iPhone は操作と表示に専念する。Mac 版の単体起動、共有コードの試験、各子機のビルドを独立して行えるようにする。

本書は M0 の構成案。初期プロジェクトと3つの共有Schemeを作成済み。現在のビルド手順は[README](../README.md)を参照。構成別の設定分割や実機試験は今後行う。

## 2. アプリターゲットと共有 Scheme

| ターゲット・Scheme | 対象 | 入口と担当 | 直接リンクするパッケージ製品 |
|---|---|---|---|
| TrainSimMac | macOS ネイティブ | TrainSimMacApp。運転台、経路選択、運転状態の確定、保存、音響、正面車窓 | Core、Drive、Link、Scenery、ViewModel3D、Graphics、Sound |
| TrainSimPad | iPadOS・横向き | TrainSimPadApp。参加、校正、時刻同期、拡張車窓 | Core、Link、Scenery、ViewModel3D、Graphics |
| TrainSimPhone | iOS・iPhone | TrainSimPhoneApp。参加、マスコン、触覚、モニター | Core、Link |

製品名は表で接頭辞 TrainSim を省略した。正式名は第4節に記す。各アプリは独立した SwiftUI の @main を1つ持つ。iPad と iPhone は別のインストール対象とし、iPhone 16 Pro と16eは同じアプリで役割を選ぶ。端末の組合せごとにターゲットを増やさない。

Scheme は3つとも共有し、Run・Test は Debug、Profile・Archive は Release を使う。実機とシミュレーターは実行先で切り替える。Mac のビルド時に子機のビルドや署名を要求しない。

## 3. フォルダと所有者

```text
Train-Sim/
├── TrainSim.xcodeproj/            アプリ、共有Scheme、ローカルパッケージ参照
├── Apps/
│   ├── Mac/                       App、Host、Cab、Storage、Resources
│   ├── Pad/                       App、Join、Calibration、Resources
│   └── Phone/                     App、Join、Controller、Monitor、Resources
├── Packages/TrainSimKit/
│   ├── Package.swift
│   ├── Sources/                   第4節のモジュールごとに1フォルダ
│   └── Tests/                     モジュール単位の試験
├── Shaders/                       MacとiPadで共有するMetalソース
├── Config/                        共通・アプリ別設定と署名設定のひな形
├── Tests/                         アプリ結合試験、UI試験、テストプラン
├── Content/
│   ├── Definitions/               路線、編成、シナリオの定義原本
│   ├── Fixtures/                  小規模な自作試験素材
│   └── Manifests/                 共通版、依存関係、ハッシュ、出典
├── Tools/                         検証・変換・試験用スクリプト
├── Local/                         Git対象外の生成物と計測結果
└── docs/                          設計書
```

Apps 内の Swift ファイルは対応する1アプリだけに所属させる。共有コードを同じアプリでパッケージと Compile Sources の両方から取り込まない。Content 全体をフォルダごと各ターゲットに追加せず、必要なファイルだけを明示する。

## 4. Swift Package の依存関係

各行を1つのライブラリ製品と同名のSwiftターゲットにする。依存欄は Package.swift の直接依存を示す。初期実装では必要になった行から作り、空のライブラリを先にすべて用意する必要はない。

| 製品・モジュール | 直接依存（TrainSim を省略） | 公開する責務 |
|---|---|---|
| TrainSimCore | なし | ID、単位、車両段定義、運転状態標本、共通環境、時刻付きイベントの値型 |
| TrainSimDrive | Core | 線形参照、固定刻みの走行計算、駅判定、運行評価、再生入力の適用 |
| TrainSimLink | Core | 参加、権限、通信形式、時計合わせ、状態配信。試験用の仮想通信路も扱う |
| TrainSimScenery | Core | 景観版の照合、地理区画の検索、非同期読込。CPU側の資源データを返す |
| TrainSimViewModel3D | Core | 標本の補間、表示面の校正、視野と描画入力の計算。SwiftUIやMetalに依存しない |
| TrainSimGraphics | Core、Scenery、ViewModel3D | Metalの描画、GPU資源の管理、フレーム計測 |
| TrainSimSound | Core | 時刻付き走行イベントの再生予約、音響設定と出力遅延の管理 |

[システム設計第2節](architecture.md)の Domain は Core、Simulation は Drive、Session は Link、Content は Scenery、Presentation は ViewModel3D、Renderer は Graphics に対応する。走行用の線形索引は Drive、描画用の区画索引は Scenery が同じ路線版から読み込む。音響は第8節の処理を Sound として分離する。

**依存のルール**　パッケージから Apps を参照しない。Drive は Link、Graphics、Sound を呼ばない。Mac の Host が入力と出力を接続する。iPhone に届く操作定義は Core の値だけで解釈できるようにする。パッケージの試験は macOS 上でもコンパイルできるよう、UIKit 固有の処理を Apps に置く。

## 5. 走行から描画・音響まで

1. Mac の Host がキーボードと Link から受けた入力を検査し、次の計算境界まで保持する。操作権は最大1台とする。
2. 直列化した実行領域で Drive が 1/60 秒ごとに進む。計算途中で他の処理を待たない。入力の適用番号と確定結果を記録する。
3. 確定段は直ちに計器と操作器へ返す。Sound には毎刻みの実効力と通過時刻を送り、車窓用には2刻みごとに不変の標本を発行する。
4. Mac と iPad は同じ標本時刻を ViewModel3D で補間し、それぞれの表示面で Graphics を呼ぶ。iPad では走行計算や車体の揺れを再実行しない。
5. iPhone の表示は未確定の要求と受理済みの値を分ける。SwiftUI の状態更新は MainActor 上で行い、素材読込や通信待ちを持ち込まない。

実行領域間で渡す値は Sendable を基本とする。Metal の資源は描画側、音声バッファは音響側で所有する。再試行で世代を更新し、旧世代の読込完了、通信応答、音声予約を破棄する。時計と通信路を差し替え、実時間を待たずに試験できる構成とする。

## 6. Metal・アプリ資源・素材パック

| 資源 | 所属・読込方法 | 検査 |
|---|---|---|
| Shaders 内の .metal | Mac と Pad の Compile Sources にだけ追加。各アプリが既定のMetalライブラリを取得し、Graphics に渡す | 両端末で必要な関数を引けること。Phone には対象シェーダーを含めない |
| Swift側の頂点・定数 | Graphics に定義し、シェーダーとのサイズ、配置、バッファ番号を試験 | 単色三角形、奥行き、座標軸の順に確認 |
| アイコン・文言・配色 | 各アプリの Resources に配置 | 別端末用の素材や仮アイコンの混入を点検 |
| 単体試験専用データ | 対象のパッケージテストターゲット内に置き、resources と Bundle.module で参照 | アプリへの同梱なし。テストの実行ディレクトリに依存しない |
| 仮線路と短音 | Content/Fixtures から必要な対象へ明示的にコピー。線形は Mac、可視景観は Mac・Pad、音源は Mac | 新規クローンだけでM1試験が成立 |
| 実景・録音の変換済みパック | M3以降、端末別に検証したパックを各アプリのローカル領域から読む | 路線・景観共通版と端末別ハッシュを照合。未導入でも仮線路は起動可能 |

大容量パックの生成を通常の Run の前提にしない。Blender 原本や未加工の録音をアプリにコピーしない。ローカルテスト用に指定するパスは実機へ埋め込まない。詳細は[素材管理方針](development.md)に従う。

## 7. ビルド構成・対象OS・署名

開発基準は確認済みの Xcode 27.2、Swift 6.4.2。初期案は Swift 6 言語モード、Package.swift の tools version は6.0。各製品で必要なAPIの利用可能範囲を確認し、より新しい機能を採用する場合は理由を記録する。

| 設定 | 初期案 |
|---|---|
| 最低対象OS | 試作は macOS 15.0、iOS・iPadOS 18.0 を候補とする。パッケージと各アプリの下限を合わせる。実機OSと利用APIを確認してから確定 |
| Debug | 計算番号・同期時刻・描画時間の表示、仮素材、試験用の通信障害注入を選択可 |
| Release | 診断画面と障害注入を無効化。測定は同一の最適化条件で行い、公開候補では素材台帳の検査を追加 |
| 署名 | アプリごとに異なる Bundle ID。所有者の識別子に .mac、.pad、.phone を付ける案。Team と最終IDは未決定 |
| 設定ファイル | Config/Base.xcconfig を共通とし、Mac・Pad・Phone と Debug・Release の組合せごとに薄い設定ファイルを用意。個人設定は任意の Local.xcconfig に分離 |

設定の読込順は共通 → アプリ別 → Debug／Release別 → 任意の個人設定。共有設定を Xcode の画面から二重定義しない。ローカル設定がなくても共有コードと署名不要のビルドは通る構成にする。公開ビルドでは個人設定を引き継がず、配布用識別子と署名を別途検査する。

M2 でローカル通信を追加する際に各アプリの利用目的と Bonjour サービスを設定する。Mac で App Sandbox を使う場合は必要な送受信権限を役割に合わせる。QR参加用のカメラ利用目的は読取りを実装する子機だけに設定する。走行音の再生のためにマイク権限を要求しない。[通信仕様第2節](network.md)と照合する。

## 8. テスト構成とビルド手順

パッケージ単体試験は Swift Testing、画面操作は XCTest の UI テストを初期候補とする。試験名に既存の要件IDを含め、同じ試験を複数のターゲットに複製しない。

| 試験の置き場所 | 対象と実施例 |
|---|---|
| TrainSimCoreTests・TrainSimDriveTests | 単位・ID、P1〜P9、L1〜L8 の線形・駅部分、D1〜D10 の計算部分 |
| TrainSimLinkTests | 仮時計・仮通信路による N1〜N8 の版・権限・同期・再接続 |
| TrainSimSceneryTests・TrainSimViewModel3DTests | L9、R1・R3・R5 の投影、環境、区画検証 |
| TrainSimGraphicsTests・TrainSimSoundTests | バッファ配置、通過イベントの予約、S4。GPUと音声デバイスの実出力は実機試験へ分離 |
| Tests/Integration・Tests/UI | Mac の起動から再試行、Pad の校正、Phone の段操作、C1〜C8 の画面状態 |
| 複数実機 | A2〜A6、R1〜R6、N3〜N9、S5〜S6 の操作遅延・表示・音響。物理端末が必要な試験を自動試験の合格で代替しない |

以下はプロジェクト作成後、リポジトリ直下で実行する確認例。最初のコマンドで共有 Scheme 名を確認する。

```sh
xcodebuild -list -project TrainSim.xcodeproj
swift test --package-path Packages/TrainSimKit
xcodebuild -project TrainSim.xcodeproj -scheme TrainSimMac -configuration Debug -destination 'platform=macOS' CODE_SIGNING_ALLOWED=NO build
xcodebuild -project TrainSim.xcodeproj -scheme TrainSimPad -configuration Debug -destination 'generic/platform=iOS Simulator' CODE_SIGNING_ALLOWED=NO build
xcodebuild -project TrainSim.xcodeproj -scheme TrainSimPhone -configuration Debug -destination 'generic/platform=iOS Simulator' CODE_SIGNING_ALLOWED=NO build
```

署名を無効にするのは上記のコンパイル確認だけとする。実機では各 Scheme で開発チームと対象端末を選び、通常署名で Run する。SDKの存在、ビルド成功、インストール成功、起動成功を分けて記録する。

## 9. 最初の実装順と完了条件

| 順序 | 作業 | 完了の証拠 |
|---|---|---|
| X1 | プロジェクト、3つのアプリ、共有 Scheme、Core とその試験を作る | 一覧に3 Scheme が出て、Core の試験が通る |
| X2 | Scenery・ViewModel3D の最小定義と Graphics を作り、Mac と Pad に共通シェーダーを追加 | 両方に同じ試験図形が出る。Phone の製品に3D景観と音源がない |
| X3 | Phone に段表示、全アプリにビルド版表示を追加 | 3種類の署名不要ビルドと、Mac・iPad・iPhone 2機種の起動記録 |
| X4 | 同じ初期条件と操作を記録する試験形式を決める | 計算番号、絶対段、位置、速度、描画時間を保存し、再読込できる |
| X5 | M1で Drive と仮線路を追加 | キーボードで発車・停止・再試行。描画周期を変えても同一入力の結果が一致 |

M0のアプリ構築に関する確認は X1〜X4。子機の署名が未完了でも Mac 側の X5 を先行できる。試験記録は[開発環境仕様 E1〜E7](development.md)と[ロードマップ](../ROADMAP.md)に対応付ける。

## 10. 実装時の参照先

- [Apple · ローカルパッケージでのコード整理](https://developer.apple.com/documentation/xcode/organizing-your-code-with-local-packages)
- [Apple · Swift Package 内のリソース](https://developer.apple.com/documentation/xcode/bundling-resources-with-a-swift-package)
- [Apple · ビルド設定ファイル](https://developer.apple.com/documentation/xcode/adding-a-build-configuration-file-to-your-project)
