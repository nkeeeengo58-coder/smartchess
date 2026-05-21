# SmartChecker RPi 自動起動手順（初心者向け）

この文書は Raspberry Pi 上で SmartChecker のサービスを起動時に自動実行させるための、初心者向けの分かりやすい手順です。
原文の `AUTOSTART.md` を簡潔にした補助ドキュメントになります。実行する前に必ずバックアップを取ってください。

※ 本ドキュメント中のパス `/home/yaskawa/...` は実際のユーザー名・配置に合わせて読み替えてください（例: `/home/pi/...` や `/home/<あなた>`）。

---

準備 (一度だけ)
- Raspberry Pi にログイン（ローカル端末または SSH）。
- Git でソースを置いているディレクトリにファイル群が揃っていること。

基本的な手順（コピペ可）

1) 配置ディレクトリへ移動

```
cd /home/yaskawa/smartchecker-speckit/smartchecker-speckit/pi/rpi_service
```

2) インストールスクリプトを実行（権限と実行ビットの確認）

```
# 実行ビットを付与して実行（無理なら sudo bash で実行）
chmod +x install_service.sh setup_and_build.sh || true
sudo ./install_service.sh || sudo bash ./install_service.sh
```

よくある失敗と対処（初心者向け）
- エラー: `./install_service.sh: command not found` → カレントディレクトリにいないか、実行ビットがない。
  - 対処: `ls -la` でファイルがあるか確認し、`chmod +x install_service.sh` を実行。

- エラー: `chmod: cannot access 'setup_and_build.sh'` → スクリプト名が `setup_andbuild.sh` 等、名前が違う。
  - 対処: ファイル名をリネームして参照先と一致させるか、`install_service.sh` 内の参照名を修正。
    - 例: `sudo mv setup_andbuild.sh setup_and_build.sh`

- エラー: `Could not open requirements file` → `requirements.txt` が参照場所にない。
  - 対処: プロジェクトルートにある `requirements.txt`（トップレベル）を `pi/rpi_service` にコピーまたはシンボリックリンクを作成。
    - 例: `sudo ln -s /home/yaskawa/smartchecker-speckit/smartchecker-speckit/requirements.txt /home/yaskawa/smartchecker-speckit/smartchecker-speckit/pi/rpi_service/requirements.txt`
    - 取り急ぎ必要なパッケージのみ入れる場合: `sudo .venv/bin/pip install flask` など。

- エラー: `ModuleNotFoundError: No module named 'pi'` → 実行時のカレントディレクトリ（カレントワークディレクトリ）がプロジェクトルートではない。
  - 対処: `cd /home/yaskawa/smartchecker-speckit/smartchecker-speckit` のようにプロジェクトルートで `python -m pi.rpi_service.main` を実行して動作確認をする。

- エラー: systemd が別のパスを参照している（例: `/home/yaskawa/Desktop/ichecker`）→ unit ファイルのパスが古い。
  - 対処: `/etc/systemd/system/smartchecker.service` を編集して `WorkingDirectory` / `ExecStart` を正しいパスへ変更し、`sudo systemctl daemon-reload` を実行。
  - 代わりに安全に対応したい場合はシンボリックリンクで旧パスを新しい場所に向けても可。

サービス操作（確認・停止・再起動）

```
sudo systemctl daemon-reload
sudo systemctl start smartchecker     # 今すぐ起動
sudo systemctl stop smartchecker      # 停止
sudo systemctl restart smartchecker   # 再起動
sudo systemctl status smartchecker -l # 状態確認（詳細）
sudo journalctl -u smartchecker -n 200 --no-pager  # ログを確認
```

サービスの動作確認（PC から）

```
# RPi の IP を確認（RPi 上で）
hostname -I

# PC から疎通確認
curl http://<RPi-IP>:8000/api/v1/status
```

セキュリティと運用の注意点（初心者向け）
- `sudo` を使う操作が多いため、間違ったコマンドでシステムを壊さないよう注意してください。
- 外部に公開する場合はファイアウォールや認証を検討してください（本サンプルはローカルネットワーク向け）。

問題が起きたときに貼ってほしい情報（助けを求めるとき）
- `sudo systemctl status smartchecker -l` の全文
- `sudo journalctl -u smartchecker -n 200 --no-pager` の該当ログ
- `ls -la` で表示した `pi/rpi_service` の内容
- `cat install_service.sh` と `cat setup_and_build.sh`（先頭 50 行程度）

最後に（やっておくとよいこと）
- `pi/rpi_service/requirements.txt` をリポジトリに追加してコミットしておくと、再インストール時に便利です。
- systemd ユニットを修正したときは `/etc/systemd/system/smartchecker.service` をバックアップしてから変更してください。

---

このファイルは初心者向けの最短手順書です。より詳しい手順やトラブルシューティングは `AUTOSTART.md` を参照してください。
