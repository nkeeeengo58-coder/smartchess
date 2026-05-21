# Design Overview / 全体設計概要

---

## 1. Purpose / 目的

**English**
This document defines the overall architecture of the SmartChecker / i-Checker system.
It establishes system boundaries, responsibility allocation, routing principles, and design invariants, and serves as the authoritative architectural reference that bridges requirements (WHAT) and implementation (HOW).

**日本語**
本書は SmartChecker / i-Checker システムの全体アーキテクチャを定義する。
システム境界、責務分担、通信・制御経路の原則、および設計上の不変条件を明確化し、要求仕様（WHAT）と実装（HOW）を接続する **設計正本（SoT）** と位置付ける。

---

## 2. Scope and Non-Scope / 適用範囲と非対象

**English**
**In scope:**

* System-level component boundaries and responsibilities
* Control and communication routing policies
* Signal interaction categories between Raspberry Pi and inverter
* Repository-level and layering principles

**Out of scope:**

* Physical pin numbers and electrical characteristics
* Register maps and protocol frame definitions
* Language, framework, or library selections

**日本語**
**対象範囲:**

* システムレベルでのコンポーネント境界および責務
* 制御・通信経路の方針
* Raspberry Pi とインバータ間の信号相互作用カテゴリ
* リポジトリ構成および層構造の原則

**非対象:**

* 物理ピン番号や電気的特性
* レジスタマップ、通信フレーム定義
* 使用言語・フレームワーク・ライブラリの選定

---

## 3. Architectural Position / アーキテクチャ上の位置付け

**English**
This document is subordinate to the Constitution and superior to component-level design documents.
Any lower-level design shall not contradict this document.

**日本語**
本書は Constitution（憲章）に従属し、コンポーネント設計書に優越する。
下位設計は本書と矛盾してはならない。

---

## 4. References / 参照文書

* Constitution: `docs/constitution.md`

  * C-ARCH-01 Layered Architecture
  * C-ARCH-03 Direct Host-to-Inverter Access Exception
  * C-ARCH-04 Repository Structure Policy
  * C-HW-01 Hardware & Bus Invariants
  * C-SoT-01 Sources of Truth
* System requirements: `docs/01_requirements/system/req_system.md`
* Pin assignment requirements: `docs/01_requirements/pin_assignment/req_pin_assignment.md`
* Interface requirements:

  * `req_rpi_inverter_interface.md`
  * `req_inverter_signal_interface.md`
  * `req_host_inverter_modbus_interface.md`

---

## 5. System Context / システムコンテキスト

### 5.1 System Boundary / システム境界

**English**
The SmartChecker / i-Checker system consists of a Host PC, a Raspberry Pi acting as a HIL agent, and an external inverter (INV).
The inverter itself is outside the system boundary.

**日本語**
SmartChecker / i-Checker システムは、Host PC、HIL エージェントとして動作する Raspberry Pi、および外部のインバータ（INV）から構成される。
インバータ自体はシステム境界の外側に位置付ける。
```mermaid
flowchart LR
%% System Boundary Diagram (logical)


subgraph SYS[SmartChecker / i-Checker System Boundary]
direction LR
Host[Host PC
(GUI + Command Sender)]
RPi[Raspberry Pi
(HIL Agent / Mediator)]
end


INV[Inverter (INV)
(Outside Boundary)]


Host -->|Route-A: Operational Commands/Status| RPi
RPi -->|Control + Signal I/O| INV
Host -.->|Route-B: Direct Modbus (Exception)| INV


%% Notes
classDef boundary fill:#f7f7f7,stroke:#666,stroke-width:1px;
class SYS boundary;
```
---

### 5.2 Major Components and Responsibilities / 主要コンポーネントと責務

#### Host PC

* **English:** Provides GUI, issues commands, visualizes status and logs. No direct hardware access is assumed.
* **日本語:** GUI 提供、コマンド発行、状態・ログの可視化を担う。原則としてハードウェア直接アクセスは行わない。

#### Raspberry Pi (RPi)

* **English:** Mediates operational control, enforces validation and safety rules, performs signal I/O, and records evidence.
* **日本語:** 運用制御の仲介、妥当性・安全性ルールの適用、信号 I/O、証跡記録を担う。

