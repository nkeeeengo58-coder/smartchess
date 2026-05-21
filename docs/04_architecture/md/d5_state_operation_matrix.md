# d5_state_operation_matrix.md
SmartChecker - State × Operation Matrix（状態×操作 許可表）

> 注記（スコープ） / Scope:
> - 本ドキュメントは主にローカル側の状態機械（UI アプリケーション、SineDacThread、DiBank）を対象とします。
> - This document primarily models the local state machines for the UI application, the SineDacThread worker, and the DiBank component.

## 1. 目的
本書は SmartChecker（Tkinter UI + SineDacThread）の状態機械（D5）に基づき、
「各状態でユーザー操作/API呼び出しが許可されるか」「実行時の副作用（遷移・動作）」を一覧化する。

- D4: 時系列（コマンドシーケンス）
- D5: 状態（ステートマシン）
- 本書: 状態×操作の許可表（運用・テスト・実装のブレ防止）

## 2. 対象コンポーネント
- UI: App（Tkinter）
- Worker: SineDacThread
- DI: DiBank（pending/actual）
- Capture: start_capture()/stop_capture() と CSV 保存/波形表示

## 3. 状態定義（要約）
本書では D5 の状態を、操作に影響する粒度で以下に整理する。

### 3.1 OUTPUT（出力制御）状態
- OUT_IDLE: 目標周波数=0（0V維持）
- OUT_RAMP_UP: RUN操作により 0→指令周波数へランプ中
- OUT_RUNNING: 指令周波数で定常運転
- OUT_RAMP_DOWN: STOP操作により 指令周波数→0へランプ中
- OUT_ERROR: 出力系が抑止される異常状態（将来拡張、現状は概念）

### 3.2 CAPTURE（取得）状態
- CAP_IDLE: 取得停止（データなし/前回保持のみ）
- CAP_CAPTURING: 取得中
- CAP_READY_TO_SHOW: stop_capture 済みで data が利用可能
- CAP_SAVING: CSV保存処理中（UI側）
- CAP_VIEWING: 波形表示ウィンドウ表示中
- CAP_ERROR: 保存/表示失敗

### 3.3 DI（デジタル出力）状態
- DI_IDLE: pending==actual（未変更）
- DI_PENDING: pending が変更されたが未反映
- DI_APPLIED: START/STOP で actual が更新され thread に送られた

### 3.4 VF（V/f）状態
- VF_ENABLED: V/f 有効（周波数に応じて vmax 自動）
- VF_DISABLED: V/f 無効（固定 vmax）

> 注: DI/VF/CAPTURE は OUTPUT と並列で動作するため、許可表は主に
> - OUTPUT状態別
> - CAPTURE状態別
> の2表に分け、DI/VFは補足ルールとして記載する。

---

## 4. 操作一覧（UI/内部API）
- O1: RUN（UI RUNボタン）
- O2: STOP（UI STOPボタン）
- O3: set_command(freq, acc)（RUN/STOP前提の入力反映）
- O4: toggle_vf(enable)（V/f 有効/無効チェック）
- O5: apply_vf_params(fbase, vbase, vboost)（V/f 反映ボタン）
- O6: set_vmax_fixed(vmax)（固定Vmax入力/スライダ、VF無効時のみ）
- O7: DI toggle（チェック操作：pending更新）
- O8: DI START（pending→actual反映、di_byte送信）
- O9: DI STOP（全OFF、di_byte=0送信）
- O10: capture_start（波形取得開始）
- O11: capture_stop_show（波形取得完了＋必要ならCSV保存＋表示）
- O12: csv_save（stop_show 内の自動保存、または表示範囲/全体保存）
- O13: app_close（ウィンドウ閉じる）

凡例：
- ✅ 許可（実行）
- ⚠️ 条件付き許可（条件あり/注意あり）
- 🚫 禁止（無効/無視/警告）
- → 遷移（状態が変わる）

---

## 5. OUTPUT 状態 × 操作 許可表

| OUTPUT状態 \ 操作 | O1 RUN | O2 STOP | O3 set_command | O4 toggle_vf | O5 apply_vf | O6 set_vmax_fixed |
|---|---|---|---|---|---|---|
| OUT_IDLE | ✅ → OUT_RAMP_UP（valid入力） | ✅（維持） | ⚠️ RUN/STOP経由で有効（UIでは内部） | ✅（即時反映） | ✅（即時反映） | ⚠️ VF_DISABLED時のみ |
| OUT_RAMP_UP | ✅（再指令でリターゲット） | ✅ → OUT_RAMP_DOWN | ⚠️ RUN/STOP経由で有効 | ✅ | ✅ | ⚠️ VF_DISABLED時のみ |
| OUT_RUNNING | ✅（再指令で周波数変更） | ✅ → OUT_RAMP_DOWN | ⚠️ RUN/STOP経由で有効 | ✅ | ✅ | ⚠️ VF_DISABLED時のみ |
| OUT_RAMP_DOWN | ✅ → OUT_RAMP_UP（再加速） | ✅（維持） | ⚠️ RUN/STOP経由で有効 | ✅ | ✅ | ⚠️ VF_DISABLED時のみ |
| OUT_ERROR | 🚫（復帰まで不可） | ⚠️（0V強制/復帰処理のみ） | 🚫 | ⚠️（復帰目的のみ） | ⚠️（復帰目的のみ） | ⚠️（復帰目的のみ） |

