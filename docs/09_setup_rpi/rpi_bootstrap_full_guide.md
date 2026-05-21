# Raspberry Pi 立ち上げ完全手順（初期状態 → PC通信OK）

本書は、**初期状態の Raspberry Pi を、PC GUI から制御・状態監視できる状態まで**立ち上げるための実運用手順です。  
手順どおり実行すれば、担当者の判断を最小化して構築できます。

---

## 0. 前提

- PC と Raspberry Pi は有線LANで直結
- 目標IP
  - RPI: `192.168.11.41`
  - PC: `192.168.11.100`
- リポジトリ: `smartchecker-speckit`（本リポジトリ）
- RPIユーザー: `yaskawa`
- RPIサービス名: `smartchecker`

> オフライン運用（インターネット非接続）を前提にしています。

### この手順書の読み方

- 各章は「**実行コマンド**」→「**何をしているか / なぜ必要か**」の順で構成
- 原則、コマンドは上から順にそのまま実行する
- 分岐が必要な箇所は「期待値」「エラー時対処」に記載

---

## 1. PC 側の事前準備（1回だけ）

**何をしているか / なぜ必要か**
- RPIがオフラインのため、依存パッケージをPCで事前取得して持ち込む
- 依存不足（`flask`, `smbus2`, `spidev`）によるサービス起動失敗を防ぐ
- `spidev` は GUI RUN 時の実DAC出力に必須（未導入だと `dac.hardware.spi=false` になる）

### 1-1. Pythonの確認（Windows PowerShell）

```powershell
python --version
python -m pip --version
```

Pythonが無い場合:

```powershell
winget install Python.Python.3.12
```

### 1-2. RPIオフライン導入用 wheel を作成

```powershell
New-Item -ItemType Directory -Path C:\TEMP\rpi_wheels_rpi -Force | Out-Null

python -m pip download --dest C:\TEMP\rpi_wheels_rpi Flask==3.0.3 requests==2.32.3 smbus2 setuptools wheel
python -m pip download --dest C:\TEMP\rpi_wheels_rpi --no-binary=:all: spidev
```

**Raspberry Pi 5 を使用する場合は追加で以下も実行（GPIO制御に必要）：**

```powershell
# rpi-lgpio と lgpio（PyPIスタブ）をダウンロード
python -m pip download --dest C:\TEMP\rpi_wheels_rpi rpi-lgpio
```

> `rpi_lgpio-*.whl` および `lgpio-*.whl` が追加されること。  
> **注意:** PyPIの `lgpio` はスタブのみ。実際のlgpioはRPi上のaptで別途提供される（後述）。

確認:

```powershell
Get-ChildItem C:\TEMP\rpi_wheels_rpi
```

> `flask`, `requests`, `smbus2`, `setuptools`, `wheel`, `spidev-*.tar.gz` を含むこと。  
> RPi 5 の場合は `rpi_lgpio-*.whl`, `lgpio-*.whl` も含むこと。

### 1-3. USBメモリへコピー

- `C:\TEMP\rpi_wheels_rpi` フォルダを USB へコピー

---

## 2. Raspberry Pi 初期セットアップ

**何をしているか / なぜ必要か**
- PC↔RPIの通信経路（IP/物理リンク）が正常か先に確認
- アプリ障害とネットワーク障害を切り分けやすくする

### 2-1. ネットワーク/IP確認

RPIで確認:

```bash
hostname -I
```

`192.168.11.41` でない場合はネットワーク設定を修正。

PCで確認:

```powershell
ping 192.168.11.41
Test-NetConnection 192.168.11.41 -Port 22
```

---

## 3. リポジトリ配置

**何をしているか / なぜ必要か**
- `systemd` と実行ファイルの参照パスを固定化
- 実行実体の取り違え（別ディレクトリ起動）を防止

RPI上で（既存配置がある場合はそのパスを使う）:

```bash
cd /home/yaskawa
# 未配置なら clone
# git clone <repo-url> smartchecker-speckit

cd /home/yaskawa/smartchecker-speckit
```

---

## 4. オフライン依存導入（最重要）

**何をしているか / なぜ必要か**
- venvに必要依存を事前注入し、起動時に外部ネットワークへ依存しない構成にする
- `--no-index --find-links` で「ローカルwheelのみ」を明示し再現性を確保

### 4-1. USBからwheelを取り込み

```bash
mkdir -p /home/yaskawa/rpi_wheels_rpi
ls /media/yaskawa
cp -r /media/yaskawa/*/rpi_wheels_rpi/* /home/yaskawa/rpi_wheels_rpi/
ls /home/yaskawa/rpi_wheels_rpi | head
```

