## d4_command_sequence — 詳細設計

作成日: 2025-12-21

このドキュメントは `docs/04_architecture/d4_command_sequence.from_attachment.mmd` に基づき、Host (PC GUI) → RPi (HIL Agent) → INV (Inverter, DUT) の制御フローを詳細設計として記載します。目的は動作順序・メッセージ仕様・エラー処理・運用上の注意点を明確にし、実装やテスト・レビューで参照できるようにすることです。

### 用語定義
- Host: PC 上の GUI（ユーザー操作／表示／ログ）
- RPi: Raspberry Pi（仲介・検証・フォワーディング・I/O）
- INV: Inverter（Device Under Test）
- corr_id: 相関 ID（要求と応答を対応づける識別子）

---

## 1. 要求・前提
- システムは主に Route-A（通常経路: Host → RPi → INV）で動作する。
- Route-B（例外経路: Host → INV の直接 Modbus）は診断/コミッショニング用途に限定する。
- STOP コマンドは常に最優先で処理する（プリエンプト）。
- すべての重要な操作はログ（who/when/what）を残すこと。

---

## 2. シーケンス（概要）
設計では図中に示す複数シナリオを想定する。主要なシナリオは次の5つ。

1. Route-A: 正常系（Validation → Forward → ACK）
2. Route-B: 例外（診断/コミッショニング、Host が直接 INV に Modbus 送信）
3. STOP 優先（並列中の STOP 割り込みとプリエンプト）
4. Inverter 通信失敗（タイムアウト／明示的エラー）
5. Host↔RPi リンク喪失（リンクロス方針の適用）

各シナリオの詳細は次章で説明します。

---

## 3. メッセージ仕様（主要メッセージ）
基本データ項目:
- corr_id: 文字列または UUID 等（必須）
- version: プロトコル／ペイロード形式のバージョン
- payload: コマンド本体（制御パラメータ）

主要メッセージの一覧（図中の番号に対応する要約）:

- 1: Host → RPi : Send ControlCommand (corr_id, version, payload) — コマンド送信。
- 2: RPi internal : Validate command — スキーマ・レンジ・動作モード検証。
- 3: RPi → INV : Forward operational command — 検証通過時の転送。
- 4: INV → RPi : Response / Status — INV の応答。
- 5: RPi → Host : ACK + Status (corr_id) — 正常応答の通知。
- 6: RPi → Host : NACK + Error (validation) — 検証失敗時の応答。
- 7: Host → INV : Modbus Request — Route-B の直接リクエスト（診断）。
- 8: INV → Host : Modbus Response — Route-B の応答。
- 9..n: 継続的な ControlCommand の送受信（ループ）および STOP の優先処理。
- 最終: エラー報告（inverter_comm_timeout / inverter_error）→ Host に通知し安全状態へ遷移。

（注）図の詳細番号は図中の注釈に従うこと。実装時はログにシーケンス番号を残すことでレビューやトラブルシュートが容易になります。

---

## 4. 各シナリオの詳細設計

### 3.1 Route-A: 正常系
- フロー:
  1. Host が corr_id を付けて ControlCommand を送信。
  2. RPi は受信後、Validate を実行（JSON schema 等）。
  3. 検証 OK → RPi は INV にコマンドを転送。
  4. INV が応答（Status）を返す。
  5. RPi は Host に ACK + Status (corr_id) を返送。

- 成功条件・注意点:
  - 検証で拒否した場合は NACK を返す（理由を含める）。
  - corr_id は一意で追跡可能であること。

### 3.2 Route-B: 例外（診断/コミッショニング）
- フロー:
  - Host が直接 INV に Modbus 要求を行い、INV が Host に応答する。
- ポリシー:
  - Route-B は運用系とは別扱い。ログ（who/when/what）を必須とする。
  - Route-B 実行は認可・監査が必要（実装によりアクセス制御を掛ける）。

### 3.3 STOP 優先（プリエンプト）
- 要件:
  - STOP 受信時は、RPi は現在処理中の非STOPコマンドの優先度を下げ、即座に INV に STOP を転送する。
  - INV の STOP ACK を Host に返すまで処理を待つか安全に中断する（実装依存）。

