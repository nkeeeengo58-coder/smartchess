# RPi Safe State 定義（暫定）

作成日: 2025-12-21

目的:
- リンクロスや Inverter 応答タイムアウト、STOP 未取得時などに RPi が遷移する「安全状態」の具体的な動作を定義する。

暫定定義（実装必須）:
1) 出力停止
   - すべての DAC/出力チャンネルを安全値に設定（例: 0V または OFF）。
2) DI/DO の初期化
   - DI の保留値をクリア、すべての出力を OFF。
3) Capture の停止
   - 進行中のキャプチャを即時停止し、データを保護領域に保存する。
4) ログとアラート
   - 事象を詳細ログとして残す（corr_id、timestamp、reason、inverter_resp など）。
5) Host への通知
   - `RPi -> Host` に対しエラーメッセージ（例: inverter_comm_timeout / link_loss）を返す。

実装メモ:
- `pi/rpi_service/main.py` の `_handle_sigterm` や STOP ハンドリングで safe-state 遷移を呼び出す。
- ハードウェア固有の safe-values は inverter_adapter に定義する。
