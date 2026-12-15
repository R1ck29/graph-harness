# 変更履歴

利用者に影響する変更を記録します。形式は
[Keep a Changelog](https://keepachangelog.com/ja/1.1.0/) に基づき、
バージョンは [Semantic Versioning](https://semver.org/lang/ja/) を参考に
[本プロジェクトの互換性方針](docs/RELEASING.md) で決定します。

## [未リリース]

### 変更

- `AGENTS.md` の `ponytail` を「毎回必ず読み込む」指示から、使う場面と理由を
  示してエージェントが判断する記述に変えました。境界・承認・
  レビュー・完了確認の規則は変えていません。
- 同梱の `ponytail` の説明も、作業範囲が広がりそうなときや差分を小さく
  保ちたいときに読み込むよう更新しました。
- `AGENTS.md` から強度 `full` の明示指定を外しました。`ponytail` の既定の
  強度は `full` なので、読み込んだときの動作は変わりません。

## [0.1.1] - 2026-12-01

### 修正

- グラフの状態が配列・オブジェクトの場合や、失敗履歴にオブジェクト以外が
  含まれる場合に、読取コマンド・doctor・Stop hook が明確な検証エラーを
  返すようにしました。
- インラインと `@file` の証拠 JSON で元の値の型を保持します。必須文字列の
  `null`、真偽値、数値、配列、オブジェクトを文字列化して受理する不具合を
  修正しました。追加のメタデータも元の JSON 型で保存します。
- インラインと `@file` の証拠 JSON で `NaN`、`Infinity`、`-Infinity` を
  拒否し、グラフの保存時にも非有限の浮動小数点値を拒否します。
- 上流ノードの失敗時に `superseded` ノードが `invalidated` に戻る不具合を
  修正しました。廃止理由・履歴・試行回数を維持し、その先の子孫には通常の
  無効化を適用します。

### 追加

- 3 件の不具合と互換入力を検証する回帰テスト。
- 日本語のバージョン管理・リリース・更新・ロールバック手順。

### アップグレード方法

0.1.0 からのパッチ更新です。既存の CLI フラグ、設定キー、グラフ形式
`version: 1`、配置は変わらず、ワークスペースの移行は不要です。
既存の仮想環境へ 0.1.1 を再インストールしてください。PC 共通インストールは
0.1.1 のソースから `python3 scripts/install_pc.py` を再実行し、
`--check` で確認します。具体的な手順は
[リリース手順](docs/RELEASING.md) にあります。

以前の CLI が保存した文字列 `"None"` から元の `null` は復元できません。
既存証拠は自動変更せず、新規入力で不正型を拒否します。証拠を再確認し、
修正が必要な場合は通常のレビュー・再提出手順で記録してください。

`graphctl failures --type upstream_invalidation` で、`previous_status` が
`superseded` の記録を確認してください。現在も誤って無効化されている場合は、
担当者の判断で `graphctl supersede <node> --reason "<理由>"` を再実行できます。
再実行すると `superseded_reason` と `superseded_at` が上書きされます。

## [0.1.0]

### 追加

- タスクグラフ CLI と、Codex / Claude Code の連携を含む初期版。
  タグのない 0.1.0 の最終 `main` スナップショットを比較の基準とします。

[0.1.1]: https://github.com/R1ck29/graph-harness/compare/cdad8350b63a8bf73c4d30da80ba70eb4f880106...v0.1.1
[0.1.0]: https://github.com/R1ck29/graph-harness/tree/cdad8350b63a8bf73c4d30da80ba70eb4f880106
