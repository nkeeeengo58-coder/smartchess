# Missing / Recommended Documents for SmartChecker

作成日: 2025-12-21

このファイルは SmartChecker の開発をスムーズに進めるために不足している、または整備を推奨するドキュメントを優先度順に列挙します。

優先度: H=高, M=中, L=低

1. (H) D5 実装マッピング（詳細）
   - 説明: D5 の概念（SineDacThread, DiBank, Capture, WavePlotWindow 等）を実装ファイルと関数名に完全にマッピングするドキュメント。
   - 状況: `implementations_mapping.md` を作成済（暫定）。Scala 側の具体的関数/クラス名を確定する必要あり。

2. (H) STOP / safe-state ポリシー（運用版）
   - 説明: STOP の ACK 待ち方、タイムアウト値、再送の扱い、緊急停止と監査ログ要件。
   - 状況: `d4_command_sequence_design.md` に短期案を追加済。運用での最終決定と具体値の確定が必要。

3. (H) constants.md の最終値表
   - 説明: FREQ_MIN/FREQ_MAX/ACC_MIN/ACC_MAX/CAPTURE_HZ 等の最終値。HW チームの確認が必要。
   - 状況: 暫定値を追加済。検証データに基づく確定を推奨。

4. (M) D5 自動テストケース集（ユニット/統合）
   - 説明: 状態遷移（RUN/STOP）、CAPTURE の auto_save/stop_show、DI pending→apply、link-loss の取り扱い等を自動化するテスト。
   - 状況: docs チェッカーの pytest を追加済（docs 整合性チェック）。実行可能な D5 実装モック／アダプタを作成してテストを拡張する必要あり。

5. (M) corr_id 仕様・ログフォーマット
   - 説明: corr_id の形式、TTL、一意性要件、ログフォーマット（timestamp,corr_id,from,to,action,result）を確定。
   - 状況: 設計書にトレース要件は記載済だが、形式は未規定。

6. (M) API 使用例とサンプルスクリプト
   - 説明: Host 側から capture_start→capture_stop_show→CSV 取得、STOP 割り込みシナリオを示すスクリプト（host_client を利用）。
   - 状況: OpenAPI クライアントは存在する。利用例を整理することを推奨。

7. (L) UI 操作フロー図（1P サマリ）
   - 説明: ユーザ向けに UI 操作→内部イベント→外部メッセージの流れを1ページでまとめた図。

8. (L) デプロイ/ランブック
   - 説明: RPi/PC/INV のセットアップ手順、必要パッケージ、ランタイム設定、起動順序、運用時チェックリスト。

---

推奨ワークフロー:
- 1) H 項目を担当者 (HW/ソフト/運用) で確定し、ドキュメント化する。期限を設定してレビューを回す。
- 2) M 項目はテストと CI による検証ループで確定する（まずは簡易モックでテスト化）。
- 3) L 項目はリリース前のドキュメント整備フェーズで作成。
