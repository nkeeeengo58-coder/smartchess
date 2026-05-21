# ツール仕様書 — Host PC (Tkinter) SmartChecker（要約版）

作成日: 2025-12-06
対象リポジトリ: smartchecker-speckit (branch: gui-reorg-merge-main)

## 概要
このドキュメントは、現状の Host PC 用 Tkinter ベース GUI（以後「Host GUI」）の実装と運用に関する仕様書です。実装ファイル、主要機能、通信プロトコル（Modbus RTU / HTTPラッパー）、テストフック、運用手順、既知の制約をまとめます。

目的:
- Host GUI の構成要素と振る舞いを明確にし、開発／テスト／保守を容易にする。
- Modbus（MEMOBUS）操作の入出力仕様、ログ形式、テスト方法を定義する。

想定読者: 開発者、QA、保守担当者

---

## 主要ファイルと役割
- `gui/pc/mf_tab_tk.py`
  - Host GUI の中心。MemobusFrame（MEMOBUSタブ）、TestFrame（Runタブ）、MFDI/ MFDO UIコンポーネントを含む。
  - Modbus RTU フレーム生成（CRC16）、シリアル I/O、HTTP クライアント経由のフォールバック、データパース、ログ出力を実装。
  - テスト用フラグ `self._sync_write` により、Write 操作を同期／非同期で切り替え可能。

- `host_client/client.py`
  - RPi HIL Service へアクセスする最小限の REST/WebSocket クライアント（SmartCheckerClient）。
  - `modbus_read` / `modbus_write` などの高レベル API を提供。

- `tests/test_mf_tab_tk.py`
  - `MemobusFrame` の主要ロジック（スレーブ文字列パース、行ごとの Data パース）を検証する pytest テスト。
  - UI に依存しないヘッドレスなテスト実装により、Tcl/Tk が無い環境でも実行可能。

- `reports/unit/test_spec_mf_tab_tk.md`, `reports/unit/test_results_mf_tab_tk.md`
  - 単体テスト仕様書とテスト結果サマリ。

- `.github/workflows/pytest-report.yml`
  - CI ワークフロー（pytest 実行 → JUnit XML 生成 → アーティファクトアップロード）。

---

## 構成と実装のポイント
### 1) UI 構成（MemobusFrame）
- コントロール: ボーレート、パリティ、スレーブ入力、表示形式（Dec/Hex/Bin）プリセット
- COM ポート選択: `ttk.Notebook` を利用したタブ形式で検出された COM デバイスを列挙
- 行テーブル: スクロール可能な Canvas + Frame 構成。各行に Address / Read / Write / Data / 上位/下位 表示。
- 行数は起動時に 10 行を自動生成（ユーザは追加/削除可）
- ログ: TX/RX を色分けして `Text` に追加。内部メモリバッファ（デフォルト 200 行）を保持。

### 2) Modbus 実装（RTU & HTTP）
- RTU フレーム生成: `_modbus_rtu_request(unit,function,address,quantity)` と CRC16 計算 `_modbus_crc16` を実装。
- Read 実装: ファンクション 0x03、quantity=1 を使う。シリアル経由がある場合は RTU を送出し応答をパース、無ければ HTTP クライアント経由で `client.modbus_read(...)` を呼ぶ。
- Write 実装: シリアル経由の際は常にファンクション 0x10（Multiple Registers）を使い、要件に従って「単一レジスタ書き込み」でも quantity=1 / byte_count=2 を組んで送信する（先頭のデータ値のみ利用）。HTTP 経由も同様に `function_code=0x10` で値を渡す。
- 例外処理: Modbus 例外フレーム（func MSB が立つ）と CRC エラー、短い応答を検出してエラーダイアログで通知。

### 3) 入力形式（パースルール）
- スレーブ・データの文字列パース: `_parse_int_allow_hex(s)`
  - サポート: "0x..." プレフィックス、末尾に 'h'/'H'（例: 0Fh）、裸の 16 進数（A-F を含む場合は hex 扱い）、それ以外は 10 進数。
- 行ごとの表示モードに基づく Data の解釈:
  - Dec: `_parse_int_allow_hex` を使う（柔軟に 0x/..h も受け付ける）
  - Hex: 0x/..h/裸 hex を受け付け（数字のみの場合は int(...,16) を優先）
  - Bin: 0b プレフィックスまたは裸 0/1 列を受け付け
