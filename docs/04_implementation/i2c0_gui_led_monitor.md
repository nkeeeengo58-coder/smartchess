# I2C0 GUI LED Monitor 実装仕様（2026-04）

## 1. 目的
この資料は、Power Interface の MF タブに追加した I2C0 LED モニタ実装を、初見の開発者でも追跡できるようにまとめた実装仕様である。

対象は次の 2 系統。
- I2C0 Expander①（PWM 系）
- I2C0 Expander②（DO/MFDO 系）

## 2. 物理接続（Raspberry Pi Header）
- Pin27: SDA0
- Pin28: SCL0
- Pin29: IO_INT00*（Expander① 割り込み）
- Pin31: IO_INT01*（Expander② 割り込み）

## 3. バス条件
- I2C0 クロック: 200 kbps
- データ更新周期: 500 us

## 4. I2C アドレス
本実装の I2C0 監視デフォルトアドレスは次の通り。
- Expander①: 0x20
- Expander②: 0x22

実装では環境変数で上書きできる。
- SMARTCHECKER_I2C0_BUS（既定 1）
- SMARTCHECKER_I2C0_EXP1_ADDR（既定 0x20）
- SMARTCHECKER_I2C0_EXP2_ADDR（既定 0x22）

## 5. API 公開値
`GET /api/v1/status` に以下を追加。
- i2c0_exp1_raw: Expander①の16bit raw
- i2c0_exp2_raw: Expander②の16bit raw
- i2c0_speed_kbps: 200
- i2c0_period_us: 500

補足:
- 既存互換のため、`do_byte` と `mfdo_raw` は従来通り維持している。

## 6. GUI 表示仕様
配置場所:
- MF タブ内の MFDO Indicators ブロック
- MFAO インジケータの下段に I2C0 LED モニタを配置

表示順:
- PU*, NU*, PV*
- NV*, PW*, NW*
- PU2*, NU2*, PV2*
- NV2*, PW2*, NW2*
- BTON*, MCON*, Reserve0*
- Reserve1*, Reserve2*, Reserve3*
- FANON*, FANSP

## 7. 論理（反転信号）
`*` 付き信号は active-low として扱う。
- 物理ビット 0: ON（GUI LED 点灯）
- 物理ビット 1: OFF（GUI LED 消灯）

`*` なし信号（例: FANSP, MB-MC）は active-high として扱う。
- 物理ビット 1: ON（GUI LED 点灯）
- 物理ビット 0: OFF（GUI LED 消灯）

## 8. MFDO Indicators 割り当て（I/O Expander②）
既存 MFDO Indicators を以下へ再割り当て。
- P2-PC: bit12（active-low）
- P1-PC: bit11（active-low）
- MA-MC: bit13（active-low）
- MB-MC: bit14（active-high）
- M1-M2: bit15（active-low）

変更点:
- 旧 `MA-MB-MC` は分離して `MA-MC` / `MB-MC` に変更
- 旧 `M3-M4` は削除

## 9. 変更ファイル
- `pi/rpi_service/di_bank.py`
- `pi/rpi_service/main.py`
- `host_client/mock_server.py`
- `gui/pc/mf_tab_tk.py`
- `tests/test_mf_tab_tk.py`
- `tests/test_rpi_spi1_gaia_api.py`
