# RPi 実装計画（ひな形）

作成日: 2025-12-21

目的:
- `Host -> RPi -> Inverter` の経路における RPi 側ソフトウェアのひな形を提供し、設計仕様の抜けを docs 内で埋めつつ実装へ橋渡しする。

含まれる内容（概要）:
- HTTP API（Host からの ControlCommand 受信）
- コマンド検証ロジック（スキーマ・レンジ・モード）
- Inverter への転送アダプタ（Modbus/Serial 想定）
- STOP 優先処理と safe-state 遷移
- Capture / DI サブシステムのインタフェース
- systemd ユニットと起動手順

実装概要（リポジトリ内）:
- `pi/rpi_service/main.py` — Flask ベースの HTTP エージェント（エンドポイント: /api/v1/control, /stop, /capture/*, /di/*, /status）
- `pi/rpi_service/inverter_adapter.py` — インバータ通信のスタブ（要: 実装）
- `pi/rpi_service/capture.py` — キャプチャ制御のスタブ
- `pi/rpi_service/di_bank.py` — DI pending/apply のスタブ

未仕様 / 決めるべき項目（設計書を追加済み）:
1. Inverter プロトコル: Modbus-RTU / Modbus-TCP / 独自シリアル? （`docs/04_architecture/md/req_rpi_inverter_interface.md` を作成予定）
2. STOP の ACK 待ちの定義とタイムアウト（短期案は 3s） → `d4_command_sequence_design.md` に暫定記載
3. safe-state の具体定義（例: DI=0, 出力停止, ログ記録, LED 表示） → `docs/04_architecture/md/rpi_safe_state.md` を作成済
4. Security: API 認証（TLS / API Key）要否と手順

次の作業（推奨）:
- Inverter adapter の実装（ハード担当と協議）
- systemd ユニット作成と起動確認
- 起動時自動テスト（mock_server との接続確認）

インストール手順（概略）:
1. Python3.8+ をインストール
2. 仮想環境作成: `python -m venv .venv && . .venv/bin/activate`
3. 依存インストール（Flask など）: `pip install flask`
4. systemd ユニットを `/etc/systemd/system/smartchecker-rpi.service` にコピー
5. systemctl daemon-reload; systemctl enable --now smartchecker-rpi

リンク:
- RPi 制御フロー: `docs/04_architecture/mmd/d4_command_sequences.mmd`
- 現行 STOP 短期方針: `docs/04_architecture/md/d4_command_sequence_design.md`
