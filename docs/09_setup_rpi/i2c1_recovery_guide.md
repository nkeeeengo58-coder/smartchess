# I2C1 電源投入後 MFDI 通信不可の解決方法

本資料は、Raspberry Pi の電源投入直後に MFDI が一時的に取得できず、smartchecker の再起動で復帰する問題の原因と対策を説明する。

## 1. 原因

電源投入直後は I2C バスや IO Expander の準備がまだ安定していない場合がある。旧実装では、この瞬間の初期化失敗結果をシングルトンに保持し続けたため、その後バスが安定しても再試行されず、起動直後の通信エラーが継続していた。

## 2. 修正内容

- pi/rpi_service/di_bank.py
初期化失敗時に None をキャッシュせず、次回アクセス時に再試行するよう修正。
- pi/rpi_service/ioexpander_i2c.py
I2C バスの診断用メソッド reset_bus と is_available をクラスメソッドとして追加。
- pi/rpi_service/main.py
API status に i2c1_health / i2c1_status を追加し、起動時に I2C1 診断を行うよう修正。

## 3. 確認方法

```bash
curl -sS http://127.0.0.1:8000/api/v1/status | python3 -c '
import sys, json
d = json.load(sys.stdin)
print("di_byte      =", hex(d.get("di_byte", 0)))
print("i2c1_health  =", d.get("i2c1_health"))
print("i2c1_status  =", d.get("i2c1_status"))
'
```

期待値:

- i2c1_health が True
- i2c1_status.healthy が True
- di_byte が 0x0 から 0xf の範囲で入力に応じて変化する

## 4. 補足

/dev/i2c-1 が存在しない場合は config.txt に以下を追加する。

```txt
dtparam=i2c_arm=on
dtparam=i2c_arm_baudrate=200000
```

