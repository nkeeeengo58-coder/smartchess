```markdown
# SmartChecker Host ↔ Raspberry Pi API 定義書

- バージョン: v1.0.0  
- 対象: SmartChecker Host アプリ（PC, tkinter） ⇔ SmartChecker サーバ（Raspberry Pi 5）  
- 目的: DI 出力、3相 DAC 正弦波出力、トレース取得、インバータ状態取得などを PC から一元制御する。

---

## 0. 物理構成とトランスポート

### 0.1 物理トポロジ

```text
+-----------------------+        ローカル有線LAN         +------------------------+
| Host PC (Windows等)   | <----------------------------> | Raspberry Pi 5         |
| - SmartChecker Host   |   (RJ45 イーサネット, TCP/IP)  | - SmartChecker server  |
+-----------------------+                                +------------------------+
                                                                  ||
                                                                  || RS-485 (MEMOBUS/Modbus RTU) ※任意
                                                                  \/
                                                           +----------------+
                                                           | Inverter (VF) |
                                                           +----------------+
```

* PC と Raspberry Pi 5 は **RJ45 有線LAN** によるローカル TCP/IP で接続される。
* インターネット接続は前提とせず、**スタンドアロンなローカルネットワーク**での動作を想定する。

### 0.2 接続パターン

* パターン A: 小型ルータ／スイッチ経由

  * 例: ルータ/スイッチに PC と RPi5 を接続
  * ルータはインターネット未接続でも良い（DHCP で IP を配るだけでも良い）

* パターン B: PC ↔ RPi5 のイーサネット直結

  * 両者に固定 IP を設定（例）

    | 機器   | IPアドレス       | マスク           |
    | ---- | ------------ | ------------- |
    | PC   | 192.168.50.1 | 255.255.255.0 |
    | RPi5 | 192.168.50.2 | 255.255.255.0 |

* Raspberry Pi 5 の USB Type-C ポートは **電源専用（5V/5A AC アダプタ）** として利用し、
  PC とのデータ通信には使用しない。

### 0.3 アプリケーションプロトコル

* Host ↔ RPi5:

  * プロトコル: **HTTP/1.1 (REST, JSON)** + **WebSocket**
  * デフォルトポート: `8000`
  * ベースURL（例）: `http://192.168.50.2:8000/api/v1`
* RPi5 ↔ インバータ（任意）:

  * 物理: RS-485
  * プロトコル: MEMOBUS/Modbus RTU
  * 詳細は別文書（`docs/inverter_modbus.md`）にて定義

---

## 1. 共通仕様

### 1.1 HTTP 共通事項

* ベースURL: `http://<rpi-ip>:8000/api/v1`
* リクエスト/レスポンスボディ:

  * `Content-Type: application/json; charset=utf-8`
* 文字コード: UTF-8
* JSON フィールド名:

  * `snake_case` を基本とする（例: `cur_freq`, `acc_time`）。

### 1.2 HTTP ステータスコード

* `2xx`: 正常

  * `200 OK` … 取得系
  * `201 Created` … リソース新規作成
  * `204 No Content` … ボディなしの成功
* `4xx`: クライアントエラー

  * `400 Bad Request` … JSON 不正、バリデーションエラー
  * `404 Not Found` … エンドポイント/リソースなし
  * `409 Conflict` … 状態衝突（例: 既に capture 実行中）
* `5xx`: サーバエラー

  * `500 Internal Server Error` … 予期しない例外

### 1.3 共通レスポンスフォーマット

#### 成功レスポンス（例）

```json
{
  "ok": true,
  "data": { ... 任意 ... }
}
```

#### エラーレスポンス

```json
{
  "ok": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "freq_hz must be between 0.0 and 60.0",
    "details": {
      "field": "freq_hz",
      "min": 0.0,
      "max": 60.0
    }
  }
}
```

* `error.code` は英大文字+アンダースコアとする:

  * 例: `VALIDATION_ERROR`, `RESOURCE_BUSY`, `NOT_IMPLEMENTED`, `IO_ERROR`, `INTERNAL_ERROR`