#### Inverter (INV)

* **English:** Device under test, controlled and observed via communication and signal interfaces.
* **日本語:** 試験対象装置。通信および信号インタフェースを通じて制御・監視される。

---

## 6. Routing and Control Policy / 経路および制御方針

### 6.1 Operational Route (Route-A)

**English**
The primary operational control route shall be:

Host PC → Raspberry Pi → Inverter

All normal control, HIL scenarios, and automated tests shall use this route.

**日本語**
通常運用時の主経路は以下とする。

Host PC → Raspberry Pi → インバータ

通常の制御、HIL シナリオ、自動試験はすべて本経路を使用しなければならない。

---

### 6.2 Exception Route (Route-B: Direct Modbus)

**English**
A dedicated exception route is permitted for diagnostic, commissioning, and maintenance purposes only:

Host PC → Inverter (Direct Modbus)

This route shall comply with Constitution C-ARCH-03 and shall not interfere with Route-A.

**日本語**
例外として、診断・コミッショニング・保守用途に限定し、以下の専用経路を許容する。

Host PC → インバータ（直接 Modbus）

本経路は Constitution C-ARCH-03 に準拠し、Route-A に干渉してはならない。

---

## 7. Interaction and Signal Model / 相互作用および信号モデル

**English**
Interaction between Raspberry Pi and inverter is categorized as:

* Communication-based control
* Digital signals
* Analog signals (measurement and reference emulation)
* Pseudo-analog signals (e.g., thermistor emulation)

Each category is treated as a first-class interface concept at the architectural level.

**日本語**
Raspberry Pi とインバータ間の相互作用は以下のカテゴリに分類される。

* 通信による制御
* デジタル信号
* アナログ信号（計測および基準入力模擬）
* 疑似アナログ信号（例：サーミスタ模擬）

各カテゴリは、アーキテクチャレベルで独立したインタフェース概念として扱う。

---

## 8. Repository and Layering Model / リポジトリおよび層構造モデル

**English**
All software artifacts are managed within a single repository, with strict logical separation between:

* Host PC software
* Raspberry Pi software
* Shared protocol and data definitions

Layering rules prohibit hardware-specific details from propagating into upper layers.

**日本語**
すべてのソフトウェア成果物は単一リポジトリで管理されるが、以下を厳密に論理分離する。

* PC 側ソフトウェア
* Raspberry Pi 側ソフトウェア
* 共有プロトコルおよびデータ定義

ハードウェア依存情報が上位層へ漏洩することを層構造ルールにより禁止する。

---

## 9. Safety, Determinism, and Failure Principles / 安全・決定論・障害時原則

**English**

* Stop commands have absolute priority over non-stop commands.
* Loss of communication shall result in a defined safe state.
* Exception routes shall never compromise operational safety or determinism.

**日本語**

* 停止コマンドは他のすべてのコマンドより絶対的に優先される。
* 通信断発生時は、定義された安全状態へ遷移しなければならない。
* 例外経路は、運用上の安全性および決定論性を損なってはならない。

---

## 10. Traceability and Compliance / トレーサビリティと準拠

**English**
This design is traceable to the following requirement groups:

* SC-REQ-000 (End-to-End Command Routing)
* SC-REQ-005 (Single Repository Governance)
* SC-REQ-MB-* (Direct Modbus Access)
* SC-REQ-SIG-* (Signal Interface Requirements)

All component-level designs shall reference this document.

**日本語**
本設計は、以下の要求仕様群とトレーサブルである。

* SC-REQ-000（エンドツーエンドのコマンド伝達）
* SC-REQ-005（単一リポジトリ統治）
* SC-REQ-MB-*（直接 Modbus アクセス）
* SC-REQ-SIG-*（信号インタフェース要求）

すべてのコンポーネント設計は、本書を参照しなければならない。

---

## 11. Change Policy / 変更方針

**English**
Changes to this document require architectural review and shall follow the amendment policy defined in the Constitution.

**日本語**
本書の変更はアーキテクチャレビューを必須とし、Constitution に定義された改訂ポリシーに従わなければならない。
