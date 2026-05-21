# IO Expander 仕様まとめ（Raspberry Pi 接続）

本資料は **i-Checker / SmartChecker** において使用される **I/O Expander** に関し、
Raspberry Pi との接続、ピン割り当て、入出力機能、通信方式を **実装・レビュー向け**に整理したものである。

---

## 1. 全体構成概要

```mermaid
flowchart TB
    RPi[Raspberry Pi]

    I2C0[I2C0]
    I2C1[I2C1]

    EXP1[IO Expander #1\n(PWM 出力)]
    EXP2[IO Expander #2\n(DO 入出力)]
    EXP3[IO Expander #3\n(DI 入力)]

    RPi -->|I2C0| EXP1
    RPi -->|I2C0| EXP2
    RPi -->|I2C1| EXP3
```

---

## 2. Raspberry Pi 側インタフェース

### 2.1 使用バス一覧

| バス   | 用途          | 接続先                |
| ---- | ----------- | ------------------ |
| I2C0 | PWM / DO 制御 | IO Expander #1, #2 |
| I2C1 | DI 取得       | IO Expander #3     |

---

### 2.2 Raspberry Pi ピン割り当て（IO Expander 関連）

| GPIO  | Pin# | 信号名       | I/O | 用途                  |
| ----- | ---- | --------- | --- | ------------------- |
| GPIO0 | 27   | SDA0      | BI  | I2C0 Data           |
| GPIO1 | 28   | SCL0      | Out | I2C0 Clock          |
| GPIO2 | 3    | SDA1      | BI  | I2C1 Data           |
| GPIO3 | 5    | SCL1      | Out | I2C1 Clock          |
| GPIO5 | 29   | IO_INT00* | In  | IO Expander #1 割り込み |
| GPIO6 | 31   | IO_INT01* | In  | IO Expander #2 割り込み |
| GPIO7 | 26   | IO_INT10* | In  | IO Expander #3 割り込み |

---

## 3. 通信方式仕様（I2C）

### 3.1 IO Expander remindingアドレスマップ

| IO Expander    | 接続バス | I2Cアドレス（7bit） | 用途                    | 備考                  |
| -------------- | ---- | ------------- | --------------------- | ------------------- |
| IO Expander #1 | I2C0 | 0x20          | PWM 出力                | LUNA 向け PWM / 拡張PWM |
| IO Expander #2 | I2C0 | 0x22          | Digital Output / MFDO | GAIA / LUNA / TB    |
| IO Expander #3 | I2C1 | 0x23          | Digital Input / MFDI  | GAIA / LUNA / TB    |

> ※ アドレスは A0–A2 = 0 想定。基板実装により変更される場合は本表を更新すること。

実装同期メモ（2026-04 I2C0 監視）
- Raspberry Pi Header は SDA0=Pin27, SCL0=Pin28, IO_INT00*=Pin29, IO_INT01*=Pin31。
- I2C0 監視値は `/api/v1/status` の `i2c0_exp1_raw` / `i2c0_exp2_raw` に公開する。
- I2C0 の設計値は 200kbps、更新周期は 500us。

---

## 3. 通信方式仕様（I2C）

| 項目        | I2C0 / I2C1 共通仕様           |
| --------- | -------------------------- |
| 通信方式      | I2C (Master: Raspberry Pi) |
| クロック      | 200 kbps                   |
| データ周期     | 500 µs                     |
| 割り込み      | GPIO 経由で Low Active        |
| エラーハンドリング | ACK/NACK 監視、再送制御（SW対応）     |

---

## 4. IO Expander #1（PWM 出力）

### 4.1 役割

* LUNA 基板向け **PWM 信号出力**
* 拡張 PWM 出力にも対応

### 4.2 入出力仕様

