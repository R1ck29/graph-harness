# Graph Harness 現状監査 — 2026-09-17

対象: `cdad8350b63a8bf73c4d30da80ba70eb4f880106`。ローカル HEAD と GitHub main は一致。実装変更・再インストール・改名・commit/push は行っていない。監査記録のみ追加。

## 全体像

- `agent_harness/`: 14 Python モジュールからなる実行パッケージ。`graph.py` が DAG と状態遷移・証拠・レビュー・再試行を管理し、`storage.py` / `paths.py` が保存・ロック・パス制限を担当。`cli.py` が `graphctl` を提供する。
- `session_hooks.py` / `journal.py` / `conformance.py` / `codex_sessions.py`: 作業セッションを観測し、グラフ利用状況を集計する。`effectiveness.py` はレビュー結果を集計する。
- `core/`: 可搬なプロトコルとスキーマ。`roles/` / `skills/`: エージェント向け手順。`adapters/` / `.agents/` / `.claude/` / `.codex/`: クライアントへの適用。
- `scripts/install_pc.py`: PC 全体へのインストール。`sync_adapters.py`: 手順の生成・同期。`tests/` / `evals/`: 契約テストとオフライン評価。

これはタスク状態・証拠・レビューの決定的な管理ツール。自動で計画を生成したり、仕事を実行したり、人間の独立性を証明したりするエージェントランタイムではない。

## 検証結果