### 4-2. venv作成と依存導入

```bash
cd /home/yaskawa/smartchecker-speckit/pi/rpi_service
python3 -m venv .venv

/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/pip install --no-index --find-links=/home/yaskawa/rpi_wheels_rpi Flask==3.0.3 requests==2.32.3 smbus2 "setuptools>=61" wheel
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/pip install --no-index --find-links=/home/yaskawa/rpi_wheels_rpi --no-build-isolation --no-binary=:all: spidev
```

**Raspberry Pi 5 の場合：GPIO（PW_EN / 物理ピン15）を使用するため追加手順が必要**

```bash
# 1. rpi-lgpio を venv にインストール（PCからUSB転送した wheel を使用）
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/pip install \
  --no-index \
  --find-links=/home/yaskawa/rpi_wheels_rpi \
  rpi-lgpio

# 2. PyPIスタブの lgpio を削除し、システム側の実lgpioをvenvにリンク
#    （python3-lgpio は apt 済み前提。確認: dpkg -l python3-lgpio）
VENV_SITE=$(ls -d /home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/lib/python3.*/site-packages)
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/pip uninstall lgpio -y
ln -s /usr/lib/python3/dist-packages/_lgpio.cpython-*-aarch64-linux-gnu.so "$VENV_SITE/"
ln -s /usr/lib/python3/dist-packages/lgpio.py "$VENV_SITE/lgpio.py"
```

> **なぜこの手順が必要か**  
> Raspberry Pi 5 はチップ（RP1）が従来と異なり `RPi.GPIO 0.7.x` が動作しない。  
> `rpi-lgpio` は `RPi.GPIO` と互換のドロップイン代替品。  
> PyPIの `lgpio` はスタブのため、実際の `.so` はシステムの `python3-lgpio`（apt）から提供する必要がある。

導入確認:

```bash
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/python -c "import flask,requests,smbus2,spidev; print('deps ok')"
```

SPI確認:

```bash
ls -l /dev/spidev*
curl -s http://127.0.0.1:8000/api/v1/status
```

> `dac.hardware.spi` が `true` であること。

---

## 4-3. SPI1 有効化（MFAI / MFAO を使用する場合は必須）

**何をしているか / なぜ必要か**
- GAIA 系の MFAI / MFAO は SPI1 を使用する
- Raspberry Pi OS 側で SPI1 と 3 chip-select を有効化しないと、`/dev/spidev1.0` と `/dev/spidev1.2` が生成されず、MFAI / MFAO は動作しない
- 本設定が未実施だと、GUI から値を設定しても実機電圧は出力されない

### 4-3-1. `config.txt` の場所を確認

```bash
ls -l /boot/firmware/config.txt
ls -l /boot/config.txt
```

- 新しめの Raspberry Pi OS では `/boot/firmware/config.txt`
- 旧系では `/boot/config.txt`

### 4-3-2. 存在する方を `sudo` 付きで編集

```bash
sudo nano /boot/firmware/config.txt
```

もし上記が無い場合:

```bash
sudo nano /boot/config.txt
```

### 4-3-3. 以下を追加

```txt
dtparam=spi=on
dtoverlay=spi1-3cs
```

### 4-3-4. 保存して終了

`nano` の場合:

1. `Ctrl+O`
2. `Enter`
3. `Ctrl+X`

### 4-3-5. 再起動

```bash
sudo reboot
```

### 4-3-6. 再起動後に SPI1 デバイスノードを確認

```bash
ls -l /dev/spidev1.*
```

期待する結果:

```txt
/dev/spidev1.0
/dev/spidev1.1
/dev/spidev1.2
```

今回の実装で使用する対応:

- `/dev/spidev1.0` : DAC2（CS10*）
- `/dev/spidev1.2` : ADC（CS12*）

### 4-3-7. 設定後はサービスを再起動する

```bash
sudo systemctl restart smartchecker
```

別名サービスを使っている環境では以下のどちらかを使用:

```bash
sudo systemctl restart smartchecker.service
sudo systemctl restart smartchecker-rpi.service
```

### 4-3-8. SPI1 状態確認

```bash
curl -sS http://127.0.0.1:8000/api/v1/status | python3 -c '
import sys,json
d=json.load(sys.stdin); s=d.get("spi1",{}); h=s.get("hardware",{})
print("dac_dev_exists  =", h.get("dac_dev_exists"))
print("adc_dev_exists  =", h.get("adc_dev_exists"))
print("dac_spi_enabled =", h.get("dac_spi_enabled"))
print("adc_spi_enabled =", h.get("adc_spi_enabled"))
print("adc_model       =", h.get("adc_model"))      # ad7928 であること
print("adc_channels    =", h.get("adc_channels"))   # [0, 1] であること
print("resp_format     =", h.get("ad7928_resp_format"))  # a であること
print("last_adc_ok     =", s.get("last_adc_ok"))    # [True, True] であること
print("last_error      =", s.get("last_error"))     # 空であること
print("ao1/ao2         =", d.get("ao1"), d.get("ao2"))
'
```

