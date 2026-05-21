# i-Checker

## Software 要求仕様書

**Markdown 資料**

---

## 文書情報

| 項目   | 内容                       |
| ---- | ------------------------ |
| 文書名  | i-Checker Software 要求仕様書 |
| 図番   | VGI-A25XX-XX             |
| 対象   | 次世代インバータ向けチェッカ           |
| 作成部門 | 技術開発課                    |
| 対象装置 | i-Checker（零号機）           |
| 接続基板 | GAIA / LUNA / TB         |
| 制御装置 | Raspberry Pi             |

---

## 改版履歴

| 版数 | 改版者 | 承認者 | 日付 | 改版内容 |
| -- | --- | --- | -- | ---- |
| 初版 | ―   | ―   | ―  | 初版作成 |

---

## 関連資料

| 記号   | 資料名称  | 資料番号          | 備考             |
| ---- | ----- | ------------- | -------------- |
| /D1/ | 基本設計書 | VGI-A2510-139 | i-Checker（零号機） |
| /D2/ | 展開接続図 | KTC770060R    | i-Checker（零号機） |
| /S1/ | ―     | ―             | ―              |

---

## 用語定義

| 用語        | 説明                        |
| --------- | ------------------------- |
| アンドロメダα   | 新アーキテクチャ・モータ制御評価用のラボ向け検証機 |
| Apollo    | 次世代サーボドライブ向けモータ制御 SoC     |
| LEM       | 次世代インバータ向けモータ制御 ASIC      |
| i-Checker | インバータ制御信号を模擬・評価するチェッカ装置   |

---

# 1. 概要

## 1.1 チェッカ概要

1. 本基板は **Apollo Drive を搭載する次世代インバータ向け**
   チェッカ（i-Checker）の機能検証を目的とする。
2. 接続ターゲットは以下の基板である。

   * アンドロメダα
   * GAIA 基板
   * LUNA 基板
3. システム全体は以下の構成要素から成る。

   * Raspberry Pi
   * i-Checker 零号機 基板
   * IF Board
   * GAIA / LUNA / TB 基板
4. i-Checker 零号機基板は

   * Raspberry Pi とのインターフェイス
   * 各基板向け信号処理
     を担う。
5. IF Board は **信号配線のみを担う受動基板**であり、
   コネクタ／ソケットのみを実装する。
6. IF Board を交換することで、
   他製品・他基板への転用を可能とする。

---

## 1.2 評価環境

i-Checker 使用時の評価環境を以下に示す。

```mermaid
flowchart TB
    RPI[Raspberry Pi]
    ICHK[i-Checker 基板]
    IFB[IF Board]
    GAIA[GAIA 基板]
    LUNA[LUNA 基板]
    TB[TB 基板]

    RPI --> ICHK
    ICHK --> IFB
    IFB --> GAIA
    IFB --> LUNA
    IFB --> TB
```

---

## 1.3 機能ブロック

```mermaid
flowchart TB
    RPI[Raspberry Pi]

    subgraph iChecker[i-Checker 零号機]
        ADC[ADC]
        DAC1[DAC①]
        DAC2[DAC②]
        IOEXP[I/O Expander]
        RS485[RS-485 Driver]
    end

    RPI -->|SPI0| DAC1
    RPI -->|SPI1| DAC2
    RPI -->|SPI1| ADC
    RPI -->|I2C0/1| IOEXP
    RPI -->|UART0| RS485

    IOEXP -->|PWM/DI/DO| GAIA
    IOEXP -->|PWM/DI/DO| LUNA
    DAC1 -->|Sensor Signal| LUNA
    DAC2 -->|MFAI| TB
    ADC -->|MFAO| TB
```
---

# 2. 要求事項

本章では、**i-Checker ソフトウェア（Software Gr）に対する要求事項**を定義する。
本要求は以下の目的で使用される。

