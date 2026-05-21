# RPi シリアル接続チェックリスト

作成日: 2025-12-29

目的:
- Raspberry Pi 上で Inverter 等のデバイスとシリアル接続（USB-Serial / UART / RS485）を確実に確立するための手順と検証方法を示す。

対象読者: RPi のセットアップ担当、組込みソフト開発者、テスト担当。

前提:
- Raspberry Pi OS (Debian 系)
- Python 3.8+ が利用可能

ハードウェア確認
- 接続方式を確認する: 直接 UART (GPIO TX/RX)、USB→Serial アダプタ、または RS485 トランシーバ。
- 電源と GND は正しく接続されているか。

OS 側の準備
1. 必要なパッケージをインストール

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip python3-dev build-essential libffi-dev libssl-dev
# GUI/Tk が要る場合: python3-tk
```

2. シリアルポート権限
- シリアルデバイスのグループは通常 `dialout`。実行ユーザを追加:

```bash
sudo usermod -a -G dialout $USER
# 変更を反映するには再ログインが必要
```

3. デバイス確認
- USB-Serial を接続したら dmesg を確認:

```bash
dmesg | tail -n 20
ls -l /dev/ttyUSB* /dev/ttyACM* /dev/serial/by-id
```

代表的デバイス名:
- /dev/ttyUSB0, /dev/ttyACM0, /dev/serial/by-id/usb-... など。

udev ルール（任意）
- 特定のデバイス名で固定したい場合（例: USB ID に基づく固定名）:

```text
# /etc/udev/rules.d/99-smartchecker-serial.rules
SUBSYSTEM=="tty", ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6001", SYMLINK+="smartchecker-inverter", MODE:="0660", GROUP:="dialout"
```

シリアル設定（プロトコルパラメータ）
- 典型値: 9600, 19200, 38400, 57600, 115200（ボーレート）
- データビット: 8
- パリティ: None (N)
- ストップビット: 1  → いわゆる 8N1
- モード（RS485/RS232）：ハードウェアに依存

簡易テスト (loopback)
1) 物理的なループバックを作る（TX と RX を短絡）または USB-シリアルアダプタで対応。
2) Python で短いテスト:

```python
import serial
ser = serial.Serial('/dev/ttyUSB0', 9600, timeout=1)
ser.write(b'hello')
print(ser.read(10))
ser.close()
```

期待結果: ループバックなら `b'hello'` が返る。

実装向けテストスクリプト（Inverter 側が応答する場合）
```python
import serial, time

def test_inverter(dev='/dev/ttyUSB0', baud=9600):
    s = serial.Serial(dev, baud, timeout=1)
    # ここで Inverter のプロトコルに従ったコマンドを送る
    # 例: モジュール依存のバイナリ or ASCII コマンド
    s.write(b'PING\r\n')
    time.sleep(0.1)
    r = s.read(256)
    s.close()
    return r

print(test_inverter())
```

Modbus-RTU を使う場合
- `pymodbus` を使うと実装が楽です。例:

```python
from pymodbus.client.sync import ModbusSerialClient as ModbusClient
client = ModbusClient(method='rtu', port='/dev/ttyUSB0', baudrate=9600, timeout=1)
client.connect()
rr = client.read_holding_registers(0, 4, unit=1)
client.close()
print(rr.registers)
```

RPi ソフト側の注意点
- 実行ユーザが `dialout` グループに入っていることを確認。
- systemd で実行する場合は `User=` 指定されたユーザが正しいグループに入っていること。
- 並列アクセス: 他プロセスが同じデバイスを開いていると競合するので排他制御（ファイルロックやプロセス監視）を検討。

トラブルシュート
- /dev にデバイスが見えない: USB ケーブル、電源、dmesg を確認。
- Permission denied: 実行ユーザが dialout グループに入っているか `ls -l /dev/ttyUSB0` を確認。
- 期待する応答がない: ボーレート・パリティ・データ長の設定ミスマッチ。正しい設定をハードウェア仕様から再確認。
- 断続的なノイズや CRC エラー: シールド、グラウンド、ケーブル長、RS485 の終端抵抗などハード要因を検討。

ログ／監査
- RPi ソフトはシリアル通信の重要なイベントをログに残す（Open/Close/Write/Read/Timeout/CRC Error）。corr_id をログに含めてトレース可能にする。

まとめ: 最小チェックフロー
1) ケーブルと電源を確認
2) `dmesg` でデバイスを確認
3) 実行ユーザを `dialout` に入れる
4) ループバックで write/read テスト
5) モジュールの実プロトコル (Modbus 等) で ping/読み出しを試す
