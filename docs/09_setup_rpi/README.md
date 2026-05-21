# setup_rpi

Raspberry Pi を初期状態から立ち上げ、PC GUI と通信できる状態にするための手順を格納します。

- `rpi_bootstrap_full_guide.md` — 初期セットアップから通信確認までの完全手順
- `rpi_bootstrap_zip_quickstart.md` — zip配布 + コマンド実行で初期設定を自動化する手順
- `rpi_setup_complete_manual_plus_zip.md` — 手動作業（OS/UART/権限確認）を含む総合手順
- `flask_venv_offline_guide.md` — Flask と venv の役割・オフライン運用での注意点
- `pc_rpi_startup_flow_offline.md` — オフライン時のPC/RPI起動シーケンス詳細

補足:
- GUI RUN で実DAC出力を行う場合、`spidev` 導入は必須です（`rpi_bootstrap_full_guide.md` に導入手順を記載）。
- GAIA の MFAI / MFAO を使用する場合、Raspberry Pi OS 側で SPI1 を有効化して `/dev/spidev1.0` と `/dev/spidev1.2` を生成する必要があります（`rpi_bootstrap_full_guide.md` の「4-3. SPI1 有効化」を参照）。
- MF タブの I2C0 監視を実機で使う場合、Raspberry Pi OS 側で I2C0 を有効化して `/dev/i2c-0` を生成し、サービス環境変数で `SMARTCHECKER_I2C0_BUS=0` を指定する必要があります（`rpi_bootstrap_full_guide.md` の「4-4. I2C0 有効化」を参照）。
- 現地での確認を短時間で終えるため、`rpi_bootstrap_full_guide.md` の「4-4-8. コピペ一括チェック」を用意しています。作業完了時の最終確認に使用してください。