* ソフトウェア設計（基本設計／詳細設計）
* 実装（Raspberry Pi アプリケーション）
* 試験（デバッグ試験／FCT／出荷試験）
* トレーサビリティ確保（REQ → DES → TST）

---

## 2.1 要求事項一覧（原文完全反映）

| No    | 項目              | 内容                                                                                         | 備考        |
| ----- | --------------- | ------------------------------------------------------------------------------------------ | --------- |
| RQ-01 | デバッグモード（DI 信号）  | GUI にて各 Digital Input（GAIA：FLT, MDDI / LUNA：FLT）の ON/OFF を設定し、I/O Expander を介して各基板へ信号を出力する | I2C 制御    |
| RQ-02 | デバッグモード（DO 信号）  | 各 Digital Output（GAIA：FAN, MFDO / LUNA：BTON, MCON）を I/O Expander を介して受信し、GUI 上に現在の状態を表示する  | 状態モニタ     |
| RQ-03 | デバッグモード（PWM 信号） | PWM 信号を I/O Expander を介して受信し、GUI 上に現在の状態を表示する                                              | PWM 入力    |
| RQ-04 | デバッグモード（AI 信号）  | GUI にて各 Analog Input（GAIA：MFAI、LUNA：Sensor Signal）の電圧を設定し、DAC を介して各基板へ信号を出力する              | SPI + DAC |
| RQ-05 | デバッグモード（AO 信号）  | Analog Output（MFAO）信号を ADC を介して受信し、GUI 上に現在の値を表示する                                         | SPI + ADC |
| RQ-06 | FCT モード         | 各機能のチェックを行い、結果の Log を出力する。レジスタアクセスは TB 基板の RS-485 を介してデータのやり取りを行う                          | 出荷試験      |

---

## 2.2 要求事項の分類

```mermaid
flowchart LR
    REQ[Software Requirements]

    REQ --> DBG[デバッグモード]
    REQ --> FCT[FCTモード]

    DBG --> DI[DI]
    DBG --> DO[DO]
    DBG --> PWM[PWM]
    DBG --> AI[AI]
    DBG --> AO[AO]
```

---

## 2.3 デバッグモード要求（Debug Mode）

### 2.3.1 デジタル入力（DI）要求

**REQ-01**

* GUI から **DI 信号の ON / OFF を操作可能**であること
* 操作された DI 信号は
  **I/O Expander → 対象基板（GAIA / LUNA）**へ出力されること
* 信号は論理的に **ON / OFF が明確に区別**されること

🔧 設計補足

* 実装上は **I2C 書き込み（Output Port）**
* 将来的に **スクリプト制御（自動化）**へ拡張可能とする

---

### 2.3.2 デジタル出力（DO）要求

**REQ-02**

* GAIA / LUNA の DO 信号を **I/O Expander 経由で取得**できること
* GUI 上に **現在の論理状態（ON / OFF）を表示**すること
* 状態は **周期的または割り込みで更新**されること

🔧 設計補足

* I/O Expander の **Input Port Read**
* 割り込み（INT）利用を前提とした設計が望ましい

---

### 2.3.3 PWM 信号要求

**REQ-03**

* PWM 信号を **I/O Expander 経由で取得**できること
* GUI 上に **PWM 状態（ON / OFF）を表示**できること
* 周期・デューティ解析は **必須要件ではない**

🔧 設計補足

* 初期段階では **論理状態表示のみ**
* 将来拡張で **カウンタ／タイムスタンプ解析**を考慮

---

### 2.3.4 アナログ入力（AI）要求

**REQ-04**

* GUI にて **アナログ電圧値を数値入力**できること
* 入力された電圧は
  **DAC → 対象基板（GAIA / LUNA）**へ出力されること
* 電圧範囲は **基板仕様に準拠**すること

🔧 設計補足

* SPI 制御 DAC（例：LTC2668）
* 電圧値 ⇔ DAC コード変換はソフト側で管理

---

### 2.3.5 アナログ出力（AO）要求

**REQ-05**

* 対象基板からの AO 信号を
  **ADC を介して取得**できること
