# D5 Implementation & Docs Check Report

作成日: 2025-12-21

概要:
- 目的: docs 内の D5（ローカル状態機械）に関する整合性を確認し、実装へ橋渡しするためのアクションをまとめた報告。
- 実行内容: state token の正規化、constants の暫定値追加、D4 STOP 短期ポリシー追加、D5→実装マッピング文書作成、Scala ソースへのマッピング注釈追加、docs チェッカーの追加テスト導入。

実施した変更（主要ファイル）:
- `docs/04_architecture/state_names.md` — 正準リストに基づくトークンを集約（既存）
- `docs/04_architecture/constants.md` — 暫定数値を追加（FREQ_MIN, FREQ_MAX, ACC_MIN, ACC_MAX, CAPTURE_HZ, VF_REBUILD_DELTA_V）
- `docs/04_architecture/md/d4_command_sequence_design.md` — STOP 短期ポリシーを追記（RPi が STOP を転送し、3s でタイムアウト処理）
- `docs/04_architecture/md/implementations_mapping.md` — D5 構成要素の暫定マッピング（Scala/Python 候補、推奨 API）
- `src/main/scala/guisystem/{builder.scala,actor.scala,processmanager.scala}` — D5 反映のための注釈コメントを追加
- `tests/test_docs_d5_checks.py` — docs チェッカーを呼ぶ pytest を追加（CI 向け）

検証:
- ローカルで docs チェッカー（tools/docs_state_check.py）を実行: 結果 = "OK: no unknown state-like tokens found."（パス）
- pytest のローカル実行は現行シェルに pytest が無いため未実行（CI で実行されることを想定）。

残件（推奨アクション）:
1) 実装マッピングの確定 (高)
   - `implementations_mapping.md` に記載の暫定候補を確定するため、以下を実施:
     - Scala の該当クラス/メソッドをコードベースから確定し、doc に列挙する。
     - 必要なら public API（stop(), startCapture(), applyPendingDI() 等）を追加する API TODO を記載。

2) テスト実装 (中)
   - モック/スタブを使ったユニットおよび統合テストを追加。
   - 例: STOP を投げたときに processmanager が safe-state を選ぶかを検証するテスト。

3) 運用ポリシーの最終決定 (高)
   - STOP timeout（現行 3s）や緊急停止時の I/O 対応、ログ要件を運用チームで確定。

4) CI の整備
   - GitHub Actions で docs チェッカーと pytest を実行（pytest を runner にインストール or python -m pytest 指定）。

完了基準:
- docs チェッカーと pytest が CI 上でグリーン
- `implementations_mapping.md` が実装クラス/メソッド名を含み、実装担当者が割り当てられている
- 運用チームが STOP ポリシーをレビューして承認する

短いまとめ:
- 現在、ドキュメントの整合性チェックは通っています（docs チェッカー: OK）。
- 次のステップは、実装レイヤの具体化（クラス・メソッド名の確定）とテスト自動化です。これらを完了すれば D5 の設計→実装ループは閉じます。
