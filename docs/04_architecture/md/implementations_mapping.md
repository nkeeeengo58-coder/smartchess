# D5 実装マッピング（暫定）

作成日: 2025-12-21

This document maps D5 design components to candidate implementation locations in the repo and suggests next steps for implementers.

Current status: tentative mapping and recommended concrete API TODOs have been added below. Implementers should confirm the exact Scala class names and add small adapter methods where necessary.

Mapping table (D5 concept → candidate implementation + suggested API)

- SineDacThread
  - 目的: 出力波形の ramp/level 制御（VF 出力）を行うスレッド/アクター。
  - 候補実装ファイル: `src/main/scala/guisystem/builder.scala` (builder が HW インターフェースを組み立てる箇所)
  - Scala 候補クラス/場所: 実装上は guisystem 内の出力制御を担うクラス (例: OutputDriver, SineGenerator など)。
  - 推奨 API (Scala サンプル署名):
    - def setTargetVoltage(chId: Int, v: Double): Unit
    - def setRamp(chId: Int, startV: Double, endV: Double, durationMs: Long): Future[Unit]
    - def stopOutput(chId: Int): Unit
  - 優先度: H

- DiBank
  - 目的: DI/DO の現在値・保留 (pending) の取り扱い。applyPending の実行など。
  - 候補実装ファイル: `src/main/scala/guisystem/actor.scala` または `src/main/scala/guisystem/processmanager.scala`
  - 推奨 API:
    - def setDiPending(bank: Int, mask: Int): Unit
    - def applyPending(bank: Int): Future[Boolean]
    - def getDiState(bank: Int): Int
  - 優先度: H

- Capture
  - 目的: サンプル取得 (CAPTURE) の開始/停止、CSV 書き出し、CAP_READY_TO_SHOW の生成。
  - 候補実装ファイル: `host_client/mock_server.py`（host 側例）、あるいは `src/main/scala/...` 内のキャプチャ制御クラス
  - 推奨 API:
    - def startCapture(rateHz: Int, channels: Seq[Int]): Future[CaptureHandle]
    - def stopCapture(handle: CaptureHandle): Future[Unit]
    - def getLastCaptureCsv(handle: CaptureHandle): Option[String]
    - イベント: CAP_READY_TO_SHOW(corrId, csvPath)
  - 優先度: H

- WavePlotWindow
  - 目的: GUI 上でサンプルをプロットし、CAP_READY_TO_SHOW を受けて表示・保存を行う。
  - 候補実装ファイル: `src/main/scala/guisystem/*`（UI 関連ファイル群）
  - 推奨 API:
    - def showCapture(csvPath: String, corrId: String): Unit
    - def exportCsv(csvPath: String): Boolean
  - 優先度: M

Concrete next-steps for implementers (short checklist)
- 確定: 上記 API のうちプロジェクト内にすでに近いシグネチャがあるかをコードベースから探す。
- 追加: 必要なら小さなアダプタ関数を追加して、既存クラスの public API を整える（例: applyPending() を processmanager に公開する）。
- テスト: 各 API をモックしてユニットテストを追加。STOP と timeout に関する統合テストを作成する。

Suggested owner / assignment pattern
- HW interface (SineDacThread): HW/firmware 担当とソフト担当のペアで作業
- DiBank / processmanager: control ソフト担当
- Capture / host_client: host_client の保守者（Python）と Scala GUI のインテグレーション担当

Notes:
- このファイルは implementers のためのブリッジ文書です。実装が確定したら、ここに具体的なクラス/ファイル名と実装担当者名を追記してください。


## D5 コンポーネント → 実装候補

- SineDacThread
  - 設計想定: Python のワーカスレッド。DAC 出力やランプ制御を担当。
  - 実装候補 (リポジトリ): 現状、同名の Python クラスは見つかりませんでした。
    - GUI 実装のメインは Scala (`src/main/scala/guisystem/*`) に存在します。Scala 側で同等の役割を担うクラス（例: 出力制御用の module/actor）へマッピングが必要です。
    - 候補探索: `src/main/scala/guisystem/` 以下の `processmanager.scala`, `actor.scala`, `builder.scala` などは起動/終了やモジュール管理を行っているため、出力制御の責務が Scala にある場合はここへ紐づけます。

- DiBank
  - 設計想定: DI の pending/actual を管理するコンポーネント。
  - 実装候補: host_client/mock_server.py のステート管理（`STATE["di_byte"]` 等）や `host_client/openapi_adapter.py` の API 層が DI のリモート操作を扱いますが、ローカルの DiBank クラス実装は見当たりません。

### リポジトリ内の候補マッピング（暫定）

- Scala 実装候補:
  - `src/main/scala/guisystem/builder.scala` — アプリケーションの起動/終了とモジュール管理を担当。D5 のグローバルライフサイクル（BOOT/READY/SHUTDOWN）との対応を注記しています。
  - `src/main/scala/guisystem/processmanager.scala` — モジュール/プロセス管理の責務があり、IO/出力制御や安全シャットダウンの実装場所である可能性があります（例: 出力チャネル 1 の振る舞いを担うクラスへ紐づけてください）。
  - `src/main/scala/guisystem/actor.scala` — イベントログや実行キューを扱うため、D4 のログ/トレース要件や corr_id トレースの実装ポイントとして重要です。

- Python 実装候補 / 補助モジュール:
  - `host_client/mock_server.py` — テスト用のステート管理（di_byte / pending_di_byte / dac 等）を含む。DiBank の外部 API を模している。
  - `host_client/openapi_adapter.py` と `host_client/openapi_client/...` — Capture の HTTP API (capture_start) モデルとクライアントが生成済みであり、D4 の分散シーケンス（Host→RPi→INV）の外部側をテストするのに利用可能。

注: 上記は暫定マッピングです。各ファイルに D5 用語（SineDacThread 等）がどのように実装されているか、具体的な関数名やクラス名の追記をお願いします。

- Capture subsystem (start_capture / stop_capture)
  - 設計想定: 波形取得の開始/停止、データ保持・保存・表示を担う。
  - 実装候補: `host_client` 側に OpenAPI クライアントとモデルが生成済み（`host_client/openapi_client/.../capture_start_request.py` 等）。WavePlotWindow 相当の UI コンポーネントは Scala GUI 実装に含まれる可能性があります。Python 実装として明確な WavePlotWindow クラスは見つかりません。

- WavePlotWindow
  - 設計想定: 波形表示ウィンドウ（CSV 保存や表示制御を行う）。
  - 実装候補: 現状未検出。UI が Scala 実装である場合は Scala 側の表示コンポーネントへ紐づける必要があります。

## ギャップと推奨アクション（短期）
- ドキュメント（D5）は Python/Tkinter 実装を想定した記述が多いが、リポジトリのメイン GUI は Scala 実装であるため、D5 の用語を Scala のクラス/モジュールへマッピングする作業を実施して下さい。
- 具体的には各 D5 要素に対して「実装担当（Scala/Python）」「候補ソースファイル」「不足しているクラス/関数」を一覧化することを推奨します（このファイルはそのためのテンプレート）。

## 参考コマンド（開発者向け）
- ドキュメント内の大文字トークンを検索する例（PowerShell）:

  Get-ChildItem -Recurse docs | Select-String -Pattern "\b[A-Z]{3,}[A-Z0-9_]*\b"

---

更新履歴:
- 2025-12-21: 初版（暫定）
