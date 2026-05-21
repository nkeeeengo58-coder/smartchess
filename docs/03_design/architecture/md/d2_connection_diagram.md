# Pin Assignment Requirements
# ピン割り当て要求仕様

---

## 1. Scope
## 1. 適用範囲

**English**
This document defines the pin assignment and bus usage requirements for the i-Checker / SmartChecker system.
It represents the **single source of truth for WHAT the system shall satisfy** with respect to pin assignment.

Implementation details such as GPIO numbers, device drivers, and software
libraries are intentionally excluded.

**日本語**
本書は i-Checker / SmartChecker システムにおけるピン割り当ておよびバス使用に関する要求仕様を定義する。
本書は、ピン割り当てに関して **システムが満たすべき内容（WHAT）の正本** とする。

GPIO 番号、デバイスドライバ、ソフトウェアライブラリなどの
実装詳細は本書では定義しない。

---

## 2. References
## 2. 参照文書

- Draft_251211_VGI-A25XX-XX_Rev0_i-Checker_Software要求仕様書.pdf
- SmartChecker Constitution (`docs/constitution.md`)
- D2 Connection Diagram (`docs/02_design/architecture/d2_connection_diagram.md`)

---

## 3. Definitions
## 3. 用語定義

| Term | Description / 説明 |
|---|---|
| INV | YASKAWA Inverter |
| HIL | Hardware-In-the-Loop |
| SoT | Single Source of Truth / 正本 |
| REQ | Requirement Identifier / 要求識別子 |
| FCT | Factory / Final Check Test / 出荷試験 |

---

## 4. Requirements
## 4. 要求仕様

---

### 4.1 Power / Ground
### 4.1 電源・グランド

#### REQ-PIN-PWR-001

**Statement (English)**
The system shall provide the required power rails to all connected boards.

**要求内容（日本語）**
システムは、接続されるすべての基板に対して必要な電源系統を供給しなければならない。

**Derived from / 根拠**
- Constitution: C-HW-01, C-SoT-01
- Software要求仕様書 §2.x

**Rationale / 理由**
To ensure stable operation of all subsystems.
すべてのサブシステムを安定して動作させるため。

**Verification / 検証方法**
Verified by system inspection and power measurement during system test.
システム試験時の電圧測定および目視確認により検証する。

---

#### REQ-PIN-GND-001

**Statement (English)**
All subsystems shall share a common ground reference.

**要求内容（日本語）**
すべてのサブシステムは共通のグランド基準を共有しなければならない。

**Derived from / 根拠**
- Constitution: C-HW-01
- Software要求仕様書 §2.x

**Rationale / 理由**
To prevent communication errors and unstable analog measurements.
通信エラーおよびアナログ測定の不安定化を防止するため。

**Verification / 検証方法**
Verified by continuity check and system test.
導通確認およびシステム試験により検証する。

---

### 4.2 SPI0 (LUNA Analog Output)
### 4.2 SPI0（LUNA アナログ出力）

#### REQ-PIN-SPI0-001

**Statement (English)**
SPI0 shall be dedicated exclusively to analog output for the LUNA board.

**要求内容（日本語）**
SPI0 は LUNA 基板向けアナログ出力専用として使用しなければならない。

**Derived from / 根拠**
- Constitution: C-HW-01, C-SoT-01
- Software要求仕様書 §3.2.x

**Rationale / 理由**
To avoid bus contention and guarantee deterministic timing.
バス競合を防止し、決定論的なタイミングを保証するため。

**Verification / 検証方法**
Verified by oscilloscope measurement during system test.
システム試験時のオシロスコープ測定により検証する。

---

#### REQ-PIN-SPI0-002

**Statement (English)**
SPI0 shall support deterministic update timing suitable for analog signal generation.

**要求内容（日本語）**
SPI0 はアナログ信号生成に適した決定論的な更新タイミングを満たさなければならない。

**Derived from / 根拠**
- Constitution: C-ELE-01
- Software要求仕様書 §3.2.x

**Rationale / 理由**
Stable timing is required for accurate analog waveform reproduction.
正確なアナログ波形再現には安定した更新周期が必要なため。

**Verification / 検証方法**
Verified by measuring update intervals during system test.
更新周期測定により検証する。

---

### 4.3 SPI1 (GAIA MFAI / MFAO)
### 4.3 SPI1（GAIA MFAI / MFAO）

#### REQ-PIN-SPI1-001

**Statement (English)**
SPI1 shall be used for MFAI and MFAO signals on the GAIA board.

**要求内容（日本語）**
SPI1 は GAIA 基板の MFAI および MFAO 信号に使用しなければならない。

**Derived from / 根拠**
- Constitution: C-HW-01
- Software要求仕様書 §3.3.x

**Verification / 検証方法**
Verified by functional system test.

---

#### REQ-PIN-SPI1-002

**Statement (English)**
SPI1 shall provide independent chip select signals for DAC and ADC devices.

**要求内容（日本語）**
SPI1 は DAC および ADC デバイスに対して
独立したチップセレクト信号を提供しなければならない。

**Derived from / 根拠**
- Constitution: C-HW-02
- Software要求仕様書 §3.3.x

**Verification / 検証方法**
Verified by logic analyzer during system test.

---

### 4.4 I2C0 (PWM / Digital Output)
### 4.4 I2C0（PWM / デジタル出力）

#### REQ-PIN-I2C0-001

**Statement (English)**
I2C0 shall be used to control PWM and digital output signals via I/O expanders.

**要求内容（日本語）**
I2C0 は I/O エクスパンダを介してPWM およびデジタル出力信号を制御するために使用しなければならない。

**Derived from / 根拠**
- Constitution: C-HW-01
- Software要求仕様書 §3.4.x

---

### 4.5 I2C1 (Digital Input)
### 4.5 I2C1（デジタル入力）

#### REQ-PIN-I2C1-001

**Statement (English)**
I2C1 shall be used to acquire digital input signals from connected boards.

**要求内容（日本語）**
I2C1 は接続される基板からデジタル入力信号を取得するために使用しなければならない。

**Derived from / 根拠**
- Constitution: C-HW-01
- Software要求仕様書 §3.5.x

---

### 4.6 UART (RS-485 Communication)
### 4.6 UART（RS-485 通信）

#### REQ-PIN-UART-001

**Statement (English)**
UART0 shall be used for RS-485 communication with the INV.It shall connect the Raspberry Pi to the inverter terminal board (TB) for RS-485 communication.

**要求内容（日本語）**
UART0 は INV との RS-485 通信に使用しなければならない。ラズベリーパイとインバータTB（ターミナルボード）の端子を接続し、RS-485通信を行う。

**Derived from / 根拠**
- Constitution: C-HW-01
- Software要求仕様書 §3.6.x

---

### 4.7 Control GPIO
### 4.7 制御用 GPIO

#### REQ-PIN-GPIO-001

**Statement (English)**
A dedicated control signal shall be provided for system power enable control.

**要求内容（日本語）**
システムの電源制御を行うための専用制御信号を備えなければならない。

**Derived from / 根拠**
- Constitution: C-HW-01
- Software要求仕様書 §3.7.x

---

## 5. Notes
## 5. 補足事項

**English**
- Physical pin numbers are intentionally excluded from this document.
- Implementation details shall be defined in design and HAL specifications.
- Changes to these requirements shall follow the amendment policy defined in the Constitution.

**日本語**
- 本書では物理ピン番号を意図的に記載しない。
- 実装詳細は設計書および HAL 仕様書にて定義する。
- 本要求の変更は Constitution に定義された改訂ポリシーに従うものとする。