* GUI 上に **電圧値として表示**できること
* 表示値は **実測値を反映**すること

🔧 設計補足

* SPI 制御 ADC
* 平均化・スケーリング処理はソフト側で実装

---

## 2.4 FCT モード要求（Factory / Functional Check Test）

### 2.4.1 FCT 概要

**REQ-06**

* FCT モードは
  **事前に定義されたコマンドを組み合わせて試験を実行**する
* 実行は **GUI の実行ボタン**から開始される
* 試験は **ステップ実行方式**とする

---

### 2.4.2 FCT 実行フロー（概念）

```mermaid
flowchart TD
    START[Start]
    INIT[初期設定<br/>ポート設定・型式入力]
    FCTSTART[FCT Start]
    STEP1[Step1 Write]
    STEP2[Step2 Read]
    STEP3[Step3 Voltage Check]
    STEPXX[StepXX]
    LOG[試験結果出力<br/>(txt / csv)]
    END[FCT End]

    START --> INIT --> FCTSTART
    FCTSTART --> STEP1 --> STEP2 --> STEP3 --> STEPXX --> LOG --> END
```

---

### 2.4.3 FCT 通信要求

* レジスタアクセスは
  **TB 基板の RS-485（UART0）経由**で行う
* 通信プロトコルは **MEMOBUS**
* 試験結果は **ログファイルとして保存**されること

---

## 2.5 要求事項まとめ（設計視点）

* デバッグモード：
  **手動操作・可視化を重視**
* FCT モード：
  **再現性・自動化・ログ取得を重視**
* すべての要求は
  **Raspberry Pi 上のソフトウェアで実現**される

---

了解しました。
以下は **「i-Checker Software 要求仕様書」完全版 Markdown 資料 – Part 3** です。
（**3章 Raspberry Pi** を **信号割り振り／各インタフェース仕様／ソフト実装観点**まで含めて完全 md 化しています）

> 出典：

---

# 3. Raspberry Pi

本章では、**i-Checker における Raspberry Pi の役割**と、
**各インタフェース（SPI / I2C / UART / GPIO）の信号割り当ておよび制御仕様**を定義する。

Raspberry Pi は以下を担う。

* 各基板（GAIA / LUNA / TB）との **信号入出力制御**
* DAC / ADC / I/O Expander の **制御・監視**
* GUI アプリケーションの **ホスト制御**
* RS-485 を介した **FCT 通信制御**

---

## 3.1 Raspberry Pi 信号割り振り

### 3.1.1 ピン割り当て一覧（40pin Header）

| Pin# | 信号名       | I/O | 機能            |
| ---- | --------- | --- | ------------- |
| 1    | +3.3V     | In  | 3.3V 電源       |
| 2    | +5V       | In  | 5V 電源         |
| 3    | SDA1      | BI  | I2C1 データ      |
| 5    | SCL1      | Out | I2C1 クロック     |
| 6    | GND       | In  | GND           |
| 8    | TXD0      | Out | UART0 送信      |
| 10   | RXD0      | In  | UART0 受信      |
| 11   | RTS0      | Out | UART0 RTS     |
| 12   | CS10*     | Out | SPI1 CS0      |
| 15   | PW_EN*    | Out | 電源リセット        |
| 19   | MOSI0     | Out | SPI0 MOSI     |
| 21   | MISO0     | In  | SPI0 MISO     |
| 23   | SCLK0     | Out | SPI0 SCLK     |
| 24   | CS00*     | Out | SPI0 CS0      |
| 26   | IO_INT10* | In  | I/O Exp3 割り込み |
| 27   | SDA0      | BI  | I2C0 データ      |
| 28   | SCL0      | Out | I2C0 クロック     |
| 29   | IO_INT00* | In  | I/O Exp1 割り込み |
| 31   | IO_INT01* | In  | I/O Exp2 割り込み |
| 35   | MISO1     | In  | SPI1 MISO     |
| 36   | CS12*     | Out | SPI1 CS2      |
| 38   | MOSI1     | Out | SPI1 MOSI     |
| 40   | SCLK1     | Out | SPI1 SCLK     |

