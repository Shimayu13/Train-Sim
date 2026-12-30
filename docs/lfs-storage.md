# Train-Sim の容量管理

- 普段は `python3 Tools/build_storage.py` で確認する。LFSの参照が見つからないファイルと一時ファイルを別々に集計し、それぞれ1 GiB以上で警告する。ビルドの整理オプションを指定してもLFSは削除しない。
- 路線の試作出力は可能な限り Git 管理外の Local 配下で比較し、採用版だけを Resources に配置する。試作のたびにまとめて git add しない。ソースだけの状態確認には `git status --short -- . ':(exclude)Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/**'` を使える。これではリソースの差分は出ないので、コミット前には別途確認する。
- `python3 Tools/lfs_storage.py` はこのリポジトリ専用の目安。単一ワークツリーと .gitattributes の個別ファイル指定を前提とする。Git の小さなblobに残るポインタと作業ファイルのハッシュを保護する。別の保管庫を共有している場合や属性指定を変更した場合は再調査する。参照未検出だけで削除を決めない。
- 未追跡・未ステージのモデルがある間は一括 prune を避ける。Push しても未コミットの生成物は保護されない。

## 退避ファイルの確認と復元

Local/LfsArchive は Git 管理外。Local 全体のキャッシュ削除に含めない。別ディスクに複製する際は manifest.csv と .zst を一緒に保存する。
一覧の sha256 列の64文字を使い、プロジェクト直下から以下を実行する。既存のモデルを上書きせず Local に展開する。

```sh
oid=ここに64文字を入れる
zstd -d "Local/LfsArchive/20261228/$oid.zst" -o "Local/$oid.recovered" &&
shasum -a 256 "Local/$oid.recovered"
```

出力の先頭が指定した値と一致することを確認する。tmp の5件は生成途中の断片の可能性があり、完全なモデルとしては扱わない。
