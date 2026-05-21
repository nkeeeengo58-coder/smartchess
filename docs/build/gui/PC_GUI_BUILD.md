````markdown
# PC GUI exe (Windows) ビルド手順

この文書はリポジトリ内にある PC 向け Tk GUI (`gui/pc/mf_tab_tk.py`) を単一の Windows exe にパッケージする手順を示します。

前提:
- Windows 環境 (PowerShell)
- Python 3.8+ がインストール済み

手順:

1) プロジェクトルートへ移動

```powershell
cd C:\WK\Python\Smartchecker\smartchess
```

2) ビルドスクリプトを実行

```powershell
.\tools\build_exe.ps1
```

説明:
- スクリプトは `.venv` を作り、PyInstaller をインストールして `launch_pc_gui.py` を単一ファイル exe にします。
- 出力は `dist\` に置かれます。

## PC → Raspberry Pi 通信機能

PC GUI の操作コマンド（Run, Stop, パラメータ変更など）は、Raspberry Pi 上で実行される制御サービスへ通信で送信されます。

### 通信の流れ

1. **PC GUI (`gui/pc/mf_tab_tk.py`)** - ユーザーが GUI から操作を入力
2. **OpenAPI クライアント (`host_client/openapi_client/`)** - REST API 形式でリクエストを生成
3. **ネットワーク経由** - HTTP/HTTPS で Raspberry Pi へ送信
4. **Raspberry Pi サービス (`pi/rpi_service/`)** - リクエストを受信して制御実行
5. **ステータス/データ返却** - Raspberry Pi からの応答を PC GUI で表示

### 前提条件

- Raspberry Pi の制御サービスが起動済み
- PC と Raspberry Pi が同一ネットワークで通信可能
- 設定ファイル（e.g., `host_client/config.ini`）で Raspberry Pi のアドレス/ポートが正しく設定されている

### テスト方法

- `host_client/mock_server.py` を使用してモックサーバで PC GUI の動作確認が可能
- 実機テストは `tests/test_gui_e2e.py` でエンドツーエンド検証

注意（クロスビルド）:
- PC 用の exe（Windows）を作るにはこの PowerShell スクリプトで問題ありません。
- Raspberry Pi 用のバイナリは Linux（ARM）ターゲットになります。Windows 上で直接ビルドしても Pi 用の実行ファイルは得られません。Pi 用バイナリを作るには次のいずれかを使ってください:
	- Raspberry Pi 本体上で `pi/rpi_service/build_exe.sh` を実行する（推奨）
	- WSL の Linux 環境から `tools/build_rpi_with_wsl.ps1` を使ってビルドする（ドキュメント参照）
	- ARM ベースのビルド環境 / コンテナを使う

トラブルシューティング:
- 依存パッケージ (host_client 等) が正しくバンドルされない場合、`tools\build_exe.ps1` の `--add-data` オプションを編集して追加のファイル/フォルダを指定してください。
- matplotlib の Tk バックエンド周りで DLL が必要になる場合があります。エラーメッセージを教えてください。

セキュリティ/配布注意:
- exe を配布する場合、適切な署名や配布ポリシーに従ってください。

````