- Python 3.12.12: `python -m unittest discover -v` — **431 tests, OK, skipped=2**, 70.708秒。スキップは NTFS junction の Windows 専用2件。
- Black: 37ファイル変更不要。mypy strict: 37ファイル問題なし。
- `scripts/sync_adapters.py --check`: 成功。
- オフライン評価: 5ケース全通過、全再実行17回に対し選択的再実行12回。実モデルの精度・token削減の証明ではない。
- 現在のローカル `task-graph.json`: 7ノードすべて verified、`completion-check` は true。これは既存の改善作業の完了判定であり、製品に不具合が存在しないことの証明ではない。
- 最新 GitHub CI: [34721064252](https://github.com/R1ck29/graph-harness/actions/runs/34721064252) — OS 3種 × Python 3種の9ジョブと静的検査が成功。
- GitHub の open issue / PR は0件、GitHub Releaseはなし。
- `doctor`: graph healthy、Claude の編集観測あり。Codex の hook 観測なしと警告。
- mutation audit 全件の再実行、実モデルのA/B評価、実クライアントの新規hook発火試験は今回実施していない。

## 優先度のある指摘

### HIGH: インストール済み実行コードの更新漏れを `--check` が見逃す

`scripts/install_pc.py:703` の `check()` は手順・設定・リンク・hookを確認するが、インストール済み Python パッケージを比較しない。`:586` も実行ファイルの存在と実行可否のみ。

実際に `--check` は `installed harness is in sync` と表示したが、グローバル venv の `site-packages/agent_harness` は最新ソースと **14ファイル中11ファイル不一致**。比較時は `python -I` を使用し、カレントディレクトリのソースが import を覆い隠さないようにした。

相違: `claude_hook`, `cli`, `codex_sessions`, `conformance`, `effectiveness`, `graph`, `journal`, `paths`, `session_hooks`, `storage`, `worktree`。

動作差も確認した。`stdin.read` に UnicodeDecodeError を発生させ、journal観測をmockして空の一時プロジェクトで Stop hook を動かすと、旧インストールは未捕捉例外、現行ソースは終了値0。現行 `agent_harness/claude_hook.py:75` の修正が稼働環境に届いていない。

対処: 実行パッケージのソース/build fingerprintを保存し、`--check` で照合する。その上で最新ソースから再インストールし、作業ディレクトリ外でCLIとhookを確認する。versionは現在0.1.0のままなのでversion一致だけでは足りない。

### MEDIUM: 現状を読む文書に過去の状態が混在

- `tasks/todo.md:8` は8ノード・7 verified + 1 supersededと説明するが、現行グラフは別objectiveの7 verified。過去の完了記録としては有用だが、現行状態の案内として不正確。
- `tasks/todo.md:62` はリポジトリ外編集が閾値に加算されるとするが、現行実装は除外して `outside_edits` に分離している。
- 同ファイル`:50` は shell hook を未実装の解決案とする一方、`docs/conformance.md` は実装・レビュー後に撤去した経緯まで説明している。
- `docs/conformance.md:170` は session ID による帰属を撤去したとするが、現行実装はIDを使える場合には使い、IDのない遷移を位置で判定する。
- `README.md:80` はClaudeのStop hookひとつと説明するが、インストーラは両クライアントの SessionStart / Stop / SessionEnd / PostToolUse を管理する。

対処: 過去記録を消さずに、現行状態への案内と解決済み項目の追記を行い、公開説明を現行コードに合わせる。

## 仕様上の限界と残る検証

- shellだけの編集は帰属できず `unattributed`。誤検出を避けるための既知の制限であり、単純にBashイベントを足して解決できる問題ではない。
- Codexの観測はこのPCで未確認。SQLiteによるセッション存在の復元は、編集の証明や遵守の確証ではない。現在のクライアントでhookを再測定する価値がある。
- reviewer ID と journal は暗号学的な本人確認・監査証跡ではない。PASS後のファイル変更を自動的に封じる仕組みでもない。
- 実モデルのタスク成功率、費用、token削減を比較するA/B評価はオフライン評価からは分からない。
- Ponytailはリポジトリ用アダプターにはあるが、PCインストーラの4 skill一覧には含まれない。グローバル必須指示にはないため直ちに破損とはいえないが、PC全体にも配布する意図なら未完了。

## `agent_harness` という名前

**不要フォルダではない。今の名前でも動作上問題はない。** `pyproject.toml:9` 以降の5つのCLIエントリーポイントと`:26` のパッケージ指定がこのディレクトリを使う。

| 用途 | 現在の名前 | 判断 |
|---|---|---|
| GitHubリポジトリ | `graph-harness` | 適切 |
| 配布パッケージ | `graph-engineering-agent-harness` | 有効だが長く、公開名との差は説明するとよい |
| Python import | `agent_harness` | 有効で整合しているが意味が広い |
| CLI | `graphctl` | 役割が明確、維持を推奨 |

新規命名なら Python パッケージは **`graph_harness`** を推奨。グラフによるタスク管理という役割とリポジトリ名が一致する。通常の Python import にはハイフン入りの `graph-harness` は使わない。

既存プロジェクトとしては改名の緊急性は低い。まずREADMEで名前の対応を説明し、稼働環境の更新検出を直す。改名するなら約34 tracked filesにある import、entrypoint、インストーラ、CI、テスト、mutation audit、文書を一括で移行し、wheelの新規インストールと既存環境の更新を検証する。既存のデータ保存先・journal・管理ブロック名まで一緒に変えず、必要なら別の明示的移行にする。

## 独立レビューで再現した追加の不具合

### MEDIUM: ロック作成後の失敗で更新不能になる

`agent_harness/storage.py:41` でロックを作成した後、`:44` のPID書込みが OSError になると `__enter__` が失敗し、`__exit__` は実行されない。空のlockとFDが残り、次回の更新がタイムアウトする。故障注入で再現。`:75` 以降の解除処理も FileNotFoundError しか処理しないため、PermissionErrorが元のエラーを隠す。

取得途中の失敗時にも自分のFDとlockを片付け、解除に失敗した場合は元のエラーとcleanup失敗の両方を明確に伝える必要がある。単に例外を握り潰すだけでは直らない。

### MEDIUM: `effectiveness --graph` の指定位置で集計範囲が変わる

`cli.py:369` のグローバルオプションと`:472`のサブコマンドオプションが別管理。`:692` は後者のみ使用する。

- `graphctl effectiveness --graph task-graph.json`: 1グラフ。
- `graphctl --graph task-graph.json effectiveness`: この作業ディレクトリでは11グラフ。

グローバル指定が無視されると集計値が静かに変わる。同じ指定として扱うか、曖昧な配置を明示的に拒否し、両配置のテストが必要。

### MEDIUM: 異なるレビュー試行が同内容だと1件に集約される

`effectiveness.py:267` の `_review_key()` はレビュー日時や試行番号を含めず、結果・reviewer・criteria・提出evidenceのsummaryで識別する。`:163` でそのkeyの辞書に格納するため、同じ指摘を受けた別試行が上書きされる。異なる日時の2回のFAILが `reviews.failed=1` になることを直接関数呼出しで再現。

アーカイブ間で同一レビューを重複計上しない意図は正しいが、別試行との区別が必要。安定したレビューIDまたは試行を識別できる複合キーを設ける。

### MEDIUM: 同じ目的文・node IDの独立グラフが混ざる

`effectiveness.py:147` 以降は `(objective文, node ID)` をノード識別子にする。同じ `Fix login` / `implement` を使った独立タスク2件も `nodes.total=1` になる。目的文の一致だけではアーカイブと独立タスクを区別できない。

グラフ系列のIDとレビューIDの設計を合わせて検討する。既存JSONとの互換性を保ち、曖昧な入力を黙ってまとめない方針が必要。

### MEDIUM（開発環境）: テストの同時起動が互いの作業領域を削除する

`tests/__init__.py:37` の共通 `.test-workspaces` を`:84`のrmtreeで削除し、`:111`のimport時と終了時に実行する。独立した2つのtest runを同じcheckoutで動かすと、片方が他方のworkspaceを削除できる。監査中にも並行テスト側でディレクトリ削除の競合が発生した。単独実行の431テスト成功とは両立する問題。

プロセス／run別のworkspace rootを用い、終了時は自分の領域だけ削除する。spawn子プロセスとの共有は維持する。

### LOW: `--keep-months 0` がtracebackになる

`graphctl conformance --prune --keep-months 0` は `journal.py:497` の ValueError が未捕捉になりexit 1。削除自体は起きないが、通常のCLI入力エラー形式から外れる。argparseで範囲を検証するかHarnessErrorに変換する。

## 推奨順序

1. インストール済み実行コードのfingerprint検証と更新確認。
2. ロックの失敗時cleanup、effectivenessの集計対象・試行識別の修正。
3. 現行文書の整合、テストrunの分離、CLI入力検証。
4. 実クライアントでのhook再確認、必要なら実モデルA/B評価。
5. 公開名を統一する方針なら `agent_harness` → `graph_harness` を独立した移行として実施。

結論: 現行ソースの標準検証は強いが、無問題ではない。最優先は改名ではなく、稼働版とソースのずれ、障害時のロック処理、集計の正確性。