確認ポイント:

- `spi1.hardware.dac_dev_exists = true`
- `spi1.hardware.adc_dev_exists = true`
- `spi1.hardware.dac_spi_enabled = true`
- `spi1.hardware.adc_spi_enabled = true`
- `spi1.hardware.adc_model = ad7928`
- `spi1.hardware.adc_channels = [0, 1]`
- `spi1.hardware.ad7928_resp_format = a` （`b` の場合は SPI モード設定の疑いあり）
- `spi1.last_adc_ok = [true, true]`

エラー時の見方:

- `spi1_dac_device_missing:/dev/spidev1.0`
  - SPI1 CE0 のデバイスノード未生成
- `spi1_adc_device_missing:/dev/spidev1.2`
  - SPI1 CE2 のデバイスノード未生成
- `last_error: ad7928_channel_mismatch:...` かつ `resp_format=b`
  - SPI モード誤設定またはチャネル配線の不一致→ セクション 9-6 参照

---

## 4-3b. I2C1 有効化（MFDI を使用する場合は必須）

**何をしているか / なぜ必要か**
- I2C1 は IO Expander #3（MFDI / デジタル入力）に接続されており、GPIO2（SDA1）/ GPIO3（SCL1）を使用する
- Raspberry Pi OS では `raspi-config` で I2C を有効化すると `dtparam=i2c_arm=on` が config.txt に追記される
- この設定がなければ電源投入後に `/dev/i2c-1` が生成されず、MFDI が取得できない
- `/dev/i2c-1` が存在するにも関わらず電源切り入り後に MFDI が通信できない場合は、**ソフトウェア側の初期化タイミング問題**が原因（セクション 4-3b-7 参照）

### 4-3b-1. 現在の I2C1 設定と状態を確認

```bash
# config.txt に i2c_arm=on が存在するか確認
grep -E 'i2c_arm' /boot/firmware/config.txt 2>/dev/null || \
grep -E 'i2c_arm' /boot/config.txt 2>/dev/null || \
echo "i2c_arm 設定が見つかりません（→ 追加が必要）"

# デバイスノードの確認
ls /dev/i2c*
```

`/dev/i2c-1` が存在しない場合は次の手順（4-3b-2〜4）で追加する。  
`/dev/i2c-1` が存在するのに MFDI が動作しない場合は 4-3b-7 へ進む。

### 4-3b-2. config.txt を開く（/dev/i2c-1 が存在しない場合のみ）

```bash
sudo nano /boot/firmware/config.txt
```

もし上記が無い場合:

```bash
sudo nano /boot/config.txt
```

### 4-3b-3. 以下を追加

```txt
dtparam=i2c_arm=on
dtparam=i2c_arm_baudrate=200000
```

補足:

- `i2c_arm` が GPIO2/GPIO3 側の I2C1 に相当する（Raspberry Pi の "ARM I2C"）
- `200000` は本実装で要求している 200 kbps に対応する
- `raspi-config` → 「Interface Options」→「I2C」で有効化した場合は `i2c_arm=on` のみ追記される（baudrate は省略されるため手動追記を推奨）

### 4-3b-4. 保存して再起動

`nano` の場合:

1. `Ctrl+O`
2. `Enter`
3. `Ctrl+X`

```bash
sudo reboot
```

### 4-3b-5. 再起動後に I2C1 のデバイスノードを確認

```bash
ls -l /dev/i2c*
i2cdetect -y 1
```

確認ポイント:

- `/dev/i2c-1` が存在すること
- `i2cdetect -y 1` で IO Expander #3 のアドレス `0x23` が見えること

補足:

- `UU` は「ドライバが使用中」の意味で異常ではない
- 何も表示されない場合は、配線・電源・GND の共通化を確認する

### 4-3b-6. API で MFDI を確認

```bash
curl -sS http://127.0.0.1:8000/api/v1/status | python3 -c '
import sys, json
d = json.load(sys.stdin)
print("di_byte (MFDI logical) =", hex(d.get("di_byte", 0)))
print("i2c1_health            =", d.get("i2c1_health"))
'
```

確認ポイント:

- `di_byte` が `0x0`〜`0xf` の間で MFDI 入力に応じて変化すること
- `i2c1_health = True` であること

