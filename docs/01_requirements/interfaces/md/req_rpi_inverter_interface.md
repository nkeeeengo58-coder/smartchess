# Raspberry Pi ↔ Inverter Interface Requirements
# Raspberry Pi ↔ インバータ インタフェース要求仕様

---

## 1. Scope / 適用範囲

**English**  
This document defines the primary interface requirements between the Raspberry Pi and the inverter for operational control, signal interaction, and mediation rules.

**日本語**  
本書は、運用制御を目的とした Raspberry Pi とインバータ間の主要インタフェース要求を定義する。
通信、信号相互作用、および仲介ルールを対象とする。

---

## 2. References / 参照

- Constitution: `docs/constitution.md`
  - C-HW-01 (Hardware & Bus Invariants)
  - C-ARCH-01 (Layered Architecture)
  - C-ARCH-03 (Direct Host-to-Inverter Access Exception)
  - C-ARCH-02 (Repository Structure Policy)
  - C-TRC-01 (Traceability)
- Pin assignment:
  `docs/01_requirements/pin_assignment/req_pin_assignment.md`
- Inverter signal requirements:
  `req_inverter_signal_interface.md`

---

## 3. Interface Principles / インタフェース原則

**English**  
Operational interaction with the inverter shall, as a principle, be mediated by the Raspberry Pi.  
Any direct Host PC access to the inverter shall be treated as an exception and shall comply with Constitution C-ARCH-03.

**日本語**  
インバータとの運用上の相互作用は、原則として Raspberry Pi が仲介しなければならない。  
Host PC からインバータへの直接アクセスは例外として扱い、Constitution C-ARCH-03 に準拠しなければならない。

---

## 4. Requirements / 要求仕様

### SC-REQ-020 Operational Communication Interface
### 運用制御用通信インタフェース

**Statement (English)**  
The Raspberry Pi shall provide a communication interface to exchange operational control commands and status information with the inverter.

**要求内容（日本語）**  
Raspberry Pi は、運用制御コマンドおよび状態情報をインバータと交換するための通信インタフェースを提供しなければならない。

**Derived from**  
- Constitution: C-HW-01, C-ARCH-01

---

### SC-REQ-021 Half-Duplex Direction Control
### 半二重通信の方向制御

**Statement (English)**  
The Raspberry Pi shall support explicit transmit/receive direction control required for half-duplex inverter communication.

**要求内容（日本語）**  
Raspberry Pi は、半二重通信に必要な送受信方向制御をサポートしなければならない。

**Derived from**  
- Constitution: C-HW-01, C-ELE-01

---

### SC-REQ-022 Communication Parameter Compliance
### 通信パラメータ準拠

**Statement (English)**  
The interface shall support communication parameters up to the maximum values defined by the system specification.

**要求内容（日本語）**  
本インタフェースは、システム仕様で定義された最大条件までの通信パラメータをサポートしなければならない。

**Derived from**  
- Constitution: C-ELE-01

---

### SC-REQ-023 Error Detection and Propagation
### エラー検出および伝播

**Statement (English)**  
The Raspberry Pi shall detect inverter communication or signal failures and propagate categorized errors to the Host PC.

**要求内容（日本語）**  
Raspberry Pi は、インバータ通信または信号の失敗を検出し、分類されたエラーとして Host PC に通知しなければならない。

**Derived from**  
- Constitution: C-TRC-01

---

### SC-REQ-024 Multi-Category Interaction Support
### 複数種別インタラクション対応

**Statement (English)**  
The Raspberry Pi shall support multiple categories of interaction with the inverter, including communication-based control and non-communication signal interfaces.

**要求内容（日本語）**  
Raspberry Pi は、通信による制御に加え、 通信以外の信号インタフェースを含む複数種別の相互作用をインバータと行うことができなければならない。

**Derived from**  
- Constitution: C-HW-01, C-ARCH-01

---

## 5. Notes / 補足

**English**  
Requirements for direct Host-to-inverter Modbus access are defined separately in `req_host_inverter_modbus_interface.md`.

**日本語**  
Host→インバータの直接 Modbus アクセスに関する要求は、`req_host_inverter_modbus_interface.md` に別途定義する。