### 1.4 単位と範囲（論理値）

* 周波数: `freq_hz` … [Hz], `float`, 範囲 `0.0 ≤ f ≤ 60.0`（v1 想定）
* 加減速時間: `acc_s` … [s], `float`, 範囲 `0.0 ≤ t ≤ 600.0`
* 電圧:

  * `vmax_v`, `vf_vbase`, `vf_vboost` … [V], `float`, 範囲 `0.0 ≤ V ≤ 200.0`
* DI 出力: `di_byte` … `0..15`（下位4bit有効）

  * bit0 = CH1 → I/O12（MFDI0）
  * bit1 = CH2 → I/O13（MFDI1）
  * bit2 = CH3 → I/O14（MFDI2）
  * bit3 = CH4 → I/O15（MFDI3）
  * bit4〜bit7 は予約（入力しても無視）

### 1.5 DAC ステータスオブジェクト

```json
{
  "cur_freq": 30.0,          // 現在出力周波数[Hz]
  "target_freq": 60.0,       // ランプ目標周波数[Hz]
  "cmd_freq": 60.0,          // ユーザ指令周波数[Hz]
  "acc_time": 5.0,           // 加減速時間[s]
  "vf_enable": true,         // V/f 制御有効フラグ
  "vf_fbase": 60.0,          // V/f 基準周波数[Hz]
  "vf_vbase": 200.0,         // V/f 基準電圧[V]
  "vf_vboost": 0.0,          // V/f Vboost[V]
  "vmax_applied": 180.0,     // 現在 LUT に適用されている Vmax[V]
  "output_enabled": true     // DAC 出力が有効かどうか
}
```

### 1.6 インバータステータスオブジェクト（任意）

RS-485 で実機インバータと接続している場合のみ有効。

```json
{
  "connected": true,
  "run_state": "RUN",      // "RUN" | "STOP" | "FAULT" | "UNKNOWN"
  "output_freq_hz": 29.5,
  "output_current_a": 3.2,
  "status_word": 1234,
  "alarm_code": 0
}
```

---

## 2. HTTP API 詳細

### 2.1 ヘルスチェック & システム情報

#### 2.1.1 ヘルスチェック

* `GET /api/v1/health`

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "status": "healthy",
    "version": "1.0.0",
    "uptime_s": 1234.5
  }
}
```

#### 2.1.2 システム情報

* `GET /api/v1/system/info`

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "hostname": "smartchecker-rpi5",
    "ip_address": "192.168.50.2",
    "model": "Raspberry Pi 5",
    "fs_hz": 20000,            // キャリア周波数[Hz]（例）
    "capture_hz": 1000,        // トレースサンプリング周波数[Hz]
    "lut_size": 1024           // 正弦波 LUT サイズ
  }
}
```

---

### 2.2 DI（デジタル出力）制御

> 現行実装では、DI 制御対象は CH1～CH4 のみ（I/O12～I/O15）です。

#### 2.2.1 DI 現在状態取得

* `GET /api/v1/di`

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "di_byte": 13,         // 現在 DO に出力されている値
    "pending_di_byte": 13  // GUI から設定済みだが未反映の pending 値
  }
}
```

#### 2.2.2 DI pending 状態設定（Host GUI のチェックボックス変更時）

* `PUT /api/v1/di/pending`

**リクエスト**

```json
{
  "di_byte": 13
}
```

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "pending_di_byte": 13
  }
}

※ `di_byte=13` は 2進数 `1101` で、CH1/CH3/CH4 が ON を意味する。
```

#### 2.2.3 DI START（pending → actual へ反映）

* `POST /api/v1/di/start`

**リクエスト**

```json
{
  "di_byte": 13   // 任意。指定があれば pending を上書きしてから反映（下位4bitのみ有効）
}
```

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "di_byte": 13
  }
}
```

#### 2.2.4 DI STOP（全 OFF）

* `POST /api/v1/di/stop`

**リクエスト**

```json
{}
```

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "di_byte": 0
  }
}
```

