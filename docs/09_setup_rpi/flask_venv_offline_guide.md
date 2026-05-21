# Flask と venv をオフライン運用で理解する

この文書は、RPIオフライン運用で必要になる **Flask** と **venv（仮想環境）** を、
「なぜ必要か」「何が起きるか」「どう確認するか」の順で説明します。

---

## 1. まず結論

- Flask は、RPIサービスがHTTP API（例: `/api/v1/status`）を受けるための土台。
- venv は、そのRPIサービス専用のPython実行環境。
- オフライン運用では「起動時にネットへ取りに行かない」ことが最重要。
- そのため、依存は事前にwheelで配布し、venvへ先に導入しておく。
- GUI RUN 時に実DACへ出力する場合は `spidev` も必須。

---

## 2. Flask とは何か（このプロジェクト視点）

Flask は Python の軽量Webフレームワークです。  
このプロジェクトでは、RPI側プロセスが Flask でAPIサーバとして動きます。

### Flask が担当していること

- `GET /api/v1/status` のようなAPIエンドポイントの受付
- JSONレスポンスの生成
- HTTPポート（通常 `8000`）での待受

### Flask が無いと起きること

起動時に `import flask` が失敗し、`ModuleNotFoundError` でサービスが起動しません。  
結果として `:8000` が LISTEN せず、PCから通信できなくなります。

---

## 3. venv とは何か

venv（仮想環境）は、Pythonの依存ライブラリをプロジェクト単位で分離する仕組みです。

### venv を使う理由

- OS全体のPython環境を汚さない
- プロジェクトごとに依存バージョンを固定できる
- 別PC/別RPIでも再現しやすい

### このプロジェクトでの実体

- 典型パス: `/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv`
- 実行Python: `.venv/bin/python`
- 実行pip: `.venv/bin/pip`

systemd の `ExecStart` がこの `.venv/bin/python` を直接呼ぶ構成になっていれば、
RPI起動時に同じ依存セットで確実に起動できます。

---

## 4. オフライン運用で失敗しやすいポイント

### 4-1. 起動時に `pip install` を実行してしまう

オフラインではPyPIへ接続できず失敗します。  
失敗が `ExecStartPre` で起きると、本体起動まで進みません。

### 4-2. venv自体はあるが依存が不足している

`.venv` フォルダが存在していても、`Flask` や `smbus2`、`spidev` が未導入なら起動失敗します。

`spidev` が未導入だと、サービスは起動していても `/api/v1/status` の
`dac.hardware.spi` が `false` のままになり、GUI RUN で実DAC出力されません。

### 4-3. 正しいPythonを使っていない

`python`（システム）で確認して「入っている」と見えても、
systemdが使う `.venv/bin/python` に入っていないと意味がありません。

---

## 5. 正しい確認手順（RPIオフライン）

### 5-1. 実行環境を明示して import 確認

```bash
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/python -c "import flask,smbus2,requests,spidev; print('deps ok')"
```

### 5-2. サービス状態とログ確認

```bash
sudo systemctl status smartchecker --no-pager -l
journalctl -u smartchecker -n 80 --no-pager
```

### 5-3. API疎通確認

```bash
ss -ltnp | grep :8000 || true
curl -sS http://127.0.0.1:8000/api/v1/status
```

---

## 6. 依存導入の基本形（オフライン）

```bash
/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/pip install \
  --no-index \
  --find-links=/home/yaskawa/rpi_wheels_rpi \
  Flask==3.0.3 requests==2.32.3 smbus2 "setuptools>=61" wheel

/home/yaskawa/smartchecker-speckit/pi/rpi_service/.venv/bin/pip install \
  --no-index \
  --find-links=/home/yaskawa/rpi_wheels_rpi \
  --no-build-isolation \
  --no-binary=:all: \
  spidev
```

ポイント:

- `--no-index` で外部アクセスを禁止
- `--find-links` でローカルwheelのみ参照
- バージョン固定で再現性を担保
- `spidev` をソース導入する場合は `setuptools` / `wheel` を先に導入する

SPI有効確認:

```bash
curl -sS http://127.0.0.1:8000/api/v1/status
```

`dac.hardware.spi` が `true` になっていることを確認する。

---

## 7. まとめ

- Flask は「APIを受けるために必須」
- venv は「そのAPIを毎回同じ条件で動かすために必須」
- spidev は「GUI RUN で実DACへ出力するために必須」
- オフラインでは「事前配布した依存をvenvに入れてから起動」が正解

この3点を守ると、RPI再起動後の通信不能トラブルを大きく減らせます。
