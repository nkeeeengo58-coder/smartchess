# Building a standalone executable for RPi: `smartchecker-runner`

このドキュメントは、Raspberry Pi 上で動作する単一ファイル実行可能（exe 相当）を作成する手順を示します。作成するバイナリは `pi/rpi_service/runner.py` を実行するもので、起動すると SPI 経由の端子出力パターンを送り、必要に応じて指定した HTTP エンドポイントに `di_byte` を POST します。

前提
- Raspberry Pi OS（または同等の Linux）
- Python3 と仮想環境（推奨）
- SPI が有効（`raspi-config` で SPI を ON にする）

ステップ

1) Raspberry Pi 上で venv を作る（推奨）

```powershell
# 例: /home/pi/smartchecker
python3 -m venv .venv
.venv\Scripts\Activate.ps1  # PowerShell on Windows; on RPi use: source .venv/bin/activate
```

（Raspberry Pi の通常シェルでは）
```bash
python3 -m venv .venv
source .venv/bin/activate
```

2) 依存をインストール

```bash
pip install -r pi/rpi_service/requirements.txt
# PyInstaller をインストール
pip install pyinstaller
```

注意: `spidev` は C 拡張を含むため、インストールにビルドツールやヘッダが必要になる場合があります。通常は Raspberry Pi の公式イメージではそのまま pip インストールできます。

3) ビルド（PyInstaller）

プロジェクトルートで次を実行します。

```bash
cd pi/rpi_service
pyinstaller --onefile --name smartchecker-runner runner.py
```

生成物: `dist/smartchecker-runner`（単一バイナリ）

4) 実行権限と SPI アクセス

SPI デバイス（/dev/spidev0.0 等）へアクセスするには適切な権限が必要です。テスト用途では root で実行するか、`spi` グループに所属させます。

```bash
# root で試す（動作確認用）
sudo ./dist/smartchecker-runner --bus 0 --device 0 --cycles 5

# ユーザーで実行する場合は spi グループに追加
sudo usermod -a -G spi $(whoami)
newgrp spi
./dist/smartchecker-runner --bus 0 --device 0 --cycles 5
```

5) GUI/PC との連携（オプション）

PC 側に `http://<pc-ip>:<port>/api/v1/di/apply` のような受信エンドポイントがあれば、`--target` オプションを使うことで実行中に逐次 POST 送信します。

例: 

```bash
./dist/smartchecker-runner --target http://192.168.11.100:8000/api/v1/di/apply --cycles 3
```

6) 目視確認フロー（短いチェックリスト）
- LED やインジケータを IO expander の出力に接続
- SPI が有効であることを確認（`ls /dev/spidev*`）
- バイナリを root で実行し、1秒以内にピンが順次点灯/消灯することを確認
- `--target` を指定した場合、POST の応答コードが 2xx で返ることを確認

トラブルシュート
- `spidev` が import できない場合: venv の Python と PyInstaller の実行環境が一致しているか確認してください。
- PyInstaller でビルド後に起動できない場合: まず venv 下で `python runner.py` を直接実行し、正常に動くか確認してください。

補足: 本バイナリはテスト/目視確認目的のツールです。本番では systemd ユニットで Python モジュールを venv 下の python で実行する方法を推奨します。
