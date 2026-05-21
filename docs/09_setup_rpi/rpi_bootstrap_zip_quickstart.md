# RPi 初期セットアップ（zip + 1コマンド）

この手順では、Pythonコード本体を変更せずに、以下を zip へ同梱して一括導入します。

- config.txt 追記設定
- systemd 本体unit + override 設定
- オフライン wheel 一式
- Pythonコード本体（`pi/`）
- セットアップ実行スクリプト

成果物:

- `smartchecker_rpi_bootstrap.zip`

---

## 1. PC側: wheel を準備

オンライン接続できる PC で、Raspberry Pi 用 wheel を取得します。

```bash
chmod +x tools/download_rpi_bootstrap_wheels.sh
./tools/download_rpi_bootstrap_wheels.sh ./dist/rpi_wheels_rpi
```

このスクリプトは以下を考慮します。

- Flask の下位依存（Werkzeug, Jinja2 など）も取得する
- `MarkupSafe`, `RPi.GPIO`, `spidev` は Raspberry Pi 上でビルドできるよう source で取得する
- `rpi-lgpio` は取得するが、ホスト依存の `lgpio` wheel は同梱しない

---

## 2. PC側: zip を生成

このリポジトリのルートで次を実行します。

```bash
chmod +x tools/create_rpi_bootstrap_bundle.sh
./tools/create_rpi_bootstrap_bundle.sh ./dist/rpi_wheels_rpi ./dist
```

生成物:

- `dist/smartchecker_rpi_bootstrap.zip`

> 同梱内容: wheel一式、config.txt.append（SPI0/SPI1/I2C0/I2C1有効化）、systemd本体unitテンプレート、systemd override、Pythonコード（`pi/`アーカイブ）、bootstrap実行スクリプト

---

## 3. RPi側: unzip + 実行

zip を RPi へ転送後、次を実行します。

```bash
sudo unzip smartchecker_rpi_bootstrap.zip -d /opt
sudo bash /opt/smartchecker_rpi_bootstrap/scripts/bootstrap.sh
```

必要に応じて環境変数で上書きできます。

```bash
sudo SMARTCHECKER_USER=yaskawa \
     SMARTCHECKER_REPO_DIR=/home/yaskawa/smartchecker-speckit \
     SMARTCHECKER_SERVICE=smartchecker \
     bash /opt/smartchecker_rpi_bootstrap/scripts/bootstrap.sh

# 既存サービスunitを強制的に置き換える場合
sudo SMARTCHECKER_REPLACE_SERVICE=1 \
  SMARTCHECKER_USER=yaskawa \
  SMARTCHECKER_REPO_DIR=/home/yaskawa/smartchecker-speckit \
  SMARTCHECKER_SERVICE=smartchecker \
  bash /opt/smartchecker_rpi_bootstrap/scripts/bootstrap.sh
```

---

## 4. 何が自動で行われるか

`bootstrap.sh` は次を実行します。

- `/boot/firmware/config.txt` または `/boot/config.txt` に必要パラメータを追記
  - `dtparam=spi=on` — SPI0 有効化 (LTC2668 DAC①用)
  - `dtoverlay=spi1-3cs` — SPI1 有効化 + 3チップセレクト (AD7928 ADC用)
  - `dtparam=i2c_arm=on` — I2C1 有効化 (IO Expander #3/MFDI用)
  - `dtparam=i2c_vc=on` — I2C0 有効化 (IO Expander #1/#2 PWM/DO用)
- `pi/rpi_service/.venv` の作成
- 同梱された Pythonコード（`source/python_source.tar.gz`）を `SMARTCHECKER_REPO_DIR` に展開
- ローカル wheel から依存導入（`--no-index --find-links`）
- `requirements-offline.txt` に基づき Flask 下位依存も含めてオフライン導入
- `override.conf` を `/etc/systemd/system/<service>.service.d/` に配置
- `smartchecker.service.template` から `/etc/systemd/system/<service>.service` を生成（既存unitがある場合は保持）
- `systemctl daemon-reload` / `restart` 実行
- `http://127.0.0.1:8000/api/v1/status` の簡易確認

`config.txt` に新規追記が入った場合は、最後に `sudo reboot` を実施してください。

---

## 5. 注意点

- `spidev`, `MarkupSafe`, `RPi.GPIO` はソース導入のため、ビルドツールが必要な場合があります。
- Raspberry Pi 5 で GPIO 互換が必要な場合、`rpi-lgpio` wheel を同梱してください。
- `SMARTCHECKER_I2C0_BUS` は機種により `0` または `10` の可能性があります。必要に応じて `override.conf` を調整してください。
