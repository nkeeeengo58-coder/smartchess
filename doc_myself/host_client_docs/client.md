# client.py - SmartCheckerClient

<!-- AUTO-API-START:client -->

### Auto-generated API (from code)

- Class `Client`
  - `with_headers(self, headers)`
  - `with_cookies(self, cookies)`
  - `with_timeout(self, timeout)`
  - `set_httpx_client(self, client)`
  - `get_httpx_client(self)`
  - `__enter__(self)`
  - `__exit__(self, *args, **kwargs)`
  - `set_async_httpx_client(self, async_client)`
  - `get_async_httpx_client(self)`
- Class `AuthenticatedClient`
  - `with_headers(self, headers)`
  - `with_cookies(self, cookies)`
  - `with_timeout(self, timeout)`
  - `set_httpx_client(self, client)`
  - `get_httpx_client(self)`
  - `__enter__(self)`
  - `__exit__(self, *args, **kwargs)`
  - `set_async_httpx_client(self, async_client)`
  - `get_async_httpx_client(self)`


<!-- AUTO-API-END:client -->

## 概要
`client.py` は軽量な同期 REST + WebSocket クライアント `SmartCheckerClient` を提供します。
GUI やスクリプトがホスト（RPi 側 HIL サービス）とやり取りするためのシンプルなラッパです。

## 主なクラス / メソッド
- `SmartCheckerClient(base_url, ws_url=None, timeout=5.0)`
  - `_post(path, payload)` : requests.post を使った POST
  - `_get(path, params)` : requests.get を使った GET
  - `modbus_read(address, quantity=1, unit_id=1, function_code=3, fmt='uint16')`
  - `modbus_write(address, value=None, values=None, unit_id=1, function_code=6, fmt='uint16')`
  - `get_di()`, `put_di_pending(di_byte)`, `start_di(di_byte=None)`, `stop_di()`
  - DAC / capture 系メソッド（`get_dac_status`, `put_dac_command`, `post_dac_run`, `post_dac_stop`, `capture_start`, `capture_stop`）
  - WebSocket ハンドラと接続メソッド：`ws_connect`, `ws_close`, `register_ws_callback`

## クラス図（擬似）
```mermaid
classDiagram
    class SmartCheckerClient {
        -base_url: str
        -ws_url: Optional[str]
        -timeout: float
        -_ws: WebSocketApp|None
        -_ws_thread: Thread|None
        -_ws_callbacks: dict
        +modbus_read(address, quantity=1, ...)
        +modbus_write(address, value=None, values=None, ...)
        +get_di()
        +put_di_pending(di_byte)
        +ws_connect(ws_url=None)
        +register_ws_callback(event_type, fn)
    }
```

## データフロー（簡易）
```mermaid
flowchart LR
    GUI -->|HTTP POST /api/v1/modbus/read| HostSmartService
    GUI -->|WS connect| HostSmartServiceWS
    HostSmartServiceWS -->|status.update messages| GUI
```

## 使用上の注意
- `requests` を使って同期 HTTP を行うため、GUI 側ではブロッキングを避ける目的でワーカースレッドから呼ぶか、GUI 側でラッパー（非同期化）すること。
- WebSocket 実装は `websocket-client` ライブラリを利用。コールバックで受け取った JSON を登録されたハンドラに渡す。
- 戻り値はモックサーバの仕様に依存しており、成功時は dict を返す。

## 例
```python
c = SmartCheckerClient('http://127.0.0.1:8000/api/v1')
print(c.modbus_read(0x20, quantity=1))
```

---

## メソッド一覧（シグネチャと説明）

- modbus_read(address: int, quantity: int = 1, unit_id: int = 1, function_code: int = 3, fmt: str = 'uint16') -> Dict[str, Any]
    - 指定アドレスの保持レジスタを読み取る（ポスト先: `/modbus/read`）。戻りはサーバ応答の JSON。

- modbus_write(address: int, value: Optional[int] = None, values: Optional[list] = None, unit_id: int = 1, function_code: int = 6, fmt: str = 'uint16') -> Dict[str, Any]
    - 単一または複数レジスタの書き込み（ポスト先: `/modbus/write`）。`values` が指定されると複数書き込み想定。

- get_di() -> Dict[str, Any]
    - `GET /di` を呼び DI 状態を取得。

- put_di_pending(di_byte: int) -> Dict[str, Any]
    - `PUT /di/pending` で pending 値を設定（下位4bitのみ有効、CH1..CH4）。

- start_di(di_byte: Optional[int] = None) -> Dict[str, Any]
    - `POST /di/start` で pending を適用、または指定値を適用（下位4bitのみ有効、CH1..CH4）。

- stop_di() -> Dict[str, Any]
    - `POST /di/stop` で DI をクリア。

- get_dac_status() -> Dict[str, Any]
    - `GET /dac/status` で DAC のステータスを取得。

- put_dac_command(freq_hz: float, acc_s: float) -> Dict[str, Any]
    - `POST /dac/command` でコマンドを適用。

- post_dac_run(freq_hz: Optional[float] = None, acc_s: Optional[float] = None) -> Dict[str, Any]
    - `POST /dac/run` で DAC を開始。

- post_dac_stop(acc_s: Optional[float] = None) -> Dict[str, Any]
    - `POST /dac/stop` で DAC を停止。

- capture_start(sample_rate_hz: Optional[float] = None, max_duration_s: Optional[float] = None) -> Dict[str, Any]
    - キャプチャ開始（`/capture/start`）。

- capture_stop(capture_id: str, return_data: bool = True, save_csv: bool = True) -> Dict[str, Any]
    - キャプチャ停止（`/capture/stop`）。

- ws_connect(ws_url: Optional[str] = None) -> None
    - WebSocket に接続しバックグラウンドスレッドで `run_forever` を開始する。

- ws_close() -> None
    - WebSocket を閉じ、スレッドを join する。

- register_ws_callback(event_type: str, fn: Callable) -> None
    - 特定イベントタイプ（例: `status.update`）のコールバックを登録する。

## 使い方の短いサンプル（同期で簡潔）

```python
from host_client.client import SmartCheckerClient

client = SmartCheckerClient(base_url='http://127.0.0.1:8000/api/v1')
resp = client.modbus_read(0x20)
if resp.get('ok'):
        values = resp['data']['values']
        print('Values:', values)
else:
        print('Error:', resp.get('error'))
```

## 図（レンダリング後）

以下の図は `doc_myself/host_client_docs/assets/*.mmd` をレンダリングした SVG を参照します。レンダリングはローカルの `npx mmdc` か、付属の GitHub Actions ワークフローで行えます。

![Client class](assets/client_class.svg)
