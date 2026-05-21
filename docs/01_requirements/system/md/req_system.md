# System Requirements / システム要求仕様

---

## 1. Scope / 適用範囲

**English**  
This document defines the functional system requirements (WHAT) of the SmartChecker / i-Checker system,
focusing on end-to-end command routing and system behavior across Host PC and Raspberry Pi.

**日本語**  
本書は SmartChecker / i-Checker システムの機能要求（WHAT）を定義する。
特に Host PC と Raspberry Pi を跨るコマンド伝達とシステム挙動（状態、例外、停止）を対象とする。

---

## 2. References / 参照

- Constitution: `docs/constitution.md`
- Pin assignment requirements: `docs/01_requirements/pin_assignment/req_pin_assignment.md`
- D2 connection diagram: `docs/02_design/architecture/d2_connection_diagram.md`
- (Optional) API spec: `docs/api/openapi.yaml`

---

## 3. Definitions / 用語

| Term | Description / 説明 |
|---|---|
| Host PC | GUI and command sender / GUIおよびコマンド送信側 |
| RPi | Raspberry Pi command handler / コマンド受信・中継側 |
| INV | Inverter (INV) / インバータ（被試験装置） |
| Command | A request from Host to RPi / Host→RPi の要求 |
| Status | A response/telemetry from RPi / RPi→Host の状態 |

---

## 4. Functional Requirements / 機能要求

### SC-REQ-000 End-to-End Command Routing / エンドツーエンドのコマンド伝達

**Statement (English)**  
The system shall accept control commands from the Host PC and forward them to the inverter via the Raspberry Pi.

**要求内容（日本語）**  
システムは Host PC から制御コマンドを受け付け、Raspberry Pi を介してインバータへ中継しなければならない。

**Derived from / 根拠**  
- Constitution: C-ARCH-01, C-ARCH-03, C-SoT-01  
- Pin assignment requirements (for physical feasibility)

**Rationale / 理由**  
To enable centralized control while keeping hardware access mediated by Raspberry Pi.

**Verification / 検証方法**  
System test shall demonstrate command send → forward → inverter response path in a reproducible scenario.

---

### SC-REQ-001 Command Validation / コマンド妥当性検証

**Statement (English)**  
The Raspberry Pi shall validate received commands before forwarding them to the inverter.

**要求内容（日本語）**  
Raspberry Pi は、受信したコマンドをインバータへ中継する前に妥当性検証を行わなければならない。

**Derived from / 根拠**  
- Constitution: C-ARCH-01, C-VER-01

**Rationale / 理由**  
To prevent unsafe or malformed commands from reaching the inverter.

**Verification / 検証方法**  
Integration/system tests shall cover valid/invalid commands and confirm correct accept/reject behavior.

---

### SC-REQ-002 Deterministic State Reporting / 決定論的な状態報告

**Statement (English)**  
The system shall provide status reporting from the Raspberry Pi to the Host PC, including success/failure of command execution and system health indicators.

**要求内容（日本語）**  
システムは Raspberry Pi から Host PC へ状態を報告しなければならない。状態にはコマンド実行の成否および健全性指標を含める。

**Derived from / 根拠**  
- Constitution: C-ARCH-01, C-TRC-01

**Rationale / 理由**  
To enable reliable operation and traceability.

**Verification / 検証方法**  
System tests shall confirm status updates are returned for normal and abnormal cases.

---

### SC-REQ-003 Safe Stop Priority / 安全停止優先

**Statement (English)**  
The system shall provide a stop function that takes priority over non-stop commands.

**要求内容（日本語）**  
システムは停止機能を提供し、停止は他の非停止コマンドより優先されなければならない。

**Derived from / 根拠**  
- Constitution: C-VER-01, C-CHG-02

**Rationale / 理由**  
To ensure safe interruption of HIL scenarios.

**Verification / 検証方法**  
System test shall demonstrate stop command preempts ongoing operation and transitions to safe state.

---

### SC-REQ-004 Error Reporting / エラー報告

**Statement (English)**  
The system shall report errors to the Host PC using a defined error model (error code + message + context).

**要求内容（日本語）**  
システムは定義されたエラーモデル（エラーコード＋メッセージ＋文脈）で Host PC にエラーを報告しなければならない。

**Derived from / 根拠**  
- Constitution: C-TRC-01, C-DOC-01

**Verification / 検証方法**  
Tests shall confirm error code and required fields are returned for representative failure cases.

---

### SC-REQ-005 Single Repository Governance / 単一リポジトリ統治

**Statement (English)**  
The Host PC software and Raspberry Pi software shall be managed within a single repository with logical separation.

**要求内容（日本語）**  
PC 側ソフトウェアと Raspberry Pi 側ソフトウェアは、論理分離を行った上で単一リポジトリ内で管理されなければならない。

**Derived from / 根拠**  
- Constitution: C-ARCH-02

**Verification / 検証方法**  
Design review shall confirm repository structure and dependency separation meet the constitution.

---

## 5. Notes / 補足

**English**  
- This document defines WHAT the system shall do.  
- Protocol details are defined in interface requirements.

**日本語**  
- 本書は WHAT の定義である。  
- プロトコル詳細は interface 要求で定義する。