### 4-3b-7. `/dev/i2c-1` が存在するのに電源切り入り後に MFDI が動作しない場合

**原因: ソフトウェアの初期化タイミング問題**

smartchecker サービスが Raspberry Pi の電源投入後にごく早い段階で起動した場合、I2C バスの準備が完了する前に IO Expander の初期化が走って失敗することがある。  
旧実装ではこの失敗結果（`None`）をキャッシュしていたため、その後 I2C バスが使用可能になっても再試行されず、サービスを再起動するまで MFDI が読めない状態が続いた。

**確認**: サービスを再起動するだけで MFDI が復帰する場合はこれが原因。

```bash
sudo systemctl restart smartchecker
# 復帰すれば初期化タイミング問題
```

**恒久修正**: `pi/rpi_service/di_bank.py` の初期化失敗時に `None` をキャッシュしないよう修正済み（2026-04-19）。  
リポジトリの最新コードをデプロイすれば電源切り入り後も自動回復する。

---

## 4-4. I2C0 有効化（MF タブ I2C0 監視を実機で使う場合は必須）

**何をしているか / なぜ必要か**
- 本実装の I2C0 監視は GPIO0/GPIO1 側の I2C0 を使用する
- `raspi-config` で一般的に有効化される I2C は通常 I2C1 側であり、I2C0 は別途有効化しないと `/dev/i2c-0` が生成されない
- Python wheel の追加だけでは I2C0 デバイスノードは出現しないため、Raspberry Pi OS の boot 設定と service 設定の両方が必要

### 4-4-0. 実行前の前提確認（推奨）

```bash
uname -a
cat /etc/os-release | sed -n '1,8p'
ls -l /boot/firmware/config.txt /boot/config.txt 2>/dev/null
systemctl list-unit-files | grep -E '^smartchecker(\.service|-rpi\.service)?\s'
```

確認ポイント:

- `config.txt` の有効パス（`/boot/firmware/config.txt` か `/boot/config.txt`）を特定できること
- 使用中のサービス名（`smartchecker` / `smartchecker.service` / `smartchecker-rpi.service`）を特定できること

### 4-4-0b. 既存設定のバックアップ（推奨）

```bash
sudo cp -a /boot/firmware/config.txt /boot/firmware/config.txt.bak.$(date +%Y%m%d-%H%M%S) 2>/dev/null || true
sudo cp -a /boot/config.txt /boot/config.txt.bak.$(date +%Y%m%d-%H%M%S) 2>/dev/null || true
sudo cp -a /etc/systemd/system/smartchecker.service.d/override.conf /etc/systemd/system/smartchecker.service.d/override.conf.bak.$(date +%Y%m%d-%H%M%S) 2>/dev/null || true
```

### 4-4-1. `config.txt` を開く

```bash

```

もし上記が無い場合:

```bash
sudo nano /boot/config.txt
```

### 4-4-2. 以下を追加

```txt
dtparam=i2c_vc=on
dtparam=i2c_vc_baudrate=200000
```

補足:

- `i2c_vc` が GPIO0/GPIO1 側の I2C0 に相当する
- `200000` は本実装で要求している 200 kbps に対応する
- GPIO0/GPIO1 は Raspberry Pi では予約用途を含むため、他の HAT EEPROM や専用周辺と競合しない前提で使用する

### 4-4-3. 保存して再起動

```bash
sudo reboot
```

### 4-4-4. 再起動後に I2C0 のデバイスノードを確認

```bash
ls -l /dev/i2c*
```

> **⚠️ Raspberry Pi モデルによってバス番号が異なる**
> 
> | モデル | `dtparam=i2c_vc=on` で生成されるデバイス | `SMARTCHECKER_I2C0_BUS` に設定する値 |
> |--------|----------------------------------------|--------------------------------------|
> | RPi 3 以前 | `/dev/i2c-0` | `0` |
> | **RPi 4 / 5** | **`/dev/i2c-10`** | **`10`** |
> 
> 必ず `ls /dev/i2c*` で生成されたバス番号を確認してから次の手順に進むこと。

```bash
# バス番号を確認してから i2cdetect を実行
# RPi3以前の場合
i2cdetect -y 0

# RPi4/5の場合
i2cdetect -y 10
```

確認ポイント:

- `i2c_vc=on` に対応するデバイスノードが存在すること
- `i2cdetect` で Expander① `0x20`、Expander② `0x22` が見えること

補足:

- `UU` は「ドライバが使用中」の意味で異常ではない
- 何も出ない場合は、まず配線・電源・GND 共通化を確認する

### 4-4-5. systemd override に I2C0 用の環境変数を確認・更新

