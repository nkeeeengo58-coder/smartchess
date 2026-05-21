# Logging & Traceability Requirements / ロギング・トレーサビリティ要求仕様

---

## 1. Scope / 適用範囲

**English**  
This document defines requirements for logs, reports, and stored evidence to ensure auditability and traceability.

**日本語**  
本書は監査性とトレーサビリティを確保するため、ログ・レポート・保存証跡の要求を定義する。

---

## 2. References / 参照

- Constitution: C-TRC-01, C-DOC-01, C-CHG-02, C-VER-01
- System tests: `docs/tests/system/system-tests.md`

---

## 3. Requirements / 要求

### SC-REQ-030 Evidence Persistence / 証跡保存

**Statement (English)**  
The system shall persist test evidence (logs, reports, measurement data) in a defined location with consistent naming.

**要求内容（日本語）**  
システムは試験証跡（ログ、レポート、測定データ）を規定の場所に一貫した命名規則で保存しなければならない。

**Derived from / 根拠**  
- Constitution: C-TRC-01, C-VER-01

---

### SC-REQ-031 Mandatory Metadata / 必須メタデータ

**Statement (English)**  
Each test report shall include execution timestamp, environment details, target version identifiers, related Test ID(s), and related Requirement ID(s).

**要求内容（日本語）**  
各試験レポートは実行日時、環境情報、対象バージョン識別子、関連 Test ID、関連 Requirement ID を含めなければならない。

**Derived from / 根拠**  
- Constitution: C-TRC-01, C-DOC-01

---

### SC-REQ-032 Traceability Linkage / トレーサビリティ連携

**Statement (English)**  
Stored evidence shall be linkable to the originating change (PR/commit) and associated requirements/tests.

**要求内容（日本語）**  
保存された証跡は、起因となる変更（PR/commit）および関連する要求/試験にリンク可能でなければならない。

**Derived from / 根拠**  
- Constitution: C-CHG-02, C-TRC-01

---

### SC-REQ-033 Human-Readable and CI-Friendly Outputs / 人間可読＋CI連携

**Statement (English)**  
The project shall provide human-readable reports and CI-friendly machine-readable outputs when feasible.

**要求内容（日本語）**  
可能な範囲で、人間可読なレポートと CI 連携可能な機械可読出力を併記しなければならない。

**Derived from / 根拠**  
- Constitution: C-VER-01, C-DOC-01

---

## 4. Notes / 補足

**English**  
Exact directory names are defined in design/verification documents and may evolve as long as traceability is preserved.

**日本語**  
保存先ディレクトリ名の厳密な定義は設計・検証文書で行い、トレーサビリティを維持する限り変更してよい。