| I/O     | 信号名     | 内容     | 論理           |
| ------- | ------- | ------ | ------------ |
| I/O0    | PWM0    | PU*（U相P側 PWM） | ON:0 / OFF:1 |
| I/O1    | PWM1    | NU*（U相N側 PWM） | ON:0 / OFF:1 |
| I/O2    | PWM2    | PV*（V相P側 PWM） | ON:0 / OFF:1 |
| I/O3    | PWM3    | NV*（V相N側 PWM） | ON:0 / OFF:1 |
| I/O4    | PWM4    | PW*（W相P側 PWM） | ON:0 / OFF:1 |
| I/O5    | PWM5    | NW*（W相N側 PWM） | ON:0 / OFF:1 |
| I/O6-7  | ―       | 未使用              | ―            |
| I/O8    | PWM6    | PU2*（拡張U相P側）  | ON:0 / OFF:1 |
| I/O9    | PWM7    | NU2*（拡張U相N側）  | ON:0 / OFF:1 |
| I/O10   | PWM8    | PV2*（拡張V相P側）  | ON:0 / OFF:1 |
| I/O11   | PWM9    | NV2*（拡張V相N側）  | ON:0 / OFF:1 |
| I/O12   | PWM10   | PW2*（拡張W相P側）  | ON:0 / OFF:1 |
| I/O13   | PWM11   | NW2*（拡張W相N側）  | ON:0 / OFF:1 |

---

## 5. IO Expander #2（Digital Output / MFDO）

### 5.1 役割

* GAIA / LUNA / TB 基板向け **Digital Output** 管理

### 5.2 入出力仕様

| I/O   | 信号名   | 対象          | 論理           |
| ----- | ----- | ----------- | ------------ |
| I/O0  | DO_L0 | LUNA BTON*  | ON:0 / OFF:1 |
| I/O1  | DO_L1 | LUNA MCON*  | ON:0 / OFF:1 |
| I/O8  | DO_G0 | GAIA FANON* | ON:0 / OFF:1 |
| I/O9  | DO_G1 | GAIA FANSP  | ON:1 / OFF:0 |
| I/O11 | MFDO0 | TB PC1⇔C1   | ON:0 / OFF:1 |
| I/O12 | MFDO1 | TB PC2⇔C2   | ON:0 / OFF:1 |
| I/O13 | MFDO2 | TB MA⇔MC    | ON:0 / OFF:1 |
| I/O14 | MFDO3 | TB MB⇔MC    | ON:1 / OFF:0 |
| I/O15 | MFDO4 | TB M1⇔M2    | ON:0 / OFF:1 |

---

## 6. IO Expander #3（Digital Input / MFDI）

### 6.1 役割

* GAIA / LUNA / TB 基板の **Digital Input 取得**

### 6.2 入出力仕様

| I/O   | 信号名   | 対象           | 論理           |
| ----- | ----- | ------------ | ------------ |
| I/O0  | DI_L0 | LUNA BTA     | ON:1 / OFF:0 |
| I/O1  | DI_L1 | LUNA MCA     | ON:1 / OFF:0 |
| I/O2  | DI_L2 | LUNA VACON*  | ON:0 / OFF:1 |
| I/O3  | DI_L3 | LUNA SC*     | ON:0 / OFF:1 |
| I/O4  | DI_L4 | LUNA FU*     | ON:0 / OFF:1 |
| I/O8  | DI_G0 | GAIA CUV*    | ON:0 / OFF:1 |
| I/O9  | DI_G1 | GAIA PUV*    | ON:0 / OFF:1 |
| I/O10 | DI_G2 | GAIA FANFLT* | ON:0 / OFF:1 |
| I/O12 | MFDI0 | TB S1⇔SC     | ON:1 / OFF:0 |
| I/O13 | MFDI1 | TB S2⇔SC     | ON:1 / OFF:0 |
| I/O14 | MFDI2 | TB S3⇔SC     | ON:1 / OFF:0 |
| I/O15 | MFDI3 | TB S4⇔SC     | ON:1 / OFF:0 |

### 6.3 実装同期メモ（PC GUI MFDI Controls）

現行実装では、PC GUI の MFDI Controls は **CH1～CH4 のみ**を操作対象とする。

| GUI CH | 論理ビット（`di_byte`） | 物理 I/O | 備考 |
| --- | --- | --- | --- |
| CH1 | bit0 | I/O12 | MFDI0 |
| CH2 | bit1 | I/O13 | MFDI1 |
| CH3 | bit2 | I/O14 | MFDI2 |
| CH4 | bit3 | I/O15 | MFDI3 |

- `di_byte` は下位 4bit（`0x0F`）のみ有効。
- I/O0～I/O7 は本 MFDI 制御では使用しない。
- **Raspberry Pi サービス起動時動作**: `smartchecker` サービスは起動時に `di_byte=0x00` を Raspberry Pi 側から明示的に適用し、MFDI CH1～CH4 を全 OFF に確定させる。これにより、GUI の自動送信が失敗した場合でも、I/O Expander の Hi-Z 初期状態がそのまま残らない。
- **起動時動作**: PC GUI は起動後 500 ms に `di_byte=0x00`（全チャネル OFF）を自動送信する。GUI が未接続の場合はサイレントに失敗し、ユーザが「反映」ボタンで手動適用できる。
- **GUI 終了時動作**: `di_byte=0x00` を同期送信してから終了する。