`override.conf` のデフォルトテンプレートには `SMARTCHECKER_I2C0_BUS` が含まれており、初期値は `0`（RPi 3 以前向け）に設定されている。RPi 4/5 で使用する場合は `10` へ変更すること。

```bash
sudo nano /etc/systemd/system/smartchecker.service.d/override.conf
```

設定内容（RPi モデルに合わせて BUS の値を変更）:

```ini
Enviroment="SMARTCHECKER_I2C0_BUS=0"
Enviroment="SMARTCHECKER_I2C0_EXP1_ADDR=0x20"
Enviroment="SMARTCHECKER_I2C0_EXP2_ADDR=0x22"
```

補足:

- `SMARTCHECKER_I2C0_BUS` 未指定時は bus `1`（I2C1）へフォールバックするため、必ず明示する
- RPi 4/5 で `BUS=0` のままだと `/dev/i2c-0` が存在せず I2C0 監視が動作しない

### 4-4-6. systemd を再読込してサービス再起動

```bash
sudo systemctl daemon-reload
sudo systemctl restart smartchecker
```

別名サービスを使っている環境では以下のどちらかを使用:

```bash
sudo systemctl restart smartchecker.service
sudo systemctl restart smartchecker-rpi.service
```

設定反映確認:

```bash
systemctl show smartchecker --property=Environment 2>/dev/null || true
systemctl show smartchecker.service --property=Environment 2>/dev/null || true
systemctl show smartchecker-rpi.service --property=Environment 2>/dev/null || true
```

確認ポイント:

- 出力に `SMARTCHECKER_I2C0_BUS=0` が含まれること

### 4-4-7. API で I2C0 状態を確認

```bash
curl -sS http://127.0.0.1:8000/api/v1/status | python3 -c '
import sys, json
d = json.load(sys.stdin)
print("i2c0_exp1_raw   =", d.get("i2c0_exp1_raw"))
print("i2c0_exp2_raw   =", d.get("i2c0_exp2_raw"))
print("i2c0_speed_kbps =", d.get("i2c0_speed_kbps"))
print("i2c0_period_us  =", d.get("i2c0_period_us"))
'
```

確認ポイント:

- `i2c0_speed_kbps = 200`
- `i2c0_period_us = 500`
- `i2c0_exp1_raw` と `i2c0_exp2_raw` が取得できること

切り分けの考え方:

- `/dev/i2c-0` が無い: OS 側の I2C0 未有効化
- `/dev/i2c-0` はあるが API 値が取れない: service 側の `SMARTCHECKER_I2C0_BUS` や配線・アドレスを確認
- wheel を追加しても `/dev/i2c-0` は増えない: これは kernel / device-tree 管理のため

### 4-4-8. コピペ一括チェック（現地作業向け）

以下を順に実行すると、I2C0 有効化からアプリ反映まで一気に確認できる。

```bash
set -e

echo "[1] config.txt 候補"
ls -l /boot/firmware/config.txt /boot/config.txt 2>/dev/null || true

echo "[2] i2c_vc 設定確認"
sudo grep -nE 'i2c_vc|i2c_vc_baudrate' /boot/firmware/config.txt /boot/config.txt 2>/dev/null || true

echo "[3] /dev/i2c*"
ls -l /dev/i2c* || true

echo "[4] i2cdetect bus0"
i2cdetect -y 0 || true

echo "[5] override の I2C0 変数確認"
sudo grep -n 'SMARTCHECKER_I2C0' /etc/systemd/system/smartchecker.service.d/override.conf || true

echo "[6] daemon-reload + service restart"
sudo systemctl daemon-reload
sudo systemctl restart smartchecker 2>/dev/null || true
sudo systemctl restart smartchecker.service 2>/dev/null || true
sudo systemctl restart smartchecker-rpi.service 2>/dev/null || true

echo "[7] systemd Environment 反映確認"
systemctl show smartchecker --property=Environment 2>/dev/null || true
systemctl show smartchecker.service --property=Environment 2>/dev/null || true
systemctl show smartchecker-rpi.service --property=Environment 2>/dev/null || true

echo "[8] API status 確認"
curl -sS http://127.0.0.1:8000/api/v1/status | python3 -c '
import sys, json
d = json.load(sys.stdin)
print("i2c0_exp1_raw   =", d.get("i2c0_exp1_raw"))
print("i2c0_exp2_raw   =", d.get("i2c0_exp2_raw"))
print("i2c0_speed_kbps =", d.get("i2c0_speed_kbps"))
print("i2c0_period_us  =", d.get("i2c0_period_us"))
'
```

期待値:

