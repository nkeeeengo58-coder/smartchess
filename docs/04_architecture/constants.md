# D5 / architecture constants

このファイルには D5 ドキュメントで参照される定数（閾値、最大/最小設定など）を列挙します。

- VF_REBUILD_DELTA_V  # V/f 再構築を行う閾値 (例: difference in applied vs requested voltage)
- ACC_MIN
- ACC_MAX
- FREQ_MIN
- FREQ_MAX
- CAPTURE_HZ

用途:
- ドキュメント内の定数表現の一元化。`tools/docs_state_check.py` はこのファイルも参照して定数を許容します。

---

## 暫定値（例: 実装／テストで調整してください）

| 定数 | 値 | 単位 | 備考 |
|---|---:|---|---|
| FREQ_MIN | 0.1 | Hz | 最低指令周波数（暫定） |
| FREQ_MAX | 590.0 | Hz | 最高指令周波数（暫定） |
| ACC_MIN | 0.01 | s | ramp/acc 時間の最小（暫定） |
| ACC_MAX | 300.00 | s | ramp/acc 時間の最大（暫定） |
| CAPTURE_HZ | 1000 | Hz | 波形取得サンプル周波数（暫定） |
| VF_REBUILD_DELTA_V | 0.05 | V | V/f LUT 再生成閾値（暫定） |

注: ここに記載した値は暫定です。ハードウェア特性やテスト結果に基づき確定してください。