#### 2.2.5 LUNA DI Signals 反映（BTA/MCA/VACON*/SC*/FU*）

* `POST /api/v1/di/luna/apply`

**リクエスト**

```json
{
  "luna_byte": 31
}
```

* ビット割り当て（下位 5bit 有効）

  * bit0 = BTA  -> I/O0
  * bit1 = MCA  -> I/O1
  * bit2 = VACON* -> I/O2
  * bit3 = SC*  -> I/O3
  * bit4 = FU*  -> I/O4

**レスポンス 200**

```json
{
  "result": "ok"
}
```

**補足**

* `GET /api/v1/status` では `luna_di_byte` として現在の LUNA DI 出力状態（bit0..bit4）を取得できる。

#### 2.2.6 MFAI 設定（SPI1 DAC②: GAIA -> TB）

* `POST /api/v1/io/ao`

**リクエスト**

```json
{
  "channel": "ao1",
  "mode": "-10-10V",
  "value": 1.2
}
```

* `channel` は `ao1` または `ao2`。
* `value` は `-10.0V` から `+10.0V` の範囲で受け付ける。
* `mode` は互換性のため受け取るが、現行実装では電圧レンジ `-10.0V..+10.0V` で処理する。

**チャネル対応**

* `ao1` -> SPI1 DAC② VOUT0 (MFAI0)
* `ao2` -> SPI1 DAC② VOUT1 (MFAI1)

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "ao1": 1.2,
    "spi1": {
      "running": true,
      "dac_spi_enabled": true,
      "adc_spi_enabled": true,
      "speed_hz": 10000000,
      "period_us": 500,
      "last_dac_ok": [true, true],
      "span_ok": [true, true],
      "last_dac_codes": [32768, 32768],
      "last_error": ""
    }
  },
  "warning": "spi1_dac_not_enabled"
}
```

* `warning` は任意項目。SPI1ループ停止やDAC未初期化など、設定値は受理したが出力未保証の状態を示す。
* 例: `spi1_dac_device_missing:/dev/spidev1.0` は Raspberry Pi OS 上で SPI1 CE0 デバイスノードが生成されていないことを示す。
* 例: `spi1_adc_device_missing:/dev/spidev1.2` は Raspberry Pi OS 上で SPI1 CE2 デバイスノードが生成されていないことを示す。
* `span_ok` は DAC フルスパン確認結果 [ch0, ch1]。DAC 書込み後の自己確認ステータス。
* `last_dac_codes` は直前 DAC 書込みロールコード [ch0, ch1]（0..65535）。

**エラー 400（例）**

```json
{
  "ok": false,
  "error": {
    "code": "BAD_CHANNEL",
    "message": "Unsupported channel ao3"
  }
}
```

#### 2.2.7 ステータス（SPI1 MFAO モニタ）

* `GET /api/v1/status`

`spi1` フィールドに SPI1 ループのステータスが含まれる。`ao1`/`ao2` は MFAO モニタ値（フィルタ後）として最上位に展開される。

**レスポンス 200（`spi1` フィールド抜粋）**

```json
{
  "ao1": 2.5,
  "ao2": 2.4,
  "spi1": {
    "running": true,
    "speed_hz": 10000000,
    "period_us": 500,
    "mfao": [2.5, 2.4],
    "mfao_raw": [2.51, 2.39],
    "last_dac_ok": [true, true],
    "last_adc_ok": [true, true],
    "span_ok": [true, true],
    "last_dac_codes": [32768, 32768],
    "last_error": "",
    "hardware": {
      "bus": 1,
      "dac_device": 0,
      "adc_device": 2,
      "dac_dev_path": "/dev/spidev1.0",
      "adc_dev_path": "/dev/spidev1.2",
      "dac_dev_exists": true,
      "adc_dev_exists": true,
      "dac_spi_enabled": true,
      "adc_spi_enabled": true,
      "adc_model": "ad7928",
      "adc_speed_hz": 1000000,
      "adc_channels": [0, 1],
      "adc_filter_ms": 100.0,
      "ad7928_resp_format": "a",
      "last_adc_codes": [2046, 1964],
      "last_adc_tags": [0, 1],
      "last_adc_rx": [[0, 30], [16, 236]]
    }
  }
}
```

**フィールド説明**

* `ao1` は `spi1.mfao[0]` と同値。MFAO1 インジケータ用フィルタ済み ADC 電圧 [V]。
* `ao2` は `spi1.mfao[1]` と同値。MFAO2 インジケータ用フィルタ済み ADC 電圧 [V]。
* `spi1.mfao_raw` はフィルタ適用前の生 ADC 電圧 [V]。
* `spi1.last_adc_ok` は直前 ADC 読取り結果 [ch0, ch1]。`false` の場合はチャネルタグ不一致（CS 誤配線や SPI モード誤設定の疑い）。
* `spi1.hardware.adc_model` は SPI1 ADC 読み出しモデル（`ad7928` / `mcp3202`）。既定は `ad7928`。
* `spi1.hardware.adc_speed_hz` は ADC デバイスのクロック周波数 [Hz]（`SMARTCHECKER_SPI1_ADC_SPEED_HZ` 環境変数で変更可。既定 1000000）。
* `spi1.hardware.adc_channels` は MFAO1/MFAO2 に対応する AD7928 物理チャネル番号 [ch0, ch1]（`SMARTCHECKER_SPI1_ADC_CH0/CH1` 環境変数で変更可）。
* `spi1.hardware.ad7928_resp_format` は AD7928 受信データフォーマット自動判定結果。`"a"` = 正常（データシート通り）、`"b"` = 1bit シフト検出（SPI モード誤設定または配線不良の兆候）。
* `spi1.hardware.last_adc_codes` は直前 ADC 読取り生コード [ch0, ch1]（0..4095）。入力電圧変化で変わること。
* `spi1.hardware.last_adc_tags` は受信フレームのチャネルタグ [ch0, ch1]。`[0, 1]` が正常。
* `spi1.hardware.last_adc_rx` は直前 ADC 受信生バイト列 [[b0, b1], [b0, b1]]。診断用ローレベル情報。
* API の `ao1` / `ao2` は ADC ドメインの生電圧 0.0V～5.0V を返す。
* PC GUI では `display_v = raw_v * 4 - 10` で -10.0V～+10.0V に換算して表示する（raw 0.0V -> -10.0V、raw 2.5V -> 0.0V、raw 5.0V -> +10.0V）。

---

### 2.3 DAC 制御（Run/Stop, V/f, Vmax）

#### 2.3.1 現在 DAC ステータス取得

* `GET /api/v1/dac/status`

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "dac": {
      "cur_freq": 30.0,
      "target_freq": 60.0,
      "cmd_freq": 60.0,
      "acc_time": 5.0,
      "vf_enable": true,
      "vf_fbase": 60.0,
      "vf_vbase": 200.0,
      "vf_vboost": 0.0,
      "vmax_applied": 180.0,
      "output_enabled": true
    }
  }
}
```