- `/dev/i2c-0` が存在
- `i2cdetect -y 0` で `20` と `22` が見える（または `UU`）
- `Environment` に `SMARTCHECKER_I2C0_BUS=0` が含まれる
- API で `i2c0_speed_kbps=200`、`i2c0_period_us=500`、`i2c0_exp1_raw`/`i2c0_exp2_raw` が取得できる

---

## 5. systemd サービス設定

**何をしているか / なぜ必要か**
- OS起動時の自動起動と、オフラインでも失敗しない起動方式を固定
- 本体ユニットを直接改変せず、drop-inで安全に上書きして保守性を確保

### system 設定内容（詳細）

#### `smartchecker.service`（本体）
- 配置先: `/etc/systemd/system/smartchecker.service`
- 目的: 実行コマンド・作業ディレクトリ・再起動方針を定義

主な項目の意味:
- `WorkingDirectory=/home/yaskawa/smartchecker-speckit`
  - プロジェクトルートを固定。相対パスの誤解決防止。
- `ExecStart=/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/python -m pi.rpi_service.main`
  - どのPython/どのモジュールを起動するかを固定。
- `Restart=on-failure` / `RestartSec=5`
  - 異常終了時の自動復帰。

#### `override.conf`（環境変数）
- 配置先: `/etc/systemd/system/smartchecker.service.d/override.conf`
- 目的: IOExpenderアドレス、SPI関連設定を環境で注入

#### `10-offline.conf`（オフライン強制設定）
- 配置先: `/etc/systemd/system/smartchecker.service.d/10-offline.conf`
- 内容:

```ini
[Service]
ExecStartPre=
```

- 目的: 本体ユニットにある `ExecStartPre`（`setup_andbuild.sh`）を無効化し、
  オフラインでの `pip` / `git pull` 失敗による起動不能を防ぐ

### 5-1. サービス本体を配置

```bash
sudo cp /home/yaskawa/smartchecker-speckit/pi/rpi_service/smartchecker.service /etc/systemd/system/smartchecker.service
```

### 5-2. 環境変数 override を配置

```bash
sudo mkdir -p /etc/systemd/system/smartchecker.service.d
sudo cp /home/yaskawa/smartchecker-speckit/deploy/systemd/smartchecker.service.d/override.conf /etc/systemd/system/smartchecker.service.d/override.conf
```

### 5-3. オフライン運用用に ExecStartPre を無効化

```bash
printf "[Service]\nExecStartPre=\n" | sudo tee /etc/systemd/system/smartchecker.service.d/10-offline.conf
```

### 5-4. 反映・有効化

```bash
sudo systemctl daemon-reload
sudo systemctl enable smartchecker
sudo systemctl restart smartchecker
```

状態確認:

```bash
sudo systemctl status smartchecker --no-pager -l
```

---

## 5-5. GPIO動作確認（RPi 5 のみ）

**何をしているか / なぜ必要か**
- サービス起動前に GPIO が venv から正常に操作できるかを確認
- サービス起動後の `500 Internal Server Error` を事前に防ぐ

```bash
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/python -c "
import RPi.GPIO as GPIO
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)
GPIO.setup(22, GPIO.OUT, initial=GPIO.LOW)
print('setup OK')
GPIO.output(22, GPIO.HIGH)
print('output HIGH OK')
GPIO.output(22, GPIO.LOW)
print('output LOW OK')
GPIO.cleanup()
"
```

期待: `setup OK` → `output HIGH OK` → `output LOW OK` が表示されること。  
エラーが出る場合は後述「よくあるエラー 9-5」を参照。

---

## 6. 動作確認（RPIローカル）

**何をしているか / なぜ必要か**
- プロセス起動確認（`LISTEN`）とAPI応答確認（JSON）を分離して確認
- `mfdo_raw` などの監視値が生きているかを同時に確認

```bash
ss -ltnp | grep :8000 || true
curl -sS http://127.0.0.1:8000/api/v1/status
```

期待:
- `:8000` が LISTEN
- JSON が返る
- `mfdo_raw` が `255/253/254/252` などで変化する
- MFAI / MFAO を使う場合は `spi1.hardware.dac_spi_enabled=true` と `spi1.hardware.adc_spi_enabled=true` であること

---

## 7. 動作確認（PC側）

**何をしているか / なぜ必要か**
- ネットワーク疎通（TCP）とアプリ疎通（HTTP）を確認
- GUI障害の前に通信レイヤ異常を除外できる

```powershell
Test-NetConnection 192.168.11.41 -Port 8000
Invoke-WebRequest -Uri "http://192.168.11.41:8000/api/v1/status" -UseBasicParsing | Select-Object -ExpandProperty Content
```

期待:
- `TcpTestSucceeded : True`
- JSON応答

---