---

## 3.2 Raspberry Pi 制御信号

```mermaid
flowchart LR
    RPI[Raspberry Pi]

    RPI -->|SPI0| DAC1[DAC①]
    RPI -->|SPI1| DAC2[DAC②]
    RPI -->|SPI1| ADC[ADC]
    RPI -->|I2C0| IOE1[I/O Expander①]
    RPI -->|I2C0| IOE2[I/O Expander②]
    RPI -->|I2C1| IOE3[I/O Expander③]
    RPI -->|UART0| RS485[RS-485]
```

---

## 3.2.1 SPI0（DAC①：LUNA Sensor Signal）

### SPI0 信号仕様

| 信号    | 名称        | 内容              |
| ----- | --------- | --------------- |
| CS00  | SPI0 CE0  | DAC① チップセレクト    |
| SCLK0 | SPI0 SCLK | クロック（10Mbps）    |
| MOSI0 | SPI0 MOSI | データ送信           |
| MISO0 | SPI0 MISO | データ受信（周期 500µs） |

---

### DAC① 出力信号仕様（LUNA）

| VOUT   | 信号名  | 内容    | 電圧範囲     | 接続先 |
| ------ | ---- | ----- | -------- | --- |
| VOUT0  | IuX  | U相電流  | 0.0～3.3V | IU  |
| VOUT1  | IvX  | V相電流  | 0.0～3.3V | IV  |
| VOUT2  | IwX  | W相電流  | 0.0～3.3V | IW  |
| VOUT3  | VuX  | U相電圧  | 0.0～3.3V | VU  |
| VOUT4  | VvX  | V相電圧  | 0.0～3.3V | VV  |
| VOUT5  | VwX  | W相電圧  | 0.0～3.3V | VW  |
| VOUT6  | VpnX | 母線電圧  | 0.0～3.3V | VPN |
| VOUT7  | THMX | サーミスタ | 0.0～3.3V | THM |
| VOUT8  | AI1X | 拡張AI1 | 0.0～3.3V | 予備  |
| VOUT9  | AI2X | 拡張AI2 | 0.0～3.3V | 予備  |
| VOUT10 | AI3X | 拡張AI3 | 0.0～3.3V | 予備  |

---

## 3.2.2 SPI1（DAC② / ADC）

### SPI1 信号仕様

| 信号    | 名称        | 内容              |
| ----- | --------- | --------------- |
| CS10  | SPI1 CE0  | DAC② 選択         |
| CS12  | SPI1 CE2  | ADC 選択          |
| SCLK1 | SPI1 SCLK | クロック（10Mbps）    |
| MOSI1 | SPI1 MOSI | データ送信           |
| MISO1 | SPI1 MISO | データ受信（周期 500µs） |

---

### DAC② 出力信号仕様（GAIA → TB）

| VOUT     | 信号名   | 電圧範囲         | 接続先   |
| -------- | ----- | ------------ | ----- |
| VOUT0    | MFAI0 | −10.0～+10.0V | TB A1 |
| VOUT1    | MFAI1 | −10.0～+10.0V | TB A2 |
| VOUT2～10 | ―     | ―            | 未使用   |

---

### ADC 入力信号仕様（TB → GAIA）

| VIN    | 信号名   | 電圧範囲     | 接続先   |
| ------ | ----- | -------- | ----- |
| VIN0   | MFAO0 | 0.0～5.0V | TB AM |
| VIN1   | MFAO1 | 0.0～5.0V | TB FM |
| VIN2～7 | ―     | ―        | GND   |

### SPI1 実装同期メモ（Host GUI / RPi Service）

現行実装では、Host GUI の MFAI/MFAO と SPI1 信号を以下のように対応させる。

