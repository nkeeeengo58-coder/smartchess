# Raspberry Pi 5 × IO Expander

## I2C制御による LED 制御まとめ

---

## 1. 概要

本ドキュメントは、Raspberry Pi 5 と I2C 接続された IO Expander（I2Cアドレス `0x23`）を用いて、
**CLI（i2c-tools）から LED を制御する方法**をまとめたものである。

評価ボード上の LED は **Active-Low（Lowで点灯）** 構成であり、
さらに **入力モード（Hi-Z）では全LEDが消灯する** 挙動を持つ。

---

## 2. 使用環境

* Raspberry Pi 5
* I2C バス：`i2c-1`
* IO Expander I2C アドレス：`0x23`
* ツール：`i2c-tools`
* LED 構成：Active-Low

---

## 3. I2C デバイス確認

```bash
sudo i2cdetect -y 1
```

期待結果（例）：

```text
23
```

---

## 4. レジスタ構成（今回使用したもの）

| レジスタ   | 内容                   |
| ------ | -------------------- |
| `0x02` | Output Port 0        |
| `0x03` | Output Port 1        |
| `0x06` | Configuration Port 0 |
| `0x07` | Configuration Port 1 |

* Configuration：`0 = 出力`, `1 = 入力`
* Output：`0 = Low`, `1 = High`

---

## 5. LED制御の基本原則

### Active-Low 動作

* **Low (0)** ：LED 点灯
* **High (1)**：LED 消灯
* **入力（Hi-Z）**：LED 消灯

---

## 6. 全LED点灯方法

### Port0 を出力モードにする（全LEDが点灯可能な状態）

```bash
sudo i2cset -y 1 0x23 0x06 0x00
```

※ 出力初期状態が Low のため、
評価ボード仕様により **全LEDが点灯して見える**。

---

## 7. 全LED消灯方法（推奨）

### Port0 を入力モード（Hi-Z）にする

```bash
sudo i2cset -y 1 0x23 0x06 0xFF
```

* 全ビットが入力
* 出力ドライバOFF
* **全LED消灯**

Port1 も存在する場合：

```bash
sudo i2cset -y 1 0x23 0x07 0xFF
```

---

## 8. 個別LED点灯方法

### Port0 を出力モードにする（前提）

```bash
sudo i2cset -y 1 0x23 0x06 0x00
```

### 例：bit0 を制御

#### D1 点灯

```bash
sudo i2cset -y 1 0x23 0x02 0x00
```

#### D2 点灯

```bash
sudo i2cset -y 1 0x23 0x02 0x01
```

---

## 9. 個別LED消灯方法

### 対象ビットを High にする

#### D1 消灯（bit0 = 1）

```bash
sudo i2cset -y 1 0x23 0x02 0x01
```

#### D2 消灯（bit0 = 0）

```bash
sudo i2cset -y 1 0x23 0x02 0x00
```

※ 評価ボードの配線により、
**同一ビットで D1 / D2 が排他的に切り替わる構成**になっている。

---

## 10. 状態確認（読み取り）

```bash
sudo i2cget -y 1 0x23 0x02
```

| 読み値    | 意味                 |
| ------ | ------------------ |
| `0x00` | bit0 = Low → D1点灯  |
| `0x01` | bit0 = High → D2点灯 |

---

## 11. 動作イメージ（Mermaid）

```mermaid
flowchart TD
    A[Port0 Configuration] -->|0x00| B[出力モード]
    A -->|0xFF| C[入力モード]

    B -->|Low| D[LED 点灯]
    B -->|High| E[LED 消灯]
    C --> F[LED 全消灯]
```

---

## 12. 運用指針（推奨）

* **起動時**

  ```bash
  sudo i2cset -y 1 0x23 0x06 0xFF
  ```

  → 全LED消灯（安全）

* **状態表示開始時**

  ```bash
  sudo i2cset -y 1 0x23 0x06 0x00
  ```

* **状態終了時**

  ```bash
  sudo i2cset -y 1 0x23 0x06 0xFF
  ```

---

## 13. まとめ

* 本評価ボードでは
  **「出力モード＝LED制御」「入力モード＝全消灯」** が正しい使い方
* Active-Low のため **0 = ON / 1 = OFF**
* CLI（i2cset）のみで安全に制御可能
* HIL / SmartChecker / 状態可視化用途にそのまま流用可能