## 8. PC GUI 実行

**何をしているか / なぜ必要か**
- API単体確認後にGUIを起動し、UI反映まで一気通貫で確認

### 8-1. Python実行

```powershell
python launch_pc_gui.py 192.168.11.41 8000
```

### 8-2. exe実行

`launch_pc_gui.exe` を起動（接続先が `192.168.11.41:8000` であること）

---

## 9. よくあるエラーと対処

### 9-1. `ModuleNotFoundError: flask`

原因: venvに依存未導入  
対処: 手順4-2を再実施

### 9-2. `smbus2 not available on this system`

原因: `smbus2` 未導入  
対処: 手順4-2で `smbus2` を導入

### 9-3. `ExecStartPre` で失敗する

原因: オフラインで `setup_andbuild.sh` が走っている  
対処: `10-offline.conf` の `ExecStartPre=` を確認

### 9-4. `set: invalid option name`（`pipefail\r`）

原因: `.sh` が CRLF  
対処:

```bash
sed -i 's/\r$//' /home/yaskawa/smartchecker-speckit/pi/rpi_service/*.sh
```

### 9-5. GPIO 関連エラー（RPi 5）

#### `RuntimeError: Cannot determine SOC peripheral base address`

原因: `RPi.GPIO 0.7.x` は Raspberry Pi 5 非対応  
対処: `rpi-lgpio` に置き換える（手順4-2の追加手順を参照）

#### `AttributeError: module 'lgpio' has no attribute 'SET_PULL_NONE'`

原因: PyPIの `lgpio`（スタブ）がvenvに残っている  
対処:

```bash
VENV_SITE=$(ls -d /home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/lib/python3.*/site-packages)
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/pip uninstall lgpio -y
ln -s /usr/lib/python3/dist-packages/_lgpio.cpython-*-aarch64-linux-gnu.so "$VENV_SITE/"
ln -s /usr/lib/python3/dist-packages/lgpio.py "$VENV_SITE/lgpio.py"
```

#### `RuntimeError: The GPIO channel has not been set up as an OUTPUT`

原因: `_ensure_setup()` が例外を握り潰して `GPIO.output()` を呼んでいた（コード修正済み）  
確認: `power.py` に `_setup_done` フラグと `raise` が含まれていることを確認

```bash
grep -n '_setup_done\|raise' /home/yaskawa/smartchecker-speckit/pi/rpi_service/power.py
```

#### PC GUI の POWER タブで ENABLE 押下時に 500 エラーが出る

原因の切り分け:

```bash
# 1. GPIO単体テスト
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/python -c "
import RPi.GPIO as GPIO; GPIO.setwarnings(False); GPIO.setmode(GPIO.BCM)
GPIO.setup(22, GPIO.OUT, initial=GPIO.LOW); print('OK'); GPIO.cleanup()
"

# 2. サービスログ確認
journalctl -u smartchecker -n 20 --no-pager | grep -E 'power|GPIO|ERROR|500'
```

### 9-6. MFAI / MFAO が動作しない

#### 症状1: GUI で MFAI を設定しても電圧が出ない

確認順:

```bash
ls -l /dev/spidev1.*
curl -sS http://127.0.0.1:8000/api/v1/status
```

確認ポイント:

- `/dev/spidev1.0` と `/dev/spidev1.2` が存在すること
- `spi1.hardware.dac_spi_enabled=true`
- `spi1.hardware.adc_spi_enabled=true`

未設定時の対処:

- 手順 `4-3. SPI1 有効化` を実施する

#### 症状2: MFAO インジケータが未入力でも揺れる

原因:

- ADC 入力が未接続または高インピーダンスでフローティングしている可能性が高い

対処:

- 0V確認時は入力を明示的に GND へ接続して評価する

#### 症状3: MFAO 值が固定または `last_adc_ok=[False, False]`

**必ず停止中のサービスを一度終了してから手順を実施すること。**

ステップ1. 現在の SPI1 ADC 内部状態を確認する：

```bash
curl -s http://localhost:8000/api/v1/status | python3 -c '
import sys,json
d=json.load(sys.stdin); s=d.get("spi1",{}); h=s.get("hardware",{})
print("fmt=", h.get("ad7928_resp_format"), "tags=", h.get("last_adc_tags"),
      "codes=", h.get("last_adc_codes"), "ok=", s.get("last_adc_ok"),
      "err=", s.get("last_error"))
'
```

