# Integration Test Specification — Host GUI ↔ Mock Server

対象: `gui/pc/mf_tab_tk.py` の HTTP/WS 経路および `host_client` ラッパーの統合検証

目的:
- GUI が依存する RPi HIL Service の HTTP と WebSocket インタフェース（モック）との相互運用性を検証する。
- 特に `modbus/read` のリクエスト/レスポンス整合性、及び `/api/v1/io/ao` POST が WS ブロードキャストに反映されることを確認する。

前提:
- 開発用モックサーバ: `host_client/mock_server.py` がリポジトリにあること。
- テストはローカルで実行し、mock server をプロセス内で立ち上げて制御する。

テストケース:

1) SC-TST-101: Modbus read via HTTP
- 説明: `POST /api/v1/modbus/read` に対し、address=0x20 を指定すると設計ドキュメント例に従って 0x0065 を返すことを検証する。
- 手順:
  1. mock_server をポート 9000 で起動（テスト内でバックグラウンド起動）。
  2. SmartCheckerClient(base_url='http://127.0.0.1:9000/api/v1').modbus_read(address=0x20, quantity=1)
  3. レスポンスの data.values[0] が 0x0065 であることを確認。
- 期待結果: PASS

2) SC-TST-102: AO set and WS broadcast
- 説明: `POST /api/v1/io/ao` で ao1 に値を設定した際、WS の `status.update` ブロードキャスト内に ao1 値が含まれることを検証する。
- 手順:
  1. mock_server をポート 9000 で起動（同一テストセッション）。
  2. requests.post('http://127.0.0.1:9000/api/v1/io/ao', json={"channel":"ao1","value":4.2}) を実行して 200 を確認。
  3. WebSocket `/ws/v1` に接続し、最大 3 秒待って `status.update` メッセージを受信し、`ao1` が 4.2 に等しいことを確認。
- 期待結果: PASS

実行成果物:
- JUnit XML (pytest) を `reports/integration/junit_integration.xml` に保存
- 結果サマリ Markdown を `reports/integration/integration-test-results.md` に保存

注意事項:
- mock_server の broadcast_loop は 1 秒間隔で送信するため、WS の受信待機は十分に長く取ること（3秒推奨）。
- ポート 9000 が空いていることを確認してください。
