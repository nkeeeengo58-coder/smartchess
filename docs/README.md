 # docs フォルダ構成と各ファイルの目的

このファイルは `docs/` 配下の各フォルダと、各フォルダ内の主要ファイルの役割・目的を人が理解しやすいリスト形式でまとめたものです。

目的:
- 新しいコントリビュータやレビュアーが資料構成を素早く理解できるようにする。
- ドキュメント整理・保守の指針を明確にする。

---

## ルート (docs/)
- 役割: プロジェクトの仕様、設計、テスト、ツール情報などすべてのドキュメントを格納するトップレベルディレクトリ。
- 注意: 各サブディレクトリは主題別に分かれており、同種のファイルはサブフォルダ `md/`, `mmd/`, `yaml/`, `pdf/` などに集約されています。

---

## 各フォルダの説明（トップ順）

- `00_constitution/`
  - 役割: プロジェクトの根本的な要件書や憲章を置くフォルダ。
  - 主な中身:
    - `md/constitution.md` — 要求仕様の本文や概要（Markdown）。
    - `pdf/<...>.pdf` — 正式な要求仕様書（PDF、版管理されたドキュメント）。

- `01_requirements/`
  - 役割: システム要求（機能要件・インターフェース・非機能要件など）を格納。
  - 主な中身（サブフォルダ化）:
    - `interfaces/md/` — 各コンポーネント間インターフェース仕様（例: `req_rpi_inverter_interface.md`）
    - `logging/md/req_logging_trace.md` — ロギング/トレース要件
    - `NFR/md/req_nfr.md` — 非機能要件
    - `pin_assignment/md/req_pin_assignment.md` — ピン割当関連の要求
    - `system/md/req_system.md` — システムレベルの要求

- `02_specs/`
  - 役割: 画面や詳細仕様などのスペックを格納。
  - 主な中身:
    - `gui/md/specify.md` — GUI に関する仕様書

- `03_design/`
  - 役割: アーキテクチャ設計・モジュール設計などの設計ドキュメントを格納。
  - 主な中身:
    - `architecture/md/d2_connection_diagram.md` — 接続図の説明
    - `architecture/md/design_overview.md` — 設計概要
    - `host/md/design-host-gui.md` — ホスト GUI に関する設計

- `04_api/`
  - 役割: 外部/内部 API 仕様を格納。
  - 主な中身:
    - `md/api.md` — API の概要や使い方（Markdown）
    - `yaml/openapi.yaml` — OpenAPI 仕様ファイル（機械可読）

- `04_architecture/`
  - 役割: アーキテクチャ中心の図やシーケンス、補足テキストを格納するフォルダ。
  - 主な中身:
    - `md/d4_command_sequence_design.md` — シーケンス図に基づく詳細設計（Markdown）
    - `mmd/d4_command_sequences.mmd` — Mermaid ソース（シーケンス・図）
    - `txt/d4_command_sequence_discription.txt` — 図の補足説明（原稿・メモ）

- `04_implementation/`（空）
  - 役割候補: 実装に関するノートやコード生成物、設計と実装の差分メモを置く（現在は空）。

- `05_verification/`（空）
  - 役割候補: 検証計画、試験仕様、テスト報告書の保存場所（現在は空）。

- `06_test/`
  - 役割: テスト手順やシステムテストのレポートを格納。
  - 主な中身:
    - `system/md/system-tests.md` — システムテスト計画/手順/結果

- `07_tools/`
  - 役割: プロジェクトで用いるツール仕様や導入手順を格納。
  - 主な中身:
    - `md/tool_spec_current.md` — 現行ツールの仕様・手順

- `09_setup_rpi/`
  - 役割: Raspberry Pi 初期立ち上げ手順（PC通信まで）を格納。
  - 主な中身:
    - `rpi_bootstrap_full_guide.md` — 初期状態から通信確認までの完全手順
    - `flask_venv_offline_guide.md` — Flask と venv の基礎とオフライン運用の要点
    - `pc_rpi_startup_flow_offline.md` — オフライン時のPC/RPI起動シーケンス解説

- `08_troubleshooting/`
  - 役割: 障害対応手順、恒久対策、再発防止ランブックを格納。
  - 主な中身:
    - `md/rpi_offline_stability_runbook.md` — RPIオフライン運用時の再発防止手順

- `assets/`（空）
  - 役割候補: ドキュメントで参照する画像、アイコン、SVG などの静的資産を置く。

---

## ルート直下の補助ファイル
- `structure.mmd` — このドキュメント階層を可視化する Mermaid ソース（自動生成）。

---

## 管理上の推奨ルール（運用ガイド）
1. ファイルは可能な限りサブフォルダ `md/`, `mmd/`, `yaml/`, `pdf/`, `txt/` に分類する。
2. フォルダ名は人が理解しやすい命名を心がける（例: `md` → `markdown` に変更するオプションあり）。
3. 空フォルダは必要性が明確でない場合、定期的にクリーンアップを行う。
4. 図（Mermaid など）はソース（`.mmd`）とレンダリング結果（`.svg`）を両方保存する。
5. ドキュメント変更時は `docs/CHANGELOG.md` の更新を検討する（変更履歴が追いやすくなります）。

---

## 変更・出力オプション
必要があれば、このファイルを基に:
- `docs/structure.svg` のレンダリング出力を作成します。
- `md` を `markdown` 等にリネームするバッチ作業を実行します。どれを希望しますか？

---

作成日: 2025-12-21
