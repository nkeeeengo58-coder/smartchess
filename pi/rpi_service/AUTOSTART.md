# SmartChecker RPi Service - 自動起動設定

RPi 電源投入時に自動でサービスを起動し、PC との通信を確立する設定です。

## 概要

- **起動時**: venv 作成＆依存インストールを自動実行
- **サービス起動**: HTTP サーバー（ポート 8000）を起動
- **PC との通信**: PC 側から `http://<RPi-IP>:8000/api/v1/...` でアクセス可能

## インストール手順（RPi 上で実行）

```bash
cd /home/yaskawa/smartchecker-speckit/smartchecker-speckit/pi/rpi_service
sudo ./install_service.sh
```

## サービス操作コマンド

```bash
sudo systemctl start smartchecker    # 今すぐ起動
sudo systemctl stop smartchecker     # 停止
sudo systemctl restart smartchecker  # 再起動
sudo systemctl status smartchecker   # 状態確認
journalctl -u smartchecker -f        # ログ表示（リアルタイム）
```

## PC 側からの接続確認

```bash
# RPi の IP を確認（RPi 上で）
hostname -I

# PC から疎通確認
curl http://<RPi-IP>:8000/api/v1/status
```

## 固定 IP 設定（推奨）

RPi に固定 IP を割り当てると、毎回 IP を調べる必要がなくなります。

```bash
# RPi 上で /etc/dhcpcd.conf を編集
sudo nano /etc/dhcpcd.conf

# 末尾に追加（例: 192.168.11.7 に固定）
interface eth0
static ip_address=192.168.11.7/24
static routers=192.168.11.1
static domain_name_servers=192.168.11.1
```

設定後、RPi を再起動すれば固定 IP で通信できます。

## ファイル構成

| ファイル | 説明 |
|---------|------|
| `smartchecker.service` | systemd ユニットファイル |
| `setup_and_build.sh` | 起動前処理（venv作成、依存インストール） |
| `install_service.sh` | サービスインストールスクリプト |
| `main.py` | HTTPサーバー本体 |

## アンインストール

```bash
sudo systemctl stop smartchecker
sudo systemctl disable smartchecker
sudo rm /etc/systemd/system/smartchecker.service
sudo systemctl daemon-reload
```

## トラブルシューティング

### サービスが起動しない

```bash
# ログを確認
journalctl -u smartchecker -n 50

# 手動で起動テスト
cd /home/yaskawa/Desktop/ichecker/pi/rpi_service
./setup_and_build.sh
source .venv/bin/activate
python -m main
```

### PC から接続できない

1. RPi のファイアウォール確認: `sudo ufw status`
2. ポート 8000 が開いているか: `sudo ufw allow 8000`
3. サービスが起動しているか: `sudo systemctl status smartchecker`
4. IP アドレス確認: `hostname -I`
