# オフライン時の PC / RPI 起動フロー詳細

この文書は、オフライン運用（PC-RPI直結LAN）で、
起動時に **PC側** と **RPI側** が何をしているかを時系列で説明します。

---

## 1. 全体像（先に把握）

1. RPI起動
2. `systemd` が `smartchecker` サービス起動
3. RPI上でAPIサーバ（Flask）が `:8000` で待受
4. PC起動後、GUIがRPIのAPIへ接続
5. PCが状態表示、RPIが制御要求を処理

重要なのは、**RPIのAPI待受が先、PC接続が後** という順序です。

---

## 2. RPI起動時に何が起きるか

### 2-0. SPI1 を使う機能の前提条件

GAIA の MFAI / MFAO を使用する場合、Raspberry Pi OS 側で SPI1 が有効化されている必要があります。

必要条件:

- `dtparam=spi=on`
- `dtoverlay=spi1-3cs`
- `/dev/spidev1.0`, `/dev/spidev1.1`, `/dev/spidev1.2` が存在すること

未設定のままでは、RPI サービスが起動していても MFAI / MFAO は正常動作しません。

### 2-1. OS起動とサービス起動

- Raspberry Pi OS が立ち上がる
- `systemd` が `smartchecker.service` を読み込み
- `ExecStart` で `.venv/bin/python -m pi.rpi_service.main` を実行

### 2-2. アプリ初期化

- Pythonプロセスが起動
- Flaskアプリがルーティングを登録
- I2C/DI/DAC関連モジュール初期化（利用可能なら有効化）

### 2-3. API待受開始

- `0.0.0.0:8000` でHTTP待受開始
- `GET /api/v1/status` に応答可能になる

### 2-4. この段階での確認コマンド

```bash
systemctl is-active smartchecker
ss -ltnp | grep :8000 || true
curl -sS http://127.0.0.1:8000/api/v1/status
ls -l /dev/spidev1.*
```

MFAI / MFAO を使う場合は、`/api/v1/status` の `spi1` セクションと `/dev/spidev1.*` の両方を確認する。

---

## 3. PC起動時に何が起きるか

### 3-1. GUI起動

- `launch_pc_gui.py` または `launch_pc_gui.exe` を起動
- 接続先（IP/Port）を決定

### 3-2. 初回疎通

- PCからRPIへHTTPアクセス（主に `/api/v1/status`）
- 応答が返れば接続成功として画面反映開始

### 3-3. 定常動作

- PC: 状態取得と表示更新
- RPI: 制御API受信時に処理し、状態をJSONで返却

---

## 4. オフラインでの正しい設計意図

オフラインでは以下を守ることで安定します。

- 起動時に `pip` / `git` へ依存しない
- 依存は事前にwheel配布し、venvへ導入済みにする
- `systemd` は drop-in で最小上書きに留める

これにより、ネットワーク有無で起動成否が変わらない運用になります。

---

## 5. 通信不可時の「どこで止まっているか」判定

### ケースA: RPIサービス未起動

症状:

- `systemctl is-active smartchecker` が `inactive/failed`
- `:8000` がLISTENしない

原因候補:

- 依存不足（`flask` など）
- `ExecStartPre` の失敗

### ケースB: RPIは起動しているがPCから不可

症状:

- RPIローカルの `curl` は成功
- PCからのHTTPが失敗

原因候補:

- IP設定不一致
- ケーブル/リンク不良
- PC側接続先IP誤り

### ケースC: 接続はできるが値が更新されない

症状:

- `/status` は返る
- 監視値が固定に見える

原因候補:

- I2C依存（`smbus2`）不足
- IOExpander側の配線・方向設定差異

---

## 6. 起動シーケンスを毎回保証する運用

起動確認は次の順で固定すると、切り分けが早くなります。

1. RPI: `systemctl is-active smartchecker`
2. RPI: `curl http://127.0.0.1:8000/api/v1/status`
3. PC: `Invoke-WebRequest http://192.168.11.41:8000/api/v1/status`
4. PC: GUI起動

この順序を守ると、「サービス問題」と「通信問題」を混同しません。
