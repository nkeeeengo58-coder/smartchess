# Non-Functional Requirements (NFR) / 非機能要求仕様

---

## 1. Scope / 適用範囲

**English**  
This document defines non-functional requirements for performance, reliability, and maintainability.

**日本語**  
本書は性能、信頼性、保守性に関する非機能要求（NFR）を定義する。

---

## 2. Principles / 原則

- Constitution: C-ELE-01, C-DOC-01, C-VER-01, C-TRC-01, C-CHG-01

---

## 3. NFR Requirements / NFR 要求

### SC-NFR-000 Command Latency Target / コマンド遅延目標

**Statement (English)**  
The system shall define and measure end-to-end command latency from Host PC to inverter, and shall record results as part of verification.

**要求内容（日本語）**  
システムは Host PC からインバータまでのエンドツーエンド遅延を定義・測定し、検証結果として記録しなければならない。

**Derived from / 根拠**  
- Constitution: C-ELE-01, C-VER-01

**Verification / 検証方法**  
Measured by a dedicated benchmark method defined in test plan.

---

### SC-NFR-001 Deterministic Update Capability / 決定論的更新能力

**Statement (English)**  
The system shall measure timing jitter relevant to waveform generation and shall document whether it meets the project’s acceptance criteria.

**要求内容（日本語）**  
システムは波形生成に関係するジッタを測定し、受入基準への適合性を文書化しなければならない。

**Derived from / 根拠**  
- Constitution: C-ELE-01

---

### SC-NFR-002 Reliability of Logging / ログ信頼性

**Statement (English)**  
The system shall ensure test evidence (logs/results) is persisted in a reproducible and traceable manner.

**要求内容（日本語）**  
システムは試験証跡（ログ/結果）を再現可能かつ追跡可能な形で保存しなければならない。

**Derived from / 根拠**  
- Constitution: C-TRC-01

---

### SC-NFR-003 Maintainability / 保守性

**Statement (English)**  
The project shall maintain logical separation between host-side and Raspberry Pi–side dependencies.

**要求内容（日本語）**  
プロジェクトは PC 側と Raspberry Pi 側の依存関係を論理的に分離して維持しなければならない。

**Derived from / 根拠**  
- Constitution: C-ARCH-02

---

### SC-NFR-004 Documentation Consistency / 文書整合性

**Statement (English)**  
Project documentation shall be updated together with code changes that affect behavior or interfaces.

**要求内容（日本語）**  
振る舞いやインタフェースに影響するコード変更に対して、プロジェクト文書は同時に更新されなければならない。

**Derived from / 根拠**  
- Constitution: C-DOC-01, C-CHG-02

---

## 4. Notes / 補足

**English**  
Numeric thresholds may be refined during design verification according to the amendment policy.

**日本語**  
数値閾値は改訂ポリシーに従い、設計検証により確定・改訂してよい。
