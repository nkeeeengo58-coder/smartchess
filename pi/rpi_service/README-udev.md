# udev と dialout の導入手順（SmartChecker 用）

下記ファイルを RPi 上に配置して適用すると、YASKAWA USB デバイスに対して安定したシンボリック名と適切なパーミッションが設定されます。

ファイル:
- `/etc/udev/rules.d/99-yaskawa.rules`  (リポジトリ内: `pi/rpi_service/udev/99-yaskawa.rules`)
- `pi/rpi_service/scripts/add-dialout.sh`  (ユーザー追加用スクリプト)

適用手順:

1. udev ルールをコピー:

```bash
sudo cp pi/rpi_service/udev/99-yaskawa.rules /etc/udev/rules.d/99-yaskawa.rules
```

2. udev をリロードしてトリガー:

```bash
sudo udevadm control --reload
sudo udevadm trigger
```

3. ユーザーを `dialout` に追加（例: `yaskawa`）:

```bash
sudo bash pi/rpi_service/scripts/add-dialout.sh yaskawa
# あるいは直接: sudo usermod -aG dialout yaskawa
```

4. ユーザーはログアウト→ログイン、または再起動でグループ変更を反映してください。

確認:

```bash
ls -l /dev/serial/by-id/*
ls -l /dev/smartchecker-inverter
groups yaskawa
```

注意:
- カーネル側の不具合で cdc_acm が正常にプローブできないデバイスがあります（今回の Yaskawa など）。その場合でも上記 udev ルールは有用です。
- 実運用でデバイスIDが変わる場合は、idVendor/idProduct を調整してください。

---
作成: リポジトリ自動追加（udev と dialout 手順）