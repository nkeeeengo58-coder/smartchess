# SmartChecker Project Constitution / プロジェクト憲章
※ 本章は説明目的であり、条文（C-xxx）としての拘束力は持たない。
日本語 (以下本書) と English を併記する形式で記載する。

## 目的 / Purpose
※ 本章は説明目的であり、条文（C-xxx）としての拘束力は持たない。
本憲章は、Raspberry Pi 5 上で動作する 3 相交流電圧型インバータ向け HIL（Hardware-in-the-Loop）テストベンチ「SmartChecker/i-checker」を設計・実装するための開発上位規約である。 SmartChecker プロジェクトにおいて、設計・実装・検証・保守を行う際に **必ず遵守すべき不変ルール** を定義する。

本憲章は、以下の公式文書に定義された内容を上位根拠とする。

- Draft_251211_VGI-A25XX-XX_Rev0_i-Checker_Software要求仕様書.pdf
- i-Checker 基本設計書（D1）
- 展開接続図（D2）

本憲章は「設計判断」ではなく、
**設計・実装の自由度を拘束する最低限の掟**を定義するものである。

This constitution defines the high-level rules and requirements for designing and implementing SmartChecker — a 3-phase voltage-source inverter HIL test bench running on Raspberry Pi 5.

要件（ハイレベル）:
- リアルタイム性を最重視したアーキテクチャ
- Python モジュール群による高凝集・疎結合な構造
- この文書は `design.md`, `api.md`, `test-plan.md`, `release-notes.md` のトップレベル参照として振る舞う

## 前提 / Assumptions
※ 本章は説明目的であり、条文（C-xxx）としての拘束力は持たない。
- 実装言語: Python のみ
- 実行環境: Raspberry Pi 5（Linux）。ただし将来、ラズパイ変更時はHardware & Bus Invariants の再定義を許容する。
- GUI: Raspberry Pi 上で動作するローカル GUI（Tkinter）に加え、PC 上で操作/可視化するための Tkinter ベースのコントロールパネルを想定する。プロトタイプ段階では Matplotlib を用いた波形表示を採用
- 接続対象インバータ: Yaskawa (安川電機) GA700 を想定する。具体的な物理インターフェース（例: Modbus-RTU/RS-485、アナログ入出力、DI/DO）は設計フェーズで確定する。
- AD/DA ボード: 高精度（High-precision）AD/DA ボードを使用することを前提とする。初期目標値の例: アナログ精度 ±0.01% 程度、サンプリング/更新レートは設計段階で確定する。
- GPIO とインターフェース: Raspberry Pi 5 の汎用 GPIO ピン数が多数のアナログチャネルや外部デバイスに対して不足するため、AD/DA や多チャネル周辺機器との接続は SPI（Serial Peripheral Interface）ベースのボードを基本採用する。足りない GPIO は SPI 接続の IO エクスパンダ（例: Microchip MCP23S17 等）で拡張して制御する方針とする。必要に応じて I2C や UART（Modbus-RTU/RS-485）を併用する。
- Raspberry Pi のピン番号の確定: ハードウェア設計・仕様作成フェーズにおいて、GPIO/ピン割当（デジタル入出力、アナログチャネル、SPI チャネル割当、RS-485 用 UART ピン等）の最終ピン番号を確定し、`docs/pinout.md` と `config/pinout.yaml`（リポジトリ内）を単一のソース・オブ・トゥルース（SoT）として管理する。ピン割当は設計ロック後に変更しない運用とする（変更時は PR とトレーサビリティを必須とする）。

## C-GEN-01 Scope / 適用範囲

### In-scope（対象）
1. V/f 制御に従う 3 相パルス電圧の模擬生成（DAC または PWM + LPF を前提）
2. 簡易モータモデルまたはルックアップに基づく 3 相電流の擬似生成、表示
3. 3相インバータ I/O（DA/PWM 出力、AD サンプリング、DI/DO）
4. THM、DI/DO の手動・スクリプト制御（GUI 及びスクリプト API）
5. V/f プロファイル定義、ランプ・スイープ、CSV ログ、Matplotlib ベースの波形可視化
6. Host PC（GUI）ソフトウェア
7. SPI / I2C / UART / GPIO を用いたすべての制御・模擬機能
8. 出荷試験（FCT）およびシステム試験