#### 2.3.2 指令周波数・加減速パラメータ更新

* `PUT /api/v1/dac/command`

**リクエスト**

```json
{
  "freq_hz": 50.0,
  "acc_s": 3.0
}
```

* バリデーション:

  * `0.0 ≤ freq_hz ≤ 60.0`
  * `0.0 ≤ acc_s ≤ 600.0`

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "cmd_freq": 50.0,
    "acc_time": 3.0
  }
}
```

#### 2.3.3 DAC RUN（ランプアップ開始 + 出力有効）

* `POST /api/v1/dac/run`

**リクエスト**

```json
{
  "freq_hz": 50.0,
  "acc_s": 3.0
}
```

* `freq_hz`, `acc_s` を省略した場合、直近の設定値が使用される。

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "state": "RUNNING",
    "target_freq": 50.0
  }
}
```

#### 2.3.4 DAC STOP（ランプダウン → 0Hz → 出力 OFF）

* `POST /api/v1/dac/stop`

**リクエスト**

```json
{
  "acc_s": 3.0   // 省略時は前回 acc_s を使用。0.0 の場合は即時停止。
}
```

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "state": "STOPPED"
  }
}
```

#### 2.3.5 V/f パラメータ設定

* `PUT /api/v1/dac/vf`

**リクエスト**

```json
{
  "enable": true,
  "fbase": 60.0,
  "vbase": 200.0,
  "vboost": 0.0
}
```

* バリデーション:

  * `1.0 ≤ fbase ≤ 1000.0`
  * `0.0 ≤ vbase ≤ 200.0`
  * `0.0 ≤ vboost ≤ vbase`

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "vf_enable": true,
    "vf_fbase": 60.0,
    "vf_vbase": 200.0,
    "vf_vboost": 0.0
  }
}
```

