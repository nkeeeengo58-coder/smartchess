# openapi_client（生成クライアント）概要

## 概要
`host_client/openapi_client` は OpenAPI Generator 等で生成された HTTP クライアント実装が格納されています。主に `smart_checker_host_raspberry_pi_api_client` パッケージがあり、API 呼び出しとモデル定義が含まれます。

## 主要構成
- `client.py` : HTTP クライアントラッパ（内部で httpx 等を利用）
- `api/default/*.py` : 各エンドポイントに対応する関数（sync/async 両方を含む場合あり）
- `models/*.py` : リクエスト・レスポンスのモデルクラス（`.to_dict()` を持つ）
- `pyproject.toml` : 生成クライアントのパッケージ設定（存在するため pip install 可能）

## データフロー（簡易）
```mermaid
flowchart LR
    Adapter[OpenAPIAdapter] -->|sync call| GeneratedAPI
    GeneratedAPI -->|httpx request| RemoteServer
    RemoteServer -->|http response| GeneratedAPI
    GeneratedAPI -->|Model| Adapter
```

## 注意点
- 生成クライアントは `httpx`、`attrs` 等の依存を持っているため、CI や実行環境でこれらがインストールされていることを確認してください。
- トップレベル `host_client` を `pip install -e host_client` でインストールしようとした際に失敗したのは、`host_client` ルートに `pyproject.toml`（または setup.py）が無かったためです。`openapi_client` サブパッケージ自身はパッケージ化されているため個別に扱えます。

---

以上が host_client 主要ファイルの初期ドキュメントです。追加で各ファイルごとにシーケンス図、テストカバレッジ、具体的なメソッドシグネチャ一覧（引数と戻り値型）を追記できます。どれを優先しますか？