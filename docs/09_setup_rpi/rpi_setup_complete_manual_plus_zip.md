# RPi セットアップ総合手順（手動作業込み / USB配布対応）

この文書は、新規 Raspberry Pi を現場導入する際の実行手順を、
「zip自動化」と「手動で必要な作業」を合わせて一本化したものです。

対象:
- オフライン導入（USBメモリ経由）
- Pythonコード、依存、systemd、SPI/I2C設定をまとめて導入

---

## 0. 事前条件

- PC 側で `smartchecker_rpi_bootstrap.zip` を生成済み
- zip は PC デスクトップに保存済み
- Raspberry Pi に SSH またはローカルコンソールでログイン可能
- 想定ユーザー: `yaskawa`（異なる場合は環境変数で上書き）

---

## 1. PC 側: USB へ zip をコピー

1. USB メモリを PC に接続する
2. デスクトップ上の `smartchecker_rpi_bootstrap.zip` を USB へコピーする
3. 安全な取り外しで USB を抜く

---

## 2. RPi 側: USB から zip を取り込み

```bash
mkdir -p /tmp/rpi_bootstrap
ls /media
ls /media/yaskawa
cp /media/yaskawa/*/smartchecker_rpi_bootstrap.zip /tmp/rpi_bootstrap/
ls -lh /tmp/rpi_bootstrap
```

補足:
- `cp` が失敗する場合は `ls /media/yaskawa/*` で実際のマウント名を確認する

---

## 3. zip 展開と自動セットアップ実行

標準実行:

```bash
sudo unzip /tmp/rpi_bootstrap/smartchecker_rpi_bootstrap.zip -d /opt
sudo bash /opt/smartchecker_rpi_bootstrap/scripts/bootstrap.sh
```

ユーザー/パス/サービス名を明示する場合:

```bash
sudo SMARTCHECKER_USER=yaskawa \
     SMARTCHECKER_REPO_DIR=/home/yaskawa/smartchecker-speckit \
     SMARTCHECKER_SERVICE=smartchecker \
     bash /opt/smartchecker_rpi_bootstrap/scripts/bootstrap.sh
```

既存の service unit も強制置換する場合:

```bash
sudo SMARTCHECKER_REPLACE_SERVICE=1 \
     SMARTCHECKER_USER=yaskawa \
     SMARTCHECKER_REPO_DIR=/home/yaskawa/smartchecker-speckit \
     SMARTCHECKER_SERVICE=smartchecker \
     bash /opt/smartchecker_rpi_bootstrap/scripts/bootstrap.sh
```

---

## 4. 自動セットアップで実施される内容

- Pythonコード展開（`source/python_source.tar.gz` -> `SMARTCHECKER_REPO_DIR`）
- venv 作成（`pi/rpi_service/.venv`）
- オフライン依存導入（`--no-index --find-links`）
- boot 設定追記
  - `dtparam=spi=on`（SPI0）
  - `dtoverlay=spi1-3cs`（SPI1）
  - `dtparam=i2c_arm=on`（I2C1）
  - `dtparam=i2c_vc=on`（I2C0）
- systemd 本体 unit 作成/更新
- systemd override 配置
- `daemon-reload` / `enable` / `restart`
- ローカル API 疎通確認

---

## 5. 手動で必要な作業（重要）

### 5-1. OS 基本パッケージの確認

```bash
python3 --version
systemctl --version
unzip -v
```

必要に応じて導入:
- `python3-venv`
- `tar`
- `unzip`

### 5-2. デバイスアクセス権限確認

実行ユーザーが以下へアクセス可能であることを確認:
- `spi`
- `i2c`
- `gpio`
- `dialout`（UART/RS-485 使用時）

### 5-3. RPi 5 の GPIO 互換（必要時）

`rpi-lgpio` を使う場合、環境によっては `python3-lgpio`（apt 側）が必要。

### 5-4. UART / RS-485 を使う場合（予定含む）

手動設定が必要:
- UART 有効化
- シリアルコンソール無効化
- `/dev/serial0` の確認

---

## 6. 再起動

boot 設定を追記した場合は再起動する。

```bash
sudo reboot
```

---

## 7. 最終確認（再起動後）

```bash
sudo systemctl status smartchecker --no-pager -l
curl -s http://127.0.0.1:8000/api/v1/status
ls -l /dev/spidev* /dev/i2c*
```

サービス名が `smartchecker-rpi` の場合:

```bash
sudo systemctl status smartchecker-rpi --no-pager -l
```

---

## 8. トラブル時の確認

```bash
journalctl -u smartchecker -n 120 --no-pager
journalctl -u smartchecker-rpi -n 120 --no-pager
```

よくある要因:
- `SMARTCHECKER_REPO_DIR` 不一致
- service 名不一致
- wheel 不足/破損
- SPI/I2C 有効化後の再起動未実施