#### 決定案（短期対応）
- 推奨ポリシー: RPi は外部 STOP を受信したら即座に INV へ STOP を転送し、STOP_ACK を最大 3 秒待機する。
  - STOP_ACK が 3 秒以内に戻らない場合はタイムアウトとして `inverter_comm_timeout` を発行し、ローカルは安全側へ即時遷移（`OUT_RAMP_DOWN` を開始し更に強制停止が必要なら直ちに 0V へ移行）する。
  - 複数 STOP の多重到着はデバウンスして ACK のみ応答する（既に STOP 処理中であれば再処理しない）。

この決定案は短期的に実装/テスト可能な方針です。運用テストを通じてタイムアウト値やリトライ方針を調整してください。

#### 外部 STOP とローカル状態機械のマッピング
- 注: 本設計書は Host→RPi→INV の分散シーケンスを扱いますが、ローカル実装（UI アプリケーション + SineDacThread）では STOP がどのようにマッピングされるかを明確にする必要があります。
- 推奨マッピング（実装ガイドライン）:
  - 外部 STOP（Host -> RPi 経路で受信）→ RPi は受信イベントをローカルの STOP イベントとして `SineDacThread.stop()` を呼び出す。
  - ローカル STOP（UI ボタン）→ 直接 `SineDacThread.stop()` を呼ぶ（外部通知は RPi 経路に依存しない）。
  - `SineDacThread.stop()` は内部で `OUT_RAMP_DOWN` を開始し、ramp 完了後に `OUT_IDLE` に遷移する。
  - STOP の優先度や二重発行への対処（既に STOP 中の再送）は明確なデバウンス／無視ルールを設ける（例: STOP 処理中は再帰的 STOP を無視し ACK のみ返す）。

これにより、D4 に記載された分散フローと D5 に記載されたローカル状態機械の整合性が保たれます。

---

### 外部イベント → ローカル状態マッピング表 (推奨)
以下は外部イベント（Host/RPi/INV 間の分散経路）をローカル実装側（UI / SineDacThread / DiBank / Capture）へどのようにマッピングするかを示す表です。実装者はこのマッピングに従ってイベントをローカルの状態遷移へ変換してください。

| 外部イベント / Local event | RPi の振る舞い (外部ノード) | ローカルコンポーネント (対象) | ローカル状態遷移 (D5) | 備考 |
|---|---|---|---|---|
| Host -> RPi: STOP | 受信後直ちに STOP を優先して処理、INV へ転送 | SineDacThread | ANY -> OUT_RAMP_DOWN -> OUT_IDLE | STOP の多重送信はデバウンス / 無視ルールを適用。RPi は STOP_ACK を Host に返す |
| Host -> RPi: ControlCommand (corr_id, payload) | 受信後 Validate → Forward to INV または NACK を返信 | N/A (外部経路) | (ローカル操作に直接影響しない場合あり) | 外部制御がローカルの SineDacThread に波及する場合は別途明記（例: RPi がローカル出力を代行する設計） |
| Host -> INV: Modbus (Route-B, direct) | Route-B は監査ログ記録のみ（RPi 介在なし） | N/A | none | 診断専用経路。運用では慎重に扱う（認可/監査必須） |
| Host↔RPi リンク喪失 | RPi はリンクロス方針を適用（例: safe-state へ遷移） | SineDacThread / 全システム | current -> OUT_RAMP_DOWN or OUT_ERROR -> OUT_IDLE (policy-dependent) | 事前に safe-state ポリシーを定義すること（即時停止か穏やかな降下か） |
| UI (local) RUN ボタン | N/A (ローカル操作) | SineDacThread | OUT_IDLE -> OUT_RAMP_UP -> OUT_RUNNING | UI 経由のコマンドは corr_id を付与してログに残すこと（追跡用） |
| UI (local) STOP ボタン | N/A | SineDacThread | ANY -> OUT_RAMP_DOWN -> OUT_IDLE | UI STOP はローカル優先で処理するが、RPi 経由の STOP と競合する場合は上位方針を適用 |
| DI START / STOP (外部/内部) | 受信時は DiBank.apply_pending() を呼ぶか all_off() を適用 | DiBank / SineDacThread | DI_PENDING -> DI_APPLIED (or all_off) | DI 操作は OUTPUT/CAPTURE に独立して作用する |
| Capture start/stop (Host or UI) | Forward to local capture API (start_capture / stop_capture) | Capture subsystem | CAP_IDLE -> CAP_CAPTURING -> CAP_READY_TO_SHOW -> CAP_VIEWING/CAP_SAVING | auto_save による分岐を明示すること |

