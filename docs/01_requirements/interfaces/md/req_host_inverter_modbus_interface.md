# Host PC ↔ Inverter Modbus Interface Requirements
# Host PC ↔ インバータ Modbus インタフェース要求仕様

---

## 1. Scope / 適用範囲

**English**  
This document defines requirements for a dedicated Modbus interface that allows the Host PC to access the inverter directly via a route separate from the Raspberry Pi mediated operational control path.

**日本語**  
本書は、Raspberry Pi 仲介の運用制御経路とは別の専用ルートにより、Host PC がインバータへ直接 Modbus アクセスを行うための要求を定義する。

---

## 2. References / 参照

- Constitution: `docs/constitution.md`
  - C-ARCH-03 (Direct Host-to-Inverter Access Exception)
  - C-TRC-01 (Traceability)
  - C-VER-01 (Verification Policy)

---

## 3. Purpose Limitation / 用途制限

**English**  
This interface is intended for diagnostic, commissioning, and maintenance purposes only and shall not be used for normal operational control.

**日本語**  
本インタフェースは、診断、コミッショニング、および保守目的のみに使用され、通常の運用制御には使用してはならない。

---

## 4. Requirements / 要求仕様

### SC-REQ-MB-001 Dedicated Modbus Route
### 専用 Modbus ルート

**Statement (English)**  
The system shall allow the Host PC to access the inverter via Modbus over a dedicated route that is logically and physically separated from the Raspberry Pi mediated path.

**要求内容（日本語）**  
システムは、Raspberry Pi 仲介経路とは論理的および物理的に分離された 専用ルートを用いて、Host PC が Modbus によインバータへアクセスできなければならない。

**Derived from**  
- Constitution: C-ARCH-03

---

### SC-REQ-MB-002 Enable / Disable Control
### 有効化・無効化制御

**Statement (English)**  
Direct Modbus access from the Host PC shall be disabled by default and shall be enabled only under explicitly defined conditions.

**要求内容（日本語）**  
Host PC からの直接 Modbus アクセスは、デフォルトでは無効とし、明示的に定義された条件下でのみ有効化されなければならない。

**Derived from**  
- Constitution: C-ARCH-03

---

### SC-REQ-MB-003 Operational Isolation
### 運用制御からの分離

**Statement (English)**  
The direct Modbus access path shall not interfere with, override, or bypass the Raspberry Pi mediated operational control and safety mechanisms.

**要求内容（日本語）**  
直接 Modbus アクセス経路は、Raspberry Pi 仲介の運用制御および安全機構に干渉、上書き、または迂回してはならない。

**Derived from**  
- Constitution: C-ARCH-03, C-HW-01

---

### SC-REQ-MB-004 Traceable Logging
### 追跡可能なログ

**Statement (English)**  
All Host-to-inverter Modbus access shall be logged with sufficient metadata to identify who accessed what and when.

**要求内容（日本語）**  
Host→インバータのすべての Modbus アクセスは、「誰が・いつ・何を」実行したかを識別可能な十分なメタデータとともに記録されなければならない。

**Derived from**  
- Constitution: C-TRC-01

---

### SC-REQ-MB-005 Explicit Error Reporting
### 明示的エラー報告

**Statement (English)**  
Failures in direct Modbus access shall be detected and reported to the Host PC using a defined error model.

**要求内容（日本語）**  
直接 Modbus アクセスにおける失敗は検出され、定義されたエラーモデルを用いて Host PC に報告されなければならない。

**Derived from**  
- Constitution: C-TRC-01

---

## 5. Notes / 補足

**English**  
This document defines WHAT is permitted for direct Modbus access.
HOW it is implemented is defined in design documents.

**日本語**  
本書は、直接 Modbus アクセスに関して「何が許容されるか（WHAT）」を定義する。
実装方法（HOW）は設計文書で定義する。