### 5.1 入力バリデーション（RUN/STOP 共通）
- freq: FREQ_MIN〜FREQ_MAX
- acc : ACC_MIN〜ACC_MAX
- 不正入力の場合：showerror を表示し、OUTPUT状態は維持（遷移なし）

### 5.2 実行時の副作用（OUTPUT）
- OUT_IDLE 以外で STOP を押した場合：
  - SineDacThread.stop() により target=0 へランプダウン
- eff_freq<=0 または enable_output==false の場合：
  - DAC 出力は 0V（code=0）へ強制

---

## 6. CAPTURE 状態 × 操作 許可表

| CAPTURE状態 \ 操作 | O10 capture_start | O11 capture_stop_show | O12 csv_save | 備考 |
|---|---|---|---|---|
| CAP_IDLE | ✅ → CAP_CAPTURING | 🚫（警告：データなし） | 🚫 | stop_showは「先に開始」警告 |
| CAP_CAPTURING | ⚠️ 方針選択（推奨: 再スタート=バッファクリア） | ✅ → CAP_READY_TO_SHOW | 🚫 | stop_captureでデータ確定 |
| CAP_READY_TO_SHOW | ✅ → CAP_CAPTURING（新規開始で上書き） | ✅ →（auto_save分岐） | ⚠️（表示後に保存も可） | data利用可能 |
| CAP_SAVING | 🚫（保存完了まで） | 🚫 | 🚫 | UIブロック方針（将来スレッド化可） |
| CAP_VIEWING | ✅ → CAP_CAPTURING（新規開始で上書き） | ⚠️（再表示は許可だが二重窓注意） | ✅（表示範囲/全体） | WavePlotWindow側保存も可 |
| CAP_ERROR | ✅ → CAP_CAPTURING | ⚠️（再試行） | ⚠️（再試行） | 保存先/権限等の見直し |

### 6.1 auto_save 分岐（capture_stop_show）
- auto_save==true：
  - CAP_READY_TO_SHOW → CAP_SAVING → (成功) CAP_VIEWING / (失敗) CAP_ERROR
  - auto_save==false：
  - CAP_READY_TO_SHOW → CAP_VIEWING

---

## 7. DI 操作ルール（OUTPUT/CAPTUREに対して独立）
DI は OUTPUT/CAPTURE の状態に依存せず基本的に常時操作可能。

| DI操作 | 許可 | 副作用 |
|---|---|---|
| O7 DI toggle（チェック） | ✅ | pending のみ更新（物理出力しない） |
| O8 DI START | ✅ | pending→actual 反映、di_byte を thread に送信 |
| O9 DI STOP | ✅ | 全OFF、di_byte=0 を送信 |

注：
- 「toggleしたのに反映されない」は仕様（STARTで反映）
- STOP は pending/actual を強制OFFに戻す

---

## 8. VF 操作ルール（OUTPUTに対して独立だが、適用先は出力テーブル）
VF は OUTPUT 状態に関係なく切り替え可能（運転中でも可）。
ただし運転中に切り替えると、出力振幅が変わるためテスト観点で注意する。

| VF操作 | 許可 | 副作用 |
|---|---|---|
| O4 toggle_vf(true/false) | ✅ | vf_enable を切替。vf_enable=false のとき固定vmaxが適用される |
| O5 apply_vf_params | ✅（VF_ENABLED時） | fbase/vbase/vboost 反映。必要に応じてLUT再生成 |
| O6 set_vmax_fixed | ⚠️（VF_DISABLED時のみ） | 固定 vmax 反映。VF_ENABLED時はUI無効化推奨 |

---

## 9. app_close（終了処理）
| 操作 | 許可 | 副作用 |
|---|---|---|
| O13 app_close | ✅ | DiBank.close() / SineDacThread.close() を呼び、GUI終了 |

---

## 10. テスト観点（この表から導かれる最小セット）
- RUN/STOP：各OUTPUT状態での許可通りの遷移
- invalid入力：状態遷移しないこと
- VF切替：運転中切替で例外なく動作すること（出力の急変は仕様）
- capture_stop_show：未開始時に警告が出ること
- capture_start の再押下：CAP_CAPTURING時の方針（再スタート/無視）を実装と一致させること
