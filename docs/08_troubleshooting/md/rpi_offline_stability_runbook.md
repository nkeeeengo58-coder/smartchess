# RPIオフライン運用 再発防止ランブック

## 目的
この文書は、PC-RPI直結LAN（インターネット非接続）運用で発生した
「サービス起動失敗・通信不可」を再発させないための恒久対策を定義する。

対象障害:
- `ExecStartPre` の起動前スクリプトがオフライン環境で `pip` 失敗
- `.sh` ファイルの CRLF 混入による `set: invalid option name`
- Python依存（`flask` など）未導入で `ModuleNotFoundError`
- `spidev` 未導入で GUI RUN 時に実DACへ出力されず `dac.hardware.spi=false`
- systemd override 編集の誤適用

---

## 結論（運用方針）
オフライン運用では「起動時に外部へ依存しない」構成を固定する。

1. **起動時に `pip install` / `git pull` を実行しない**
2. **依存は事前に wheel 化して配布**
3. **systemd は drop-in で最小上書きのみ**
4. **CRLF 混入をリポジトリ側で禁止**

---

## 恒久対策チェックリスト

### A. systemd（オフライン固定）
- `smartchecker.service` の `ExecStartPre` を drop-in で無効化する
- 追加ファイル: `/etc/systemd/system/smartchecker.service.d/10-offline.conf`

内容:

```ini
[Service]
ExecStartPre=
```

反映:

```bash
sudo systemctl daemon-reload
sudo systemctl restart smartchecker
sudo systemctl status smartchecker --no-pager -l
```

### B. 依存配布（wheelhouse方式）
- PC（ネット接続あり）で RPI向け wheel を取得
- RPIへ USB または SCP で配布
- RPIで `--no-index --find-links` インストール

推奨オフライン導入例:

```bash
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/pip install \
  --no-index \
  --find-links=/home/yaskawa/rpi_wheels_rpi \
  Flask==3.0.3 requests==2.32.3 "setuptools>=61" wheel

/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/pip install \
  --no-index \
  --find-links=/home/yaskawa/rpi_wheels_rpi \
  --no-build-isolation \
  --no-binary=:all: \
  spidev
```

導入確認:

```bash
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/python -c "import flask,requests,spidev; print('ok')"
```

反映確認（必須）:

```bash
sudo systemctl restart smartchecker
curl -s http://127.0.0.1:8000/api/v1/status
```

確認ポイント:
- `dac.hardware.spi` が `true` になっていること
- `spi:false` の場合は `journalctl -u smartchecker -n 100 --no-pager | egrep -i "spidev|spi|ltc2668"` で原因確認

### C. 改行コード対策（CRLF防止）
- `.sh` は常に LF
- 既存ファイルの修正:

```bash
sed -i 's/\r$//' pi/rpi_service/*.sh
```

- 推奨: リポジトリに `.gitattributes` を追加（例）

```gitattributes
*.sh text eol=lf
```

### D. 最小疎通テストの標準化
- RPIローカル:

```bash
sudo systemctl restart smartchecker
ss -ltnp | grep :8000 || true
curl -sS http://127.0.0.1:8000/api/v1/status
```

- PC側（PowerShell）:

```powershell
Test-NetConnection 192.168.11.41 -Port 8000
Invoke-WebRequest -Uri "http://192.168.11.41:8000/api/v1/status" -UseBasicParsing
```

---

## 障害時の一次切り分け（60秒）
1. `systemctl status smartchecker --no-pager -l`
2. `journalctl -u smartchecker -n 80 --no-pager`
3. `ss -ltnp | grep :8000 || true`
4. `python -c "import flask"`（実行環境の python で）

判定:
- `ModuleNotFoundError` → 依存未導入
- `ExecStartPre` 失敗 → オフラインで前処理が走っている
- 8000未LISTEN → サービス未起動

---

## 変更管理ルール
- `smartchecker.service` 本体は原則変更しない
- 変更は drop-in（`/etc/systemd/system/smartchecker.service.d/*.conf`）で行う
- 本番反映前に以下を必ず記録:
  - `systemctl cat smartchecker`
  - `systemctl status smartchecker`
  - `/api/v1/status` 応答

---

## 復元ポイント（ロールバック）
- drop-inを無効化:

```bash
sudo rm -f /etc/systemd/system/smartchecker.service.d/10-offline.conf
sudo systemctl daemon-reload
sudo systemctl restart smartchecker
```

- 直近の安定状態バックアップ（推奨）:

```bash
sudo tar czf ~/smartchecker-recovered-$(date +%F-%H%M).tgz \
  /etc/systemd/system/smartchecker.service* \
  /home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv
```

---

## 補足
本対策により、同種障害の再発確率は大幅に低減できる。
ただし、媒体故障・手動誤操作・OS破損まで含めた「絶対ゼロ」は保証できないため、
上記バックアップ運用を必須とする。
