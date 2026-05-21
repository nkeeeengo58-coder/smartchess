# mock_server.py

<!-- AUTO-API-START:mock_server -->

### Auto-generated API (from code)

- Functions:
  - `create_app()`

<!-- AUTO-API-END:mock_server -->

## 概要
`mock_server.py` は開発・テスト用の軽量 aiohttp ベースのモックサーバです。GUI やクライアントの動作確認／E2E テスト用に HTTP エンドポイントと WebSocket を提供します。

## 主要エンドポイント / 機能
- HTTP
  - `GET /api/v1/di` : 現在の DI バイト値と pending を返す
  - `PUT /api/v1/di/pending` : pending DI 値の設定
  - `POST /api/v1/di/start` : pending を適用（または body に di_byte を指定）
  - `POST /api/v1/di/stop` : DI を 0 にする
  - `POST /api/v1/io/ao` : AO (ao1/ao2) 値の設定
  - `POST /api/v1/modbus/read` : Modbus 読み取りを模擬（address に応じた固定値を返す）
- WebSocket
  - `GET /ws/v1` : 1秒ごとに `status.update` ペイロードをブロードキャスト

## 主要関数
- `create_app()` : aiohttp アプリを作成し、ルータを登録
- `post_modbus_read(request)` : Modbus read のシミュレータ
- `broadcast_loop()` : WS クライアントへ定期的に状態を送る

## クラス図（擬似）
```mermaid
classDiagram
    direction TB
    class mock_server {
        +STATE: dict
        +WS_CLIENTS: set
        +create_app()
        +post_modbus_read(request)
        +broadcast_loop()
    }
```

## データフロー（簡易）
```mermaid
flowchart LR
    Client[GUI / tests]
    Client -- HTTP POST /api/v1/modbus/read --> MockServer[mock_server.post_modbus_read]
    Client -- WS connect /ws/v1 --> MockServerWS[WebSocket]
    MockServerWS -- broadcast(status.update) --> Client
    Client -- HTTP PUT /api/v1/di/pending --> MockServer
```

## 動作例
- `python host_client/mock_server.py` で起動（デフォルト port 8000）
- GUI を別ターミナルで `gui/pc/ws_tk_sample.py` 等で接続して動作確認

## 注意点
- 問い合わせに対し deterministic な応答を返す設計（例: address 0x20 -> 0x0065）
- 実プロダクションの振る舞いを完全再現するものではなく、GUI の E2E 用に最小限の API を提供することが目的
- `aiohttp` が必要（CI でもインストール済みであることを確認）

---

## HTTP API 例（リクエスト / レスポンス）

- POST /api/v1/modbus/read
  - リクエスト JSON:
    ```json
    { "address": 32, "quantity": 1, "unit_id": 1 }
    ```
  - 成功レスポンス例:
    ```json
    { "ok": true, "data": { "values": [101] } }
    ```

- PUT /api/v1/di/pending
  - リクエスト JSON:
    ```json
    { "di_byte": 5 }
    ```
  - 成功レスポンス例:
    ```json
    { "ok": true, "data": { "pending_di_byte": 5 } }
    ```

## テスト時のヒント
- `post_modbus_read` は address に対して決定論的な値を返すため、テストでは期待値を固定しやすい（例: 0x20 -> 0x0065）。
- WebSocket は接続後 1 秒ごとに `status.update` を投げるので、E2E テストでは数秒待機して更新を検証すると良いです。