| 状態 | 原因 | 対処 |
| --- | --- | --- |
| `fmt=b` | SPIモード誤設定（mode=0） | `spi1_gaia.py` の `spi.mode = 1`（CPHA=1）であることを確認する |
| `rx=7/7` / `ok=[F,F]` | 誤ったデバイスをチップセレクトしている | `SMARTCHECKER_SPI1_ADC_DEVICE=2`（spidev1.2）であることを確認 |
| `ok=[T,T]` だが値固定 | ADC チャネルと回路配線が不一致 | `override.conf` の `SMARTCHECKER_SPI1_ADC_CH0/CH1` を変更する |

ステップ2. `override.conf` に SPI1 ADC 設定があることを確認する：

```bash
cat /etc/systemd/system/smartchecker.service.d/override.conf
```

以下の内容が含まれていること：

```ini
Environment="SMARTCHECKER_SPI1_ADC_SPEED_HZ=1000000"
Environment="SMARTCHECKER_SPI1_ADC_CH0=0"
Environment="SMARTCHECKER_SPI1_ADC_CH1=1"
```

なければリポジトリの `override.conf` を再度配置する：

```bash
sudo cp /home/yaskawa/smartchecker-speckit/deploy/systemd/smartchecker.service.d/override.conf \
        /etc/systemd/system/smartchecker.service.d/override.conf
sudo systemctl daemon-reload
sudo systemctl restart smartchecker
```

---

## 10. 再起動後確認（受入テスト）

**何をしているか / なぜ必要か**
- 「今だけ動く」ではなく「再起動後も自動復旧する」ことを保証

```bash
sudo reboot
```

再起動後:

```bash
systemctl is-enabled smartchecker
systemctl is-active smartchecker
curl -sS http://127.0.0.1:8000/api/v1/status
```

PC側:

```powershell
Invoke-WebRequest -Uri "http://192.168.11.41:8000/api/v1/status" -UseBasicParsing | Select-Object -ExpandProperty Content
```

すべてOKなら立ち上げ完了。

追加確認（MFAI / MFAO 使用時）:

```bash
ls -l /dev/spidev1.*
curl -sS http://127.0.0.1:8000/api/v1/status
```

- `/dev/spidev1.0`, `/dev/spidev1.1`, `/dev/spidev1.2` が存在すること
- `spi1` セクションが有効であること

---

## 11. 保守ルール（再発防止）

- オフライン運用中は `10-offline.conf` を維持する
- 依存追加時は必ず PCでwheel化してRPIへ配布
- `.sh` は LF 固定（CRLF禁止）
- 変更後は必ず以下3点を記録
  - `systemctl status smartchecker`
  - `curl /api/v1/status`
  - PC側 `Invoke-WebRequest` 結果

---

## 12. 1ページ版（最短）

RPIで最終的に必要な最短コマンド:

```bash
cd /home/yaskawa/smartchecker-speckit/pi/rpi_service
python3 -m venv .venv
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/pip install --no-index --find-links=/home/yaskawa/rpi_wheels_rpi Flask==3.0.3 requests==2.32.3 smbus2
printf "[Service]\nExecStartPre=\n" | sudo tee /etc/systemd/system/smartchecker.service.d/10-offline.conf
sudo cp /home/yaskawa/smartchecker-speckit/pi/rpi_service/smartchecker.service /etc/systemd/system/smartchecker.service
sudo cp /home/yaskawa/smartchecker-speckit/deploy/systemd/smartchecker.service.d/override.conf /etc/systemd/system/smartchecker.service.d/override.conf
sudo systemctl daemon-reload
sudo systemctl enable smartchecker
sudo systemctl restart smartchecker
curl -sS http://127.0.0.1:8000/api/v1/status
```

これで JSON 応答が返れば、PC通信へ進める。

---

## 13. 手順ごとの目的 早見表

| 手順 | 何をしているか | なぜ必要か |
|---|---|---|
| 1 | PCでwheel作成 | RPIオフラインでも依存導入可能にする |
| 2 | IP/疎通確認 | 配線・IP異常を先に除外する |
| 3 | リポジトリ配置 | 実行パスのズレを防ぐ |
| 4 | venvへ依存導入 | `ModuleNotFoundError` を防ぐ |
| 4-3 | SPI1 を OS で有効化 | MFAI / MFAO 用の `/dev/spidev1.0` と `/dev/spidev1.2` を生成する |
| 4-2追加 | rpi-lgpio導入（RPi 5のみ） | GPIO/PW_EN（物理ピン15）をサービスから操作可能にする |
| 5 | systemd設定固定 | 起動方式を再現可能にする |
| 6 | RPIローカルAPI確認 | サービス起動可否を確定する |
| 7 | PC側HTTP確認 | PC↔RPI通信可否を確定する |
| 8 | GUI確認 | 実運用動作を最終確認する |
| 10 | 再起動試験 | 恒久的に起動できることを保証する |