### 6.4 実装同期メモ（PC GUI LUNA DI Signals）

現行実装では、PC GUI の MFAI 配下に **LUNA DI Signals** を追加し、
`BTA / MCA / VACON* / SC* / FU*` を ON/OFF 制御できる。

| 信号名 | 論理ビット（`luna_byte`） | 物理 I/O |
| --- | --- | --- |
| BTA | bit0 | I/O0 |
| MCA | bit1 | I/O1 |
| VACON* | bit2 | I/O2 |
| SC* | bit3 | I/O3 |
| FU* | bit4 | I/O4 |

- `luna_byte` は下位 5bit（`0x1F`）を使用する。
- RPi 側は `/api/v1/di/luna/apply` で受け取り、IO Expander 出力へ反映する。
- MFDI 制御（I/O12～I/O15）と同時運用できるよう、ポート方向を混在設定で運用する。
- **GUI 初期値**: MCA=ON（チェック済）、BTA / VACON\* / SC\* / FU\* = OFF。論理変換後 `luna_byte=0x1E`。
  - MCA bit1=1（High=アクティブ）、VACON\* bit2=1（High=inactive）、SC\* bit3=1（High=inactive）、FU\* bit4=1（High=inactive）
- **起動時動作**: PC GUI は起動後 500 ms に `luna_byte=0x1E` を自動送信する。
- **GUI 終了時動作**: `luna_byte=0x1E`（初期状態）を同期送信してから終了する。VACON\*/SC\*/FU\* を inactive（High）に戻すことで安全状態を保つ。

### 6.5 実装同期メモ（PC GUI GAIA DI Signals）

現行実装では、PC GUI の MFAI 配下に **GAIA DI Signals** を追加し、
`CUV* / PUV* / FANFLT*` を ON/OFF 制御できる。

| 信号名 | 論理ビット（`gaia_byte`） | 物理 I/O |
| --- | --- | --- |
| CUV* | bit0 | I/O8 |
| PUV* | bit1 | I/O9 |
| FANFLT* | bit2 | I/O10 |

- `gaia_byte` は下位 3bit（`0x07`）を使用する。
- RPi 側は `/api/v1/di/gaia/apply` で受け取り、IO Expander 出力へ反映する。
- CUV\* / PUV\* / FANFLT\* は全て active-low（ON=物理 Low = フォルト信号アクティブ）。
- **GUI 初期値**: 全て OFF（未チェック）。論理変換後 `gaia_byte=0x07`（全ビット High = 全信号 inactive）。
  - ⚠️ `gaia_byte=0x00` だと全 active-low 信号が Low = フォルトアクティブ状態になるため、初期値送信は重要。
- **起動時動作**: PC GUI は起動後 500 ms に `gaia_byte=0x07` を自動送信する。
- **GUI 終了時動作**: `gaia_byte=0x07`（初期状態 = 全信号 inactive）を同期送信してから終了する。

---

## 7. 割り込み設計方針

```mermaid
sequenceDiagram
    participant EXP as IO Expander
    participant RPi as Raspberry Pi

    EXP->>RPi: IO_INTx* (Low)
    RPi->>RPi: 割り込み受付
    RPi->>EXP: I2C Read
    EXP-->>RPi: 入力状態
```

* 割り込みは **状態変化検知トリガ**として使用
* 実データは必ず I2C Read で取得

---

## 8. ソフトウェア設計上の注意点

* 入出力論理が **Low Active / High Active 混在**
* IO Expander 単位で **抽象化レイヤ（HAL）必須**
* 割り込み + ポーリングの併用設計を推奨

---

## 9. 将来拡張ポイント

* PWM 出力チャネル増設
* Safety 信号用 Expander 追加
* I2C アドレス可変対応

---

## 10. まとめ

* IO Expander は **I2C ベースの入出力集約デバイス**
* Raspberry Pi GPIO 割り込みと組み合わせることでリアルタイム性を確保
* ソフトウェア設計では **論理反転・信号種別の明示管理**が重要
