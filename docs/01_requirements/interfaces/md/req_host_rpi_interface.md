# Host PC ↔ Raspberry Pi Interface Requirements
# Host PC ↔ Raspberry Pi インタフェース要求仕様

---

## 1. Scope / 適用範囲

**English**  
This document defines requirements for the Host PC to Raspberry Pi command interface,
including command/response behavior, versioning, and robustness.

**日本語**  
本書は Host PC ↔ Raspberry Pi 間のコマンドインタフェース要求を定義する。
コマンド/応答、バージョン、堅牢性を対象とする。

---

## 2. Derived Principles / 上位原則

- Constitution: C-SoT-01, C-SoT-02, C-ARCH-01, C-ARCH-03, C-TRC-01, C-DOC-01

---

## 3. Interface Model / インタフェースモデル

**English**  
The interface is modeled as request/response with optional asynchronous status updates.

**日本語**  
本インタフェースは要求/応答モデル（必要に応じて非同期状態通知）として扱う。

---

## 4. Requirements / 要求

### SC-REQ-010 Command Envelope / コマンド共通形式

**Statement (English)**  
All commands shall include a command identifier, protocol version, and a correlation identifier.

**要求内容（日本語）**  
すべてのコマンドはコマンド識別子、プロトコルバージョン、相関IDを含めなければならない。

**Derived from / 根拠**  
- Constitution: C-TRC-01, C-SoT-01

**Rationale / 理由**  
To support traceability and reliable matching of responses.

**Verification / 検証方法**  
Unit/integration tests shall validate required fields exist for representative commands.

---

### SC-REQ-011 Response Envelope / 応答共通形式

**Statement (English)**  
All responses shall include correlation identifier, result status (success/failure), and error details when failed.

**要求内容（日本語）**  
すべての応答は相関ID、結果状態（成功/失敗）、失敗時のエラー詳細を含めなければならない。

**Derived from / 根拠**  
- Constitution: C-TRC-01

---

### SC-REQ-012 Idempotency Policy / 冪等性ポリシー

**Statement (English)**  
The interface shall define whether each command is idempotent and shall behave accordingly on retries.

**要求内容（日本語）**  
本インタフェースは各コマンドの冪等性を定義し、再送時にその定義どおりに振る舞わなければならない。

**Derived from / 根拠**  
- Constitution: C-DOC-01, C-VER-01

**Rationale / 理由**  
To prevent unintended repeated operations in transient network failures.

---

### SC-REQ-013 Timeout Handling / タイムアウト処理

**Statement (English)**  
The Host PC shall treat lack of response beyond a defined timeout as a failure and shall surface it as an error with context.

**要求内容（日本語）**  
Host PC は規定時間を超えて応答がない場合、それを失敗として扱い、文脈付きのエラーとして提示しなければならない。

**Derived from / 根拠**  
- Constitution: C-TRC-01

---

### SC-REQ-014 Backward Compatibility / 後方互換

**Statement (English)**  
The interface shall define compatibility rules across protocol versions and shall reject incompatible versions explicitly.

**要求内容（日本語）**  
本インタフェースはプロトコルバージョン間の互換性規則を定義し、非互換な場合は明示的に拒否しなければならない。

**Derived from / 根拠**  
- Constitution: C-SoT-01, C-DOC-01

---

### SC-REQ-015 Error Code Catalog / エラーコード体系

**Statement (English)**  
The interface shall define a catalog of error codes for common failures (validation, transport, inverter communication, internal).

**要求内容（日本語）**  
本インタフェースは代表的な失敗（妥当性、通信、インバータ通信、内部）に対するエラーコード体系を定義しなければならない。

**Derived from / 根拠**  
- Constitution: C-TRC-01

---

## 5. Notes / 補足

**English**  
Transport selection (HTTP, socket, etc.) is a design decision and not defined here.

**日本語**  
トランスポート（HTTP、ソケット等）の選定は設計事項であり、本書では定義しない。
