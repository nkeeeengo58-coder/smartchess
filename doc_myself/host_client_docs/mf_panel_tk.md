# mf_panel_tk.py

<!-- AUTO-API-START:mf_panel_tk -->

### Auto-generated API (from code)

- Class `LEDIndicator`
  - `__init__(self, parent, label)`
  - `set_on(self, on)`
- Class `MFDOFrame`
  - `__init__(self, parent, base_url)`
  - `_on_scale(self, v)`
  - `_draw_preview(self)`
  - `_run_in_bg(self, fn, *args, on_done)`
  - `_do_apply(self)`
  - `_do_start(self)`
  - `_do_stop(self)`
  - `_tick(self)`
- Class `MFDIFrame`
  - `__init__(self, parent, ws_url)`
  - `on_status(self, data)`
  - `_apply_status(self, data)`
  - `stop(self)`
- Class `MFPanelApp`
  - `__init__(self, host, port)`
  - `_on_close(self)`


<!-- AUTO-API-END:mf_panel_tk -->

## 概要
`mf_panel_tk.py` はサンプルの Tkinter ベース GUI アプリケーションです。MFDO（DAC 制御）と MFDI（DI 表示）の両機能をまとめたパネルを提供します。

## 主なクラス
- `LEDIndicator(ttk.Frame)`
  - 単一 LED の描画と色切替（`set_on`）
- `MFDOFrame(ttk.Frame)`
  - DAC の周波数入力、加速時間、Apply/Start/STOP ボタン
  - `SmartCheckerClient` を使って REST 呼び出しを行う
  - ブロッキング呼び出しは `_run_in_bg()` でワーカースレッドに押し出す
- `MFDIFrame(ttk.Frame)`
  - 複数の `LEDIndicator` を並べて DI ビットを表示
  - `WSApp`（別サンプル）で WebSocket を受信し `on_status` → `after(0, ...)` で UI 更新
- `MFPanelApp(tk.Tk)`
  - 左に `MFDOFrame`、右に `MFDIFrame` を持つウィンドウ

## クラス図（擬似）
```mermaid
classDiagram
    class MFPanelApp {
        +_mfdiframe
    }
    class MFDOFrame {
        +client: SmartCheckerClient
        +_run_in_bg(fn, on_done)
    }
    class MFDIFrame {
        +ws_app: WSApp
        +on_status(data)
    }
    MFPanelApp --> MFDOFrame
    MFPanelApp --> MFDIFrame
    MFDOFrame --> SmartCheckerClient
    MFDIFrame --> WSApp
```

## データフロー（簡易）
```mermaid
flowchart LR
    User[ユーザー操作]
    User -->|Apply/Start/Stop| MFDOFrame
    MFDOFrame -->|_run_in_bg -> REST| SmartCheckerClient
    MFDOFrame <-- REST -- MockServer

    MockServer -->|WS status.update| MFDIFrame
    MFDIFrame -->|after| UI LEDs
```

## 注意点
- UI 操作とネットワークはスレッド境界があり、`_run_in_bg` はエラーを GUI スレッドに `after(0, ...)` で戻す形を採っている。
- それでもテストランで `RuntimeError: main thread is not in main loop` の警告が出る場合がある（ワーカースレッドから Tk の API を直接呼んでいる箇所がある）。堅牢化するなら `queue.Queue` を使ってメインスレッド側で polling して UI 更新する方式に変更することを推奨。
- `WSApp` 実装は別ファイル（`gui/pc/ws_tk_sample.py`）に存在しており、正しく停止処理を呼ぶ必要がある。

---

## 主要メソッド / 使用例

- LEDIndicator
  - set_on(on: bool) -> None

- MFDOFrame
  - _run_in_bg(fn: Callable, *args, on_done: Callable = None) -> None
    - ブロッキング REST 呼び出しをワーカースレッドで実行し、結果は on_done を通じて UI スレッドに返す
  - _do_apply(), _do_start(), _do_stop()
    - それぞれ `put_dac_command`, `post_dac_run`, `post_dac_stop` を呼ぶ

- MFDIFrame
  - on_status(data: dict) -> None
    - 受信した status を `after(0, ...)` で UI 更新に渡す

### 小さな使用例（アプリ起動）
```python
from host_client.mock_server import create_app
from host_client.mf_panel_tk import MFPanelApp

app = MFPanelApp(host='127.0.0.1', port=8000)
app.mainloop()
```

### スレッド安全化ヒント
- 既存 `_run_in_bg` は簡便だが、スレッドから Tk の API を直接呼ぶ箇所を全て `after` 経由に統一するか、ワーカースレッドは `queue.Queue` に結果を入れ、`after` ポーリングで取り出して UI 更新する方式に変えると堅牢です。