| GUI項目 | API channel | SPI1デバイス | 物理チャネル | 信号 |
| --- | --- | --- | --- | --- |
| AI1 | ao1 | DAC② (CS10*) | VOUT0 | MFAI0 |
| AI2 | ao2 | DAC② (CS10*) | VOUT1 | MFAI1 |
| MFAO1 indicator | ao1 | ADC (CS12*) | VIN0 | MFAO0 |
| MFAO2 indicator | ao2 | ADC (CS12*) | VIN1 | MFAO1 |

- SPI1 通信速度は 10 Mbps。
- DAC/ADC 更新周期は 500 us。
- AI1/AI2 の入力レンジは -10.0V～+10.0V（初期値 0.0V）。
- MFAO表示レンジは 0.0V～5.0V。

---

## 3.2.3 I2C0（I/O Expander①・②）

### I2C0 信号仕様

| 信号        | 名称       | 内容            |
| --------- | -------- | ------------- |
| SDA0      | I2C0 SDA | データ           |
| SCL0      | I2C0 SCL | クロック（200kbps） |
| IO_INT00* | GPIO5    | Exp1 割り込み     |
| IO_INT01* | GPIO6    | Exp2 割り込み     |

---

### I/O Expander①（PWM：LUNA）

| 端子   | 信号    | 名称      | 論理           | 備考          |
| ---- | ----- | ------- | ------------ | ----------- |
| I00 | PWM0  | PWM信号0  | ON：0 / OFF：1 | LUNA基板：PU* |
| I01 | PWM1  | PWM信号1  | ON：0 / OFF：1 | LUNA基板：NU* |
| I02 | PWM2  | PWM信号2  | ON：0 / OFF：1 | LUNA基板：PV* |
| I03 | PWM3  | PWM信号3  | ON：0 / OFF：1 | LUNA基板：NV* |
| I04 | PWM4  | PWM信号4  | ON：0 / OFF：1 | LUNA基板：PW* |
| I05 | PWM5  | PWM信号5  | ON：0 / OFF：1 | LUNA基板：NW* |
| I06 | ―     | ―       | ―            | 未使用         |
| I07 | ―     | ―       | ―            | 未使用         |
| I08 | PWM6  | PWM信号6  | ON：0 / OFF：1 | 拡張機能：PU2*  |
| I09 | PWM7  | PWM信号7  | ON：0 / OFF：1 | 拡張機能：NU2*  |
| I10 | PWM8  | PWM信号8  | ON：0 / OFF：1 | 拡張機能：PV2*  |
| I11 | PWM9  | PWM信号9  | ON：0 / OFF：1 | 拡張機能：NV2*  |
| I12 | PWM10 | PWM信号10 | ON：0 / OFF：1 | 拡張機能：PW2*  |
| I13 | PWM11 | PWM信号11 | ON：0 / OFF：1 | 拡張機能：NW2*  |
| I14 | ―     | ―       | ―            | 未使用         |
| I15 | ―     | ―       | ―            | 未使用         |
---

### I/O Expander②（DO：GAIA / LUNA / TB）


| 端子   | 信号     | 名称         | 論理           | 備考       |
| ---- | ------ | ---------- | ------------ | -------- |
| I00 | DO_L0 | LUNA DO信号0 | ON：0 / OFF：1 | BTON*   |
| I01 | DO_L1 | LUNA DO信号1 | ON：0 / OFF：1 | MCON*   |
| I02 | DO_L2 | LUNA DO信号2 | ―            | ※機能拡張用   |
| I03 | DO_L3 | LUNA DO信号3 | ―            | ※機能拡張用   |
| I04 | DO_L4 | LUNA DO信号4 | ―            | ※機能拡張用   |
| I05 | DO_L5 | LUNA DO信号5 | ―            | ※機能拡張用   |
| I06 | ―      | ―          | ―            | ―        |
| I07 | ―      | ―          | ―            | ―        |
| I08 | DO_G0 | GAIA DO信号0 | ON：0 / OFF：1 | FANON*  |
| I09 | DO_G1 | GAIA DO信号1 | ON：1 / OFF：0 | FANSP    |
| I10 | ―      | ―          | ―            | ―        |
| I11 | MFDO0  | MFDO信号0    | ON：0 / OFF：1 | PC1 ⇔ C1 |
| I12 | MFDO1  | MFDO信号1    | ON：0 / OFF：1 | PC2 ⇔ C2 |
| I13 | MFDO2  | MFDO信号2    | ON：0 / OFF：1 | MA ⇔ MC  |
| I14 | MFDO3  | MFDO信号3    | ON：1 / OFF：0 | MB ⇔ MC  |
| I15 | MFDO4  | MFDO信号4    | ON：0 / OFF：1 | M1 ⇔ M2  |