実装メモ:
- 外部イベントが到着したときにローカル側で期待する ACK/NACK の取り扱いを定義してください。特に外部 STOP の ACK はどのコンポーネントが返すのか（RPi か INV か）を明確に。
- 二重 STOP や再送の扱い（冪等性）を仕様化して、受信側での無限ループや競合を避けること。


### 3.4 Inverter 通信失敗
- ケース1: タイムアウト（No response）
  - RPi はタイムアウト検出後、inverter_comm_timeout として Host に通知し、定義された安全状態へ遷移する。
- ケース2: 明示エラー応答
  - INV が明示エラーコードを返した場合、RPi はエラーを分類して Host に報告する（inverter_error + context）。

### 3.5 Host↔RPi リンク喪失
- Host 側が切断された場合: RPi は以降コマンドを受け取れないため、リンクロス方針を適用し安全状態へ。
- RPi 側が切断された場合: Host はユーザーにエラーを表示し、再接続／手動介入を促す。

---

## 5. エラーコードとアクション（提案）
- inverter_comm_timeout: 応答が一定時間無い → Host に通知、RPi は safe-state 遷移。
- inverter_error: INV から明示的なエラー → Host に通知（エラー種別および context を添付）。
- validation_error: RPi の検証失敗 → NACK を返し詳細をログに保存。
- link_loss: Host↔RPi のリンク喪失 → 運用ポリシーに従い safe-state。

各コードには軽度/重度フラグ、再試行ポリシー、オペレータ通知要否を付与すること。

---

## 6. ロギング要件
- すべての送受信メッセージはトレーサビリティのためログに残す（最低: timestamp, corr_id, from, to, action, result）。
- Route-B の操作は必ず監査ログに残し、実行ユーザーと理由を記録する。
- エラー発生時はスタックトレース/コンテキスト（タイムアウト時の last-seen time, retry count）を保存する。

---

## 7. テスト観点
- 単体テスト: RPi の Validate ロジック（スキーマ/レンジ/モード）を網羅する。Boundary 値テストを含む。
- 統合テスト: Host → RPi → INV の正常系・異常系（タイムアウト、エラー応答、STOP 割り込み、リンク喪失）を自動化する。
- レビュー・受け入れ基準: 各メッセージに対して corr_id で追跡可能であり、期待される ACK/NACK が返ること。

---

## 8. Mermaid ファイルとレンダリング
- ソース: `docs/04_architecture/d4_command_sequence.from_attachment.mmd`
- 推奨レンダリングコマンド（PowerShell, mermaid-cli がインストール済みの場合）:

```powershell
mmdc -i .\docs\04_architecture\d4_command_sequence.from_attachment.mmd -o .\docs\04_architecture\d4_command_sequence.from_attachment.svg --width 1000
```

注意: Preview 環境によっては `Note over A, B:` のような複数対象 Note のパーサ互換性が異なるため、必要に応じて単一対象 Note に分割するか、使用する mermaid バージョンを揃えてください。

---

## 9. 付録: 実装チェックリスト
- [ ] corr_id の形式、長さ、生成元を規定する
- [ ] Validate スキーマ定義を決める（JSON schema 等）
- [ ] STOP の優先動作を RPi / INV 側で実装・検証する
- [ ] link-loss 方針を文書化し運用手順に落とし込む
- [ ] Route-B（診断用）実行時の監査ログ要件を実施

---

必要であれば、この設計書を元にさらに API 仕様（HTTP/Modbus データ構造）、ユースケース別シーケンス（番号付き詳細、全27メッセージの逐次列挙）、および自動テストケースを生成します。どれを優先しましょうか？
