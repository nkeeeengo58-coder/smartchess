# Unit Test Specification — `gui/pc/mf_tab_tk.py` additions

対象: 追加/変更した関数の単体試験

目的:
- 追加した `MemobusFrame._get_slave_addr()` が正しく入力文字列を解析して整数スレーブアドレスを返すこと
- `do_write` の入力解釈（行ごとの表示モードに従う Bin/Hex/Dec の解釈）が期待どおりに働くこと

テスト環境:
- Windows / ローカル開発環境
- Python 3.11 (仮定)
- pytest

テストケース一覧:

1) TC-UT-MF-001: _get_slave_addr() - デフォルトと形式パース
- 前提: `MemobusFrame` インスタンスを作成
- 入力: `_slave_var` をそれぞれ `None`（未設定）, 'F', '0x0F', '0Fh', '1' に設定
- 期待結果: それぞれ 0x0F, 0x0F, 0x0F, 0x0F, 1 を返す

2) TC-UT-MF-002: do_write - Bin 表示時のパース
- 前提: 1 行目の表示モードを `Bin` に設定、Data フィールドに `10` を入力
- 操作: Write ボタンを押下
- 期待結果: 実際に送信（内部で呼ばれる `_call_write` に渡される値）が [2] となる

3) TC-UT-MF-003: do_write - Hex 表示時のパース
- 前提: 1 行目の表示モードを `Hex` に設定、Data フィールドに `10` を入力
- 操作: Write ボタンを押下
- 期待結果: `_call_write` に渡される値が [0x10]（=16）となる

実施手順:
1. 仮想的に GUI を生成して `MemobusFrame` を作成（tkinter root を withdraw して画面非表示）
2. 上記テストケースを順次実行
3. `_call_write` をテスト用に差し替えて（モック）引数を捕まえる
4. 結果を検査

合格基準:
- すべてのテストが pytest で PASS