---

## 3.2.4 I2C1（I/O Expander③：DI）

### I2C1 信号仕様

| 信号        | 名称       | 内容            |
| --------- | -------- | ------------- |
| SDA1      | I2C1 SDA | データ           |
| SCL1      | I2C1 SCL | クロック（200kbps） |
| IO_INT10* | GPIO7    | Exp3 割り込み     |

---

### I/O Expander③（DI：GAIA / LUNA / TB）

| I/O      | 信号名   | 内容      | 論理   | 接続    |
| -------- | ----- | ------- | ---- | ----- |
| I/O0     | DI_L0 | LUNA DI | ON=1 | BTA   |
| I/O1     | DI_L1 | LUNA DI | ON=1 | MCA   |
| I/O8     | DI_G0 | GAIA DI | ON=0 | CUV*  |
| I/O12～15 | MFDI  | TB DI   | ON=1 | S1～S4 |

---

## 3.2.5 UART0（RS-485）

| 信号    | 名称        | 内容           |
| ----- | --------- | ------------ |
| TXD0  | UART0 TX  | MEMOBUS 送信   |
| RXD0  | UART0 RX  | MEMOBUS 受信   |
| RTS0  | UART0 RTS | 送受切替         |
| ボーレート | ―         | 最大 115.2kbps |
| 周期    | ―         | 500ms        |

---

## 3.3 本章まとめ（設計観点）

* Raspberry Pi は **全信号制御の中枢**
* SPI0 / SPI1 を **明確に役割分担**
* I2C は

  * 出力（PWM / DO）
  * 入力（DI）
    を分離設計
* 割り込み線を使い
  **ポーリング最小化が可能**

---

# 4. 出荷試験モード

## 4.1 概略

出荷試験モード（FCT: Factory Check Test Mode）は、  
**あらかじめ定義されたコマンド（関数）をユーザが任意に組み合わせて試験プログラムを作成し、  
自動でステップ実行する試験モード**である。

### 基本動作概要

- ユーザが試験手順（Step No, Command, Argument）を定義
- 実行ボタン押下により FCT を開始
- 各ステップを自動で順次実行
- 各ステップの実行結果を取得
- 試験完了後、結果をファイルとして出力（`.txt`, `.csv` 等）

### フロー概要（論理）
flowchart TD
    A([Start])
    B[初期設定<br/>・ポート設定<br/>・L/N 記入<br/>・etc]
    C[FCT Start]

    D1[Step1<br/>(Write)]
    D2[Step2<br/>(Read)]
    D3[Step3<br/>(Voltage Chk)]
    DX[StepXX<br/>(Read)]

    E[試験結果の吐き出し]
    F[FCT End]
    G([Start])

    A --> B
    B --> C
    C --> D1
    D1 --> D2
    D2 --> D3
    D3 --> DX
    DX --> E
    E --> F
    F --> G

    subgraph USER_PROGRAM[ユーザ作成<br/>Step No, コマンド(引数)]
        D1
        D2
        D3
        DX
    end


---

## 4.2 コマンド一覧

出荷試験モードで使用可能なコマンドを以下に示す。