#### 2.3.6 固定 Vmax 設定（V/f 無効モード用）

* `PUT /api/v1/dac/vmax-fixed`

**リクエスト**

```json
{
  "vmax_v": 150.0
}
```

* バリデーション:

  * `0.0 ≤ vmax_v ≤ 200.0`

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "vmax_applied": 150.0,
    "vf_enable": false
  }
}
```

* この API 呼び出し時、内部的に `vf_enable = false` として V/f モードを無効化する実装を想定。

---

### 2.4 トレース取得（Capture）

#### 2.4.1 取得開始

* `POST /api/v1/capture/start`

**リクエスト**

```json
{
  "sample_rate_hz": 1000.0,      // 任意。省略時は設定値 CAPTURE_HZ を使用
  "max_duration_s": 10.0         // 任意。省略時は内部デフォルト（例: 10s）
}
```

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "capture_id": "cap-20251124-001",
    "sample_rate_hz": 1000.0
  }
}
```

* 既に capture 実行中の場合:

  * `409 Conflict` + `error.code = "CAPTURE_ALREADY_RUNNING"`

#### 2.4.2 取得停止 + データ取得

* `POST /api/v1/capture/stop`

**リクエスト**

```json
{
  "capture_id": "cap-20251124-001",
  "return_data": true,          // true: JSON でデータ返却
  "save_csv": true              // true: CSV ファイル保存も行う
}
```

**レスポンス 200（JSON データ返却の場合）**

```json
{
  "ok": true,
  "data": {
    "capture_id": "cap-20251124-001",
    "sample_rate_hz": 1000.0,
    "columns": [
      "elapsed_us",
      "di_byte",
      "dacA_code",
      "dacB_code",
      "dacW_code"
    ],
    "rows": [
      [102,  0,   1000, 2000, 1800],
      [1202, 1,   1200, 1900, 1700]
    ]
  }
}
```

**レスポンス 200（CSV 保存のみを行う場合）**

```json
{
  "ok": true,
  "data": {
    "capture_id": "cap-20251124-001",
    "sample_rate_hz": 1000.0,
    "csv_path": "/home/pi/SmartChecker/tracedata/SmartChecker_20251124_123456.csv",
    "download_url": "/downloads/SmartChecker_20251124_123456.csv"
  }
}
```

#### 2.4.3 最新キャプチャ情報の取得（任意）

* `GET /api/v1/capture/last`

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "capture_id": "cap-20251124-001",
    "sample_rate_hz": 1000.0,
    "csv_path": "/home/pi/SmartChecker/tracedata/SmartChecker_20251124_123456.csv",
    "rows": 1024
  }
}
```

---

### 2.5 インバータステータス（任意）

RS-485 でインバータと接続している場合のみ有効。

* `GET /api/v1/inverter/status`

**レスポンス 200**

```json
{
  "ok": true,
  "data": {
    "connected": true,
    "run_state": "RUN",
    "output_freq_hz": 29.5,
    "output_current_a": 3.2,
    "status_word": 1234,
    "alarm_code": 0,
    "last_update_ms_ago": 85
  }
}
```

* 未接続・通信エラー等の場合:

  * `connected: false`
  * 数値項目は `null` または 0 とする実装を想定。

---

## 3. WebSocket API

### 3.1 エンドポイント

* URL: `ws://<rpi-ip>:8000/ws/v1`
* プロトコル:

  * テキストフレームに JSON メッセージ
