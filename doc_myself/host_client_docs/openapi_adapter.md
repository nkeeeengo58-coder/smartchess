# openapi_adapter.py

<!-- AUTO-API-START:openapi_adapter -->

### Auto-generated API (from code)

- Class `OpenAPIAdapter`
  - `__init__(self, base_url, timeout)`
  - `get_di(self)`
  - `put_di_pending(self, di_byte)`
  - `start_di(self, di_byte)`
  - `stop_di(self)`
  - `get_dac_status(self)`


<!-- AUTO-API-END:openapi_adapter -->

## 概要
`openapi_adapter.py` は自動生成された OpenAPI クライアント（`openapi_client.smart_checker_host_raspberry_pi_api_client`）をラップして、既存コードが期待するプレーンな dict ベースの API を提供するアダプタです。

生成クライアントは型付きのモデルと sync/async の API 呼び出しを提供するため、その戻り値 (`Model` オブジェクト) を `.to_dict()` に変換して GUI 側の呼び出しを壊さないようにしています。

## 主要クラス / メソッド
- `OpenAPIAdapter(base_url: str, timeout: Optional[float]=None)`
  - `get_di()`
  - `put_di_pending(di_byte)`
  - `start_di(di_byte=None)`
  - `stop_di()`
  - `get_dac_status()`

内部で `APIClient`（生成クライアント）を `client = APIClient(base_url=base_url)` で保持し、各エンドポイント関数を呼ぶ。

## クラス図（擬似）
```mermaid
classDiagram
    class OpenAPIAdapter {
        -client: APIClient
        +get_di()
        +put_di_pending(di_byte)
        +start_di(di_byte=None)
        +stop_di()
    }
    class APIClient
    OpenAPIAdapter --> APIClient
```

## データフロー（簡易）
```mermaid
flowchart LR
    GUI -->|adapter.get_di()| OpenAPIAdapter
    OpenAPIAdapter -->|api_get_di.sync(client=client)| GeneratedAPI
    GeneratedAPI -->|Model instance| OpenAPIAdapter
    OpenAPIAdapter -->|to_dict()| GUI
```

## 注意点
- 生成クライアントは `httpx` などの依存を持つため、CI/実行環境で `httpx` がインストールされている必要があります。
- タイムアウト等は生成クライアントの `with_timeout()` で設定しようとしているため、runtime に `httpx` がないと無効化されます（例外は握り潰される実装）。
- 互換性のために戻り値を dict にしているが、今後移行する場合は GUI 側で生成モデルを直接扱う方が型安全。

---

## メソッド一覧（シグネチャ）

- get_di() -> Optional[Dict[str, Any]]
    - `api_get_di.sync(client=self.client)` を呼ぶ

- put_di_pending(di_byte: int) -> Optional[Dict[str, Any]]
    - `DISetPendingRequest(di_byte=di_byte)` を作成して `api_put_di_pending.sync` を呼ぶ（下位4bitのみ有効、CH1..CH4）

- start_di(di_byte: Optional[int] = None) -> Optional[Dict[str, Any]]
    - `DIStartRequest` を渡して `api_post_di_start.sync` を呼ぶ（下位4bitのみ有効、CH1..CH4）

- stop_di() -> Optional[Dict[str, Any]]
    - `PostDiStopBody()` を渡して `api_post_di_stop.sync` を呼ぶ

- get_dac_status() -> Optional[Dict[str, Any]]
    - `api_get_dac_status.sync` を呼ぶ

## 使い方（短い例）
```python
from host_client.openapi_adapter import OpenAPIAdapter

adapter = OpenAPIAdapter('http://127.0.0.1:8000/api/v1')
print(adapter.get_di())
```