| コマンド    | 名称                    | 定義（フォーマット）                                             | 引数 | Return        | 動作概要                                                                                                               |
| ------- | --------------------- | ------------------------------------------------------ | ------------- | ------------------------------------------------------------------------------------------------------------------ |
| **RAR** | レジスタアクセス（Read / 4桁）   | `RAR(Address, AverageNum, CheckDataMin, CheckDataMax)` |  Address：MEMOBUSレジスタアドレス<br>AverageNum：実行回数<br>CheckDataMin：判定の際の最小値<br>CheckDataMax：判定の際の最大値 | Data, OK / NG | 1. Address のデータを AverageNum 回読み込み<br>2. 平均値を算出<br>3. 平均値が Min～Max 範囲内か判定<br>4. 範囲内：OK / 範囲外：NG                     |
| **RAW** | レジスタアクセス（Write / 4桁）  | `RAW(Address, Data, RomRamEnter)`                      | Address:MEMOBUSレジスタアドレス<br>Data:書き込むデータ<br>RomRamEnter: 0：終了<br>  1：ROM Enter<br>  2：RAM Enter<br>  3：ROM/RAM Enter | Address, Data | 1. Address に Data を書き込み<br>2. RomRamEnter により動作分岐<br>  0：終了<br>  1：ROM Enter<br>  2：RAM Enter<br>  3：ROM/RAM Enter |
| **MAR** | メモリアクセス（Read / 8桁）    | `MAR(Address, AverageNum, CheckDataMin, CheckDataMax)` | Address：MEMOBUSレジスタアドレス<br>AverageNum：実行回数<br>CheckDataMin：判定の際の最小値<br>CheckDataMax：判定の際の最大値 | Data, OK / NG | 1. Address のデータを AverageNum 回読み込み<br>2. 平均値を算出<br>3. 平均値が Min～Max 範囲内か判定<br>4. 範囲内：OK / 範囲外：NG                     |
| **MAW** | メモリアクセス（Write / 8桁）   | `MAW(Address, Data, RomRamEnter)`                                   | Address:MEMOBUSレジスタアドレス<br>Data:書き込むデータ<br>RomRamEnter: 0：終了<br>  1：ROM Enter<br>  2：RAM Enter<br>  3：ROM/RAM Enter | Address, Data | 1. Address に Data を書き込み                                                                                            |
| **ANI** | アナログ電圧確認              | `ANI(ChNo, AverageNum, CheckDataMin, CheckDataMax)`    | ChNo：データを読み込むアナログ出力するCH<br>AverageNum：実行回数<br>CheckDataMin：判定の際の最小値<br>CheckDataMax：判定の際の最大値 | Data, OK / NG | 1. ChNo のデータを AverageNum 回読み込み<br>2. 平均値を算出<br>3. 平均値が Min～Max 範囲内か判定                                              |
| **ANO** | アナログ電圧印加              | `ANO(ChNo, Data)`                                      | ChNo：データを書き込むアナログ入力するCH<br>Data：書き込むデータ | ChNo, Data    | 1. 指定 ChNo に Data の電圧を出力                                                                                           |
| **IOI** | デジタル信号 Input 状態チェック   | `IOI(PortNo, CheckData)`                               | PortNo：MFDIのCH<br>, CheckData：判定値 | Data, OK / NG | 1. PortNo の状態を読み取り<br>2. CheckData と一致するか判定                                                                        |
| **IOO** | デジタル信号 Output 制御      | `IOO(PortNo, Data)`                                    | PortNo：MFDOのCH<br>, CheckData：書き込むデータ | PortNo, Data  | 1. 指定 PortNo に Data をセット                                                                                           |
| **CPS** | Power Supply On / Off | `CPS(Status)`                                          | Status：電源状態 | ―             | Status = 0：PW_EN* OFF<br>Status = 1：PW_EN* ON                                                                      |
| **CWT** | Wait                  | `CWT(Time)`                                            | Time：Wait時間 | ―             | 1. Time［ms］の待ち時間を挿入                                                                                                |