* 共通フィールド:

  * `type`: イベント種別
  * `timestamp`: ISO8601 UTC 文字列
    例: `"2025-11-24T12:34:56.789Z"`

### 3.2 イベント一覧

| type               | 説明                             |
| ------------------ | ------------------------------ |
| `status.update`    | 100〜500ms ごとの DAC/DI/インバータ状態通知 |
| `capture.complete` | capture 終了時の完了通知               |
| `error`            | サーバ側のエラー通知（任意）                 |

### 3.3 status.update フォーマット

```json
{
  "type": "status.update",
  "timestamp": "2025-11-24T12:34:56.789Z",
  "di_byte": 13,
  "luna_di_byte": 17,
  "dac": {
    "cur_freq": 30.0,
    "target_freq": 60.0,
    "cmd_freq": 60.0,
    "acc_time": 5.0,
    "vf_enable": true,
    "vf_fbase": 60.0,
    "vf_vbase": 200.0,
    "vf_vboost": 0.0,
    "vmax_applied": 180.0,
    "output_enabled": true
  },
  "inverter": {
    "connected": true,
    "run_state": "RUN",
    "output_freq_hz": 29.5,
    "output_current_a": 3.2,
    "status_word": 1234,
    "alarm_code": 0
  }
}
```

* インバータ未接続の場合:

  * `inverter` フィールドは省略、または `null`。

### 3.4 capture.complete フォーマット

```json
{
  "type": "capture.complete",
  "timestamp": "2025-11-24T12:35:10.000Z",
  "capture_id": "cap-20251124-001",
  "rows": 1024,
  "csv_path": "/home/pi/SmartChecker/tracedata/SmartChecker_20251124_123456.csv",
  "download_url": "/downloads/SmartChecker_20251124_123456.csv"
}
```

### 3.5 error フォーマット（任意）

```json
{
  "type": "error",
  "timestamp": "2025-11-24T12:35:11.000Z",
  "error": {
    "code": "CAPTURE_BUFFER_OVERFLOW",
    "message": "Capture buffer overflowed. Data may be truncated."
  }
}
```

---

## 4. バージョニングと互換性ポリシー

* ベースパス `/api/v1` によりメジャーバージョンを表現する。
* minor 変更（エンドポイント追加 / フィールド追加）は後方互換を維持する:

  * 既存フィールドの意味・型は変更しない。
  * 新しいフィールドは省略可能として追加する。
* 互換性を壊す変更（フィールド削除/名称変更/型変更）は `/api/v2` として別バージョンの API を定義する。

---

## 5. セキュリティと運用

* 全ての通信はローカル有線LAN 上の TCP/IP のみを対象とし、インターネット公開を想定しない。
* v1 では認証・暗号化は行わない（閉じた実験環境での利用を前提）。
  必要に応じて将来バージョンでトークン認証や TLS を追加する。
* OS ファイアウォール（iptables 等）により、外部インターフェースからのポート 8000 へのアクセスを制限することを推奨。
* Host アプリは「接続先 IP アドレス」を設定可能とし、異なるローカル環境でも同一 API で動作できるようにする。

---

以上を `docs/api.md` としてコミットすることで、

* 「PC とラズパイ5は RJ45 有線LANでローカル TCP/IP 通信」
* 「Host ↔ RPi の正式な API スキーマ（JSON ペイロード、HTTP ステータス、WebSocket イベント一覧）」

という条件を満たす **完全版 API 定義** となる。

```
::contentReference[oaicite:0]{index=0}
```