### Out-of-scope（対象外）
- 高精度なモータ物理シミュレーション
- 実機インバータの完全な保護制御ロジック（本ツールは評価目的）
- Python 単独で達成が困難なハードリアルタイム制御（必要時は別プロセス/専用 MCU を想定）

## C-SoT-01 Sources of Truth（SoT）
以下の文書は **Single Source of Truth（正本）** とする。

1. Draft_251211_VGI-A25XX-XX_Rev0_i-Checker_Software要求仕様書.pdf
2. 展開接続図（D2）
3. pin assignment / pinout 定義（md / yaml）
4. 本 Constitution

矛盾が生じた場合は、**上位に位置する文書を優先**する。矛盾が生じた場合は、Issue または Pull Request として記録し、プロジェクトオーナーまたは設計責任者の判断により修正を行う。

## C-SoT-02 SoT / 非 SoT 区分
本プロジェクトでは、以下の文書・成果物について「正本（Single Source of Truth）」と「参照用成果物（非 SoT）」を明確に区別する。

### SoT（正本）
| 種別 | ファイル / 成果物 | 役割 |
|---|---|---|
| 要求仕様 | Draft_251211_VGI-A25XX-XX_Rev0_i-Checker_Software要求仕様書.pdf | システムが満たすべき上位要求の正本 |
| 憲章 | docs/constitution.md | 不変ルール・統治規約の正本 |
| 接続設計 | docs/02_design/architecture/d2_connection_diagram.md | ハードウェア接続・バス構成の正本 |
| ピン定義 | docs/pinout.md<br>config/pinout.yaml | GPIO / SPI / I2C / UART 割当の正本 |
| 要求定義 | docs/01_requirements/** | REQ / NFR の正本 |
| 試験定義 | docs/tests/** | Test ID・試験内容の正本 |

### 非 SoT（参照用成果物）
| 種別 | ファイル / 成果物 | 位置づけ |
|---|---|---|
| 図（生成物） | draw.io 図、PNG、SVG | SoT から生成された可視化成果物 |
| Mermaid 図 | ```mermaid``` ブロック | SoT の表現手段（修正は SoT 側） |
| API 説明書 | docs/api/api.md | openapi.yaml から生成・補足する説明文書 |
| HTML / PDF | 自動生成ドキュメント | 配布・閲覧用成果物 |
| CI レポート | JUnit XML、HTML レポート | 実行結果の記録 |
| README | README.md | 導線・概要説明用 |

## C-HW-01 Hardware & Bus Invariants
### バス役割の固定
- 以下のバス構成は不変とする。
  - SPI0  
    - LUNA 基板向けアナログ出力（DAC）専用
  - SPI1  
    - GAIA 基板向け MFAI / MFAO（DAC + ADC）
  - I2C0  
    - PWM / Digital Output 用 IO Expander
  - I2C1  
    - Digital Input / MFDI 用 IO Expander
  - UART0  
    - RS-485（MEMOBUS/Modbus）
  - GPIO22  
    - PW_EN（電源リセット）

  これらの用途を入れ替えてはならない。

- GPIO 番号、SPI/I2C/UART の物理情報を HAL 以外の層で直接参照することを禁止する。


---

### C-HW-02 Chip Select / Interrupt
- SPI の Chip Select は機能単位で分離されなければならない。
- IO Expander の割り込み線（IRQ）は必ず使用する。
- ポーリングのみの実装は禁止する。

---

### C-HW-03 Signal Polarity
- IO Expander の bit 配置は固定とする。
- 信号の ON/OFF 論理極性は要求仕様書に従う。
- 極性をソフトウェア都合で反転してはならない。

---

## C-ELE-01 Electrical & Timing Constraints
- SPI / I2C / UART の周期・ボーレートは、要求仕様書で規定された値を下回ってはならない。
- 割り込み周期・制御周期はリアルタイム性を阻害しない設計とする。
- 実機配線・ノイズ条件を考慮し、安全側で設計すること。
- 本章の要件は憲章レベルの代表例であり、正式な要求定義の追加・変更は requirements 文書群で管理する。


### C-SoT-03 SoT 運用ルール
- 非 SoT 成果物を直接修正してはならない。
- 修正が必要な場合は、必ず対応する SoT を修正し、再生成する。
- SoT と非 SoT の内容に矛盾がある場合、SoT を正とする。


## 要件（Requirements）
※ 本章は説明目的であり、条文（C-xxx）としての拘束力は持たない。
本章の要件は憲章レベルの代表例であり、正式な要求定義の追加・変更は requirements 文書群で管理する。

### 機能要件（例）
- SC-REQ-000: V/f プロファイルの作成・保存・適用機能（対応テスト: SC-TST-000）
- SC-REQ-001: 3 相パルス電圧の出力（DA または PWM + LPF）（対応テスト: SC-TST-001）
- SC-REQ-002: 波形のリアルタイム表示（Matplotlib）および CSV ログ出力（対応テスト: SC-TST-002）

### 非機能要件（SC-NFR-###）
- SC-NFR-000 (Real-time: DAC/PWM 更新周期): 25 µs ±5 µs (40 kHz)（SPI_IOC_MESSAGE バッチ転送＋ビジーウェイトタイマで実現。許容範囲を超える場合は専用ハード/RT プロセスへオフロード）
- SC-NFR-001 (Sampling latency): AD サンプリングからアプリケーション層反映まで 500 µs 以下（±100 µs）
- SC-NFR-002 (GUI responsiveness): ユーザー操作から反応まで 100 ms 以下（典型）
- SC-NFR-003 (Logging resolution): タイムスタンプ精度 1 µs（CSV 記録。ハード側の制約で緩和必要時は明示）
- SC-NFR-004 (Extensibility): 新チャネル追加時のモジュール再設計は最小限（変更ファイル数: ≤ 3 を目安）
- SC-NFR-005 (Reliability): 連続稼働 72 時間以内での致命的クラッシュ率 < 0.1%（実運用評価後に確定）

数値は初期値であり、設計フェーズで検証・調整する。

## C-ARCH-01 Layered Architecture
高レベルのレイヤ構成（クリーンアーキテクチャに近い分離）:

- GUI 層 (Tkinter + Matplotlib)
  - 目的: ユーザー操作、プロファイル管理、波形表示
- Application Service 層
  - 目的: V/f プロファイル管理、ランタイム制御、シーケンス実行
- Hardware Abstraction Layer (HAL)
  - 目的: DAC/PWM/ADC/DI/DO/THM への抽象化されたインターフェースを提供
  - API 例: init(), write_ch(ch, value), write3(values), read_adc(ch), set_dio(pin, state)
  - 物理伝送の想定: ADC/DAC などの高精度アナログ入出力は SPI ベースの高精度 AD/DA ボードを使用する想定。インバータや PLC などのシリアル通信は Modbus-RTU over RS-485 を想定するが、設計段階で最終調整を行う。
  - GPIO のピン数制約を考慮し、複数チャネルや高サンプルレートが必要な入出力は SPI 経由のデバイスを優先して使用する（例: SPI ADC/DAC チップ、外付けデータ収集ボード）。
  - IO 拡張: Raspberry Pi の GPIO が不足する箇所については SPI 接続の IO エクスパンダ（例: MCP23S17）で拡張する運用とし、HAL ではエクスパンダを透過的に扱える抽象 API（例: set_gpio_expander(pin, state) / read_gpio_expander(pin)）を用意する。
- Utilities
  - ロガー、設定管理、ユーティリティ関数

設計原則:
- 高凝集・疎結合を徹底する
- 依存方向は外側 → 内側（GUI は Application を参照、Application は HAL インターフェースを参照）
- 各モジュールは "目的・責務・非責務" をヘッダコメントで明記する

## C-ARCH-02 Repository Structure Policy / リポジトリ構成方針

**English**  
The SmartChecker / i-Checker project shall manage the following software
components within a single repository:

- Host PC software, including the graphical user interface (GUI) and
  command transmission logic.
- Raspberry Pi software, including command reception, validation, and
  inverter control.

The repository structure shall logically separate host-side software and
Raspberry Pi–side software to prevent unintended dependency coupling.

**日本語**
SmartChecker / i-Checker プロジェクトでは、以下のソフトウェア構成要素を**単一のリポジトリ内で管理しなければならない。**

- グラフィカルユーザインタフェース（GUI）およびコマンド送信処理を含む PC 側ソフトウェア
- コマンド受信・検証およびインバータ制御を含む Raspberry Pi 側ソフトウェア

リポジトリ構成は、PC 側ソフトウェアと Raspberry Pi 側ソフトウェアを**論理的に分離**し、意図しない依存関係の混入を防止しなければならない。

**Rationale / 理由**
Managing both host PC and Raspberry Pi software within a single repository ensures end-to-end traceability across requirements, design, implementation, and verification, while logical separation preserves maintainability and deployment flexibility.

PC 側および Raspberry Pi 側のソフトウェアを単一のリポジトリで管理することにより、要求・設計・実装・検証にわたるエンドツーエンドのトレーサビリティを確保できる。一方で、論理的な分離を行うことで、保守性およびデプロイの柔軟性を維持することができる。

## C-ARCH-03 Direct Host-to-Inverter Access Exception / Host→インバータ直接アクセス例外

**English**
As a principle, the Host PC shall not access the inverter interfaces directly and
all operational control shall be mediated by the Raspberry Pi.
However, a dedicated and separate route for Host-to-inverter Modbus access may be allowed
for diagnostic/commissioning purposes only, provided that:

- It is logically and physically separated from the Raspberry Pi mediated route.
- Its purpose, enable/disable conditions, and operational limitations are documented.
- Traceability (who/when/what) is preserved in logs and reports.
- Safety and stop priority are not compromised.

**日本語**
原則として Host PC はインバータIFへ直接アクセスしてはならず、運用上の制御は Raspberry Pi が仲介しなければならない。
ただし、診断・コミッショニング目的に限り、Host→インバータの Modbus 直接アクセス用の専用かつ別ルートを例外として許容してよい。
その場合、以下を満たさなければならない。

- Raspberry Pi 仲介ルートと論理的・物理的に分離されていること
- 用途、許可条件（有効化/無効化）、制約が文書化されていること
- ログ/レポートにより「誰が・いつ・何を」実施したか追跡できること
- 安全性および停止優先が損なわれないこと


## C-DOC-01 ドキュメント & コーディング規約
- 全関数先頭に英語の Doxygen 形式コメントを必須とする（概要、前提、引数、戻り値、例外、RT 注意点）
- 主要箇所に日本語の行コメント補足を許容
- Markdown 文書は日本語と英語を併記。章構成は「目的 → 前提 → 要件 → 設計 → 検証 → 結論 → 付録」
- H1 は文書タイトルに 1 回のみ。深さは H2～H3 まで。
- 数値は必ず単位と許容誤差を付す。
 - 単体試験（Unit tests）: すべての新規コード/モジュールには単体試験を必須とする。推奨テストフレームワークは `pytest`。単体試験は CI で自動実行されることを前提とし、カバレッジ目標（初期値: 80%）を定めることを推奨する。
 - 試験結果レポート: 単体試験実行後、JUnit XML または Markdown 形式の試験結果レポートを作成し、PR に添付するか `reports/unit/` に保存してトレーサビリティを確保すること。レポートには実行日時、環境（Python バージョン、依存パッケージ）、テスト対象モジュール、合否サマリを必ず含める。

## C-TRC-01 トレーサビリティ・ID ポリシー
- 機能要件: SC-REQ-###
- 非機能要件: SC-NFR-###
- 設計項目: SC-DES-###
- テストケース: SC-TST-###
- プロセス/運用: SC-PROC-###

採番範囲（本プロジェクトの初期割当）:
- SC-REQ-000 ～ SC-REQ-049
- SC-NFR-000 ～ SC-NFR-049
- SC-PROC-000 ～ SC-PROC-049

各要件には必ず対応テスト ID を付記し、付録に要件⇄テストのトレーサビリティ表雛形を掲載する。

## C-CHG-02 変更管理 / Git & PR ルール
- コミット粒度: 章単位・モジュール単位でわかりやすく
- コミットメッセージ: `SC-###: 要点（<=72 文字）`
- PR テンプレ必須項目:
  - Purpose / 目的
  - Changes / 変更点
  - Alternatives considered / 代替案
  - Real-time & memory impact / RT・メモリ影響（定量）
  - Test results / テスト結果
  - Risks & mitigations / リスクと緩和策

## C-PROC-01 生成 AI 利用ポリシー
- 各プロンプトに以下を含めること:
  - 対象文書種別（design/api/test-plan/release-notes 等）
  - 目的
  - 出力先ファイル名
  - 必要セクション
  - Trace ID 採番範囲

- プロンプト例:
  `/docs/api.md に HAL-DAC の API 仕様を作成。範囲は SC-API-200〜249。関数は init / write_ch / write3。各関数に 前提 / 引数 / 戻り / エラー / RT 注意 / 使用例 を含める。`

## C-VER-01 検証ポリシー
- 各機能要件に対応するテストケース（SC-TST-###）を用意する。例:
  - SC-TST-000: V/f プロファイル読み込み・保存・適用の正常系/異常系
  - SC-TST-001: PWM→LPF→DA 出力の周波数応答確認
  - SC-TST-002: 波形表示と CSV ログの時間整合性

- ベンチマーク方法: リアルタイム NFR（更新周期・遅延）を測定する専用テストハーネスを用意し、結果を `test-plan.md` に記録する。

- 単体試験の運用: 各モジュールに対して単体試験（SC-TST-###）を用意し、テスト実行ログと結果レポートを `reports/unit/` に保存する。単体試験は PR の一部として実行・添付し、CI（例: GitHub Actions）で成功することをマージ条件とする。

### 結合試験（Integration tests）運用方針

- 目的: HAL・デバイス・アプリケーション層が統合された状態での E2E（end-to-end）検証を行い、HIL（Hardware-in-the-Loop）シナリオやインターフェース相互作用を確認する。
- 結合試験の識別子: SC-TST-100 〜 SC-TST-149 を結合試験用に予約する（例: SC-TST-100 は HIL: V/f 出力から計測までの E2E 検証）。
- テスト実装とフレームワーク: 推奨フレームワークは `pytest` を拡張して `@pytest.mark.integration` マーカーを使用する。結合試験は単体試験より長時間かつハードウェア依存性が高いため、モック版と実機版の両方を用意することを推奨する。
- 実行環境と前提: 結合試験はハードウェアベンチ（Raspberry Pi + AD/DA ボード + GA700 等）上での実行を前提とする。CI 上での自動化はハードウェアアクセスが可能なランナー（オンプレのラボランナー等）を用いる。または、ハードウェアをエミュレートするソフトウェアフェイク環境での実行を許可するが、HIL シナリオは実機での最終確認を義務付ける。
- レポートと保存: 実行後のレポートは JUnit XML（CI 連携）および Markdown 形式で `reports/integration/` に保存する。レポートには以下を含めること:
  - 実行日時、実行者/実行環境（ランナー名、OS、Python バージョン、依存パッケージバージョン）
  - ハードウェア情報（Raspberry Pi シリアル、AD/DA ボード型番、IO エクスパンダ型番、接続ケーブル、電源条件）
  - テスト対象（SC-TST-### ID、テスト名、関連要件 ID）
  - 合否サマリ、ログの格納場所、測定データ（CSV 等）へのリンク
- CI と運用ルール: 結合試験は単体試験とは異なり、常に CI 上で自動実行する必要はない（ハード依存のため）。ただし、ハードウェア対応のラボランナーがある場合は CI で定期実行し、失敗時は直ちにアラートを上げる運用とする。PR でハードウェア関連の変更を加える場合は、対応する結合試験を実行し、`reports/integration/` にレポートを添付することを強く推奨する。

### 結合試験のトレーサビリティ

- 各結合試験ケースには必ず関連する要件 ID（SC-REQ-### / SC-NFR-###）を紐付け、付録のトレーサビリティ表に記録する。付録には結合試験→要件→試験データの参照列を設ける。

### システム試験（System tests）と変更由来の試験項目管理

- 目的: 変更・追加（設計/仕様/実装）に起因する影響範囲を網羅的に検証するため、システムレベルの試験項目を変更時に自動的にリストアップし、ドキュメント化・実行する運用を定める。
- 試験 ID 範囲: SC-TST-200 〜 SC-TST-249 をシステム試験用に予約する。
- 必要ドキュメント: すべてのシステム試験項目は `docs/system-tests.md` に一覧で管理する。各項目は以下のカラムを必須とする:
  - Test ID (SC-TST-200...)
  - Title
  - Purpose / 目的（変更・追加のどの内容に由来するかを明記）
  - Preconditions / 前提（必要なハードウェア、ソフトウェア状態、ピン割当など）
  - Steps / 手順（再現性のある手順）
  - Expected result / 期待結果（合否判断基準を明示）
  - Test data / 測定データの格納場所（CSV 等）
  - Related change / 変更 PR または仕様 ID（リンク）
  - Related requirement IDs（SC-REQ-### / SC-NFR-###）
  - Owner / 担当者
  - Pass/Fail / 結果
  - Notes / 備考
- 運用ルール:
  - 変更・追加（新しい PR を作成する際）は、必ず影響範囲に応じたシステム試験項目の作成または既存項目の更新を行い、`docs/system-tests.md` を更新すること。PR には更新した/追加した Test ID を明示する。
  - システム試験の実行結果レポートは `reports/system/` に保存する。フォーマットは Markdown の人間可読版と、CI 連携用に JUnit XML を並記することを推奨する。
  - システム試験は HIL シナリオを含むため、物理ハードウェアでの実行が原則である。CI 実行はハードウェア対応ランナーがある場合に限定する。エミュレーションで実行した場合は、必ず実機での最終確認を行う。
  - 付録のトレーサビリティ表には「変更(PR) → システム試験 ID → 要件 ID → レポート場所」を記録するカラムを設ける。

## C-CHG-01 Amendment Policy / 改訂ポリシー

本憲章に記載された以下の章は「原則不変」とする。
- Hardware & Bus Invariants
- Sources of Truth
- Traceability Rules

数値・閾値・性能目標（NFR）は、設計検証結果に基づき改訂可能とする。
ただし改訂時は必ず変更理由・影響範囲・代替案を記録すること。

本憲章の改訂は、プロジェクトオーナーまたは指名された設計責任者の承認を必須とする。

## 結論 / Conclusion
※ 本章は説明目的であり、条文（C-xxx）としての拘束力は持たない。
本憲章は SmartChecker / i-Checker プロジェクトにおける設計品質・保守性・監査耐性を担保するための最上位ルールである。
数値・境界条件・実装手法は設計段階で検証し、必要に応じて **憲章そのものを更新する** ことを許容するが、更新は必ず正式な変更手続きを経て行わなければならない。

This constitution establishes the baseline and invariant rules for the SmartChecker / i-Checker project. All designs, implementations, and tests must comply with this constitution to ensure consistency, traceability,and long-term maintainability.

## 付録 / Appendices
※ 本章は説明目的であり、条文（C-xxx）としての拘束力は持たない。
### A. DFD（Data Flow Diagram）テキスト仕様

Nodes:
- GUI (Tkinter)
- Application core (V/f profile manager, run controller)
- Hardware abstraction (DAC/PWM, ADC, DI/DO, THM)
- Logger (CSV)
- Plotter (Matplotlib)
- External 3-phase inverter / measurement devices

Data flows (簡易表記):
- GUI -> Application core: commands, presets, start/stop
- Application core -> HAL: output commands, sampling requests
- HAL -> Application core: sampled voltages/currents, DI status, faults
- Application core -> Logger/Plotter: time-stamped measurements and states

### B. トレーサビリティ表（雛形）

| 要件 ID | 要約 | 対応テスト ID |
|---------|------|---------------|
| SC-REQ-000 | V/f プロファイル機能 | SC-TST-000 |
| SC-REQ-001 | 3相出力（DA/PWM） | SC-TST-001 |

---

作業の次の推奨ステップ:
1. `/docs/design.md` 用プロンプト作成（HAL の詳細を先に固める）
2. `api.md` に HAL インターフェースの初期仕様を定義
3. `test-plan.md` に NFR 測定手順とベンチマークハーネスを設計


---

（本ファイルは初版。各数値・閾値は設計フェーズでの検証により確定する。）