- 値の範囲チェック: 0..0xFFFF

### 4) テストフックとテスト方針
- UI ロジックは可能な限り分離。テストでは `MemobusFrame` の __init__ を呼ばず最小インスタンスを作るヘッドレステストを採用。
- `f._sync_write = True` をテストで設定すると `do_write` は同期的に `_call_write` を呼ぶため、テストの決定性が高まる。
- `SmartCheckerClient` は DI 可能なので、統合テストでは Mock サーバ（`host_client/mock_server.py`）を立ててエンドツーエンドを確認可能。

---

## API / データ形式（GUI ↔ RPi HIL Service）
- Read: POST /modbus/read
  - Payload: { "address": <int>, "quantity": 1, "unit_id": <int>, "function_code": 3 }
  - Expected response: { "ok": true, "data": { "values": [ <int>, ... ] } }

- Write: POST /modbus/write
  - Payload (single-value): { "address": <int>, "unit_id": <int>, "function_code": 16, "values": [ <int> ] }
  - Response: { "ok": true, "data": { "values": [ <int> ] } }

- ログ出力フォーマット（Text 内表示）:
  - タイムスタンプ付き: "[YYYY-MM-DD HH:MM:SS] [TX] <message>"
  - RAW バイト列は大文字 hex 連結（例: "RAW 010300200001..."）で保存
  - RX JSON は pretty-print

---

## 実行／開発手順（短縮）
- 仮想環境をアクティブにして依存をインストール（必要に応じて）

```powershell
. .venv\Scripts\Activate.ps1
python -m pip install -r host_client/requirements.txt || true
python -m pip install -r requirements.txt || true
```

- 単体テスト実行（JUnit XML 生成）

```powershell
pytest --junitxml=reports/unit/junit_mf_tab_tk.xml -q
```

- CI: `.github/workflows/pytest-report.yml` により push/pull_request 時に pytest が実行され、`reports/unit/junit_mf_tab_tk.xml` と `reports/unit/test_results_mf_tab_tk.md` がアーティファクトとして保存されます。

---

## 既知の制約と注意点
- 現在のテストは GUI の実ウィジェット挙動（フォーカス、イベントループ、実際の ttk Combobox の選択等）を完全にはカバーしていません。統合的な GUI E2E テストを実行するには Tcl/Tk が必要な実環境（あるいはXvfb 等の仮想ディスプレイ）を用意してください。
- `f._sync_write` はテスト利便性のためのフラグであり、運用 UI で True にすると長時間のブロッキングが発生する恐れがあります。デフォルトは非同期です。
- 実ハードウェアと通信する場合、RS-485/COM の設定や権限に注意してください（Windows では管理者権限や COM ポートの占有により失敗することがあります）。

---

## 推奨される次の改善（優先順）
1. GUI ロジックのさらなる分離: パース・フレーム生成・通信を小さなユニットに分け、ユニット単位でより簡潔にテスト可能にする。
2. ドキュメントの強化: `docs/api.md` と整合した JSON スキーマ記載とリクエスト/レスポンス例の追加。
3. CI の報告強化: GitHub Actions に JUnit を解析するステップ（例: junit-reportアクション等）を追加して PR 結果にテスト要約を表示。
4. GUI E2E: Xvfb を使った統合テストワークフローを用意し、実際の Tk イベントループやウィジェット操作をカバーする。

---

## 付録: 参照ファイル一覧（主要）
- `gui/pc/mf_tab_tk.py` — UI と Modbus 処理
- `host_client/client.py` — HTTP クライアント
- `tests/test_mf_tab_tk.py` — 単体テスト（ヘッドレス版）
- `reports/unit/test_spec_mf_tab_tk.md` — テスト仕様
- `reports/unit/test_results_mf_tab_tk.md` — テスト結果（サマリ）
- `.github/workflows/pytest-report.yml` — CI: pytest 実行・成果物アップロード

---

作成者（自動生成）: 開発補助ツール
更新履歴:
- 2025-12-06: 初版（テスト安定化と CI ワークフロー追加に伴う現状まとめ）
