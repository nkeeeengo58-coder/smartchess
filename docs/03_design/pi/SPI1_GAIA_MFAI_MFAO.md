# SPI1 GAIA MFAI/MFAO 実装設計

## 1. 目的

本資料は、Raspberry Pi の SPI1 を用いた GAIA 系アナログI/O機能（MFAI/MFAO）の実装仕様を定義する。

- DAC2 (CS10*) で MFAI0/MFAI1 を出力
- ADC (CS12*) で MFAO0/MFAO1 を入力
- 通信速度 10 Mbps
- 制御周期 500 us

## 2. 物理ピン割り当て

| 物理Pin | 信号名 | 役割 |
| --- | --- | --- |
| 12 | CS10* | SPI1 CE0, DAC2選択 |
| 35 | MISO1 | SPI1 受信 |
| 36 | CS12* | SPI1 CE2, ADC選択 |
| 38 | MOSI1 | SPI1 送信 |
| 40 | SCLK1 | SPI1 クロック |

## 3. 信号マッピング

### 3.1 GUI MFAI -> DAC2

| GUI項目 | API channel | DAC出力 | 接続信号 | 入力範囲 | 初期値 |
| --- | --- | --- | --- | --- | --- |
| AI1 | ao1 | VOUT0 | MFAI0 | -10.0V..+10.0V | 0.0V |
| AI2 | ao2 | VOUT1 | MFAI1 | -10.0V..+10.0V | 0.0V |

### 3.2 ADC -> GUI MFAOインジケータ

| ADC入力 | 接続信号 | GUI表示先 | 表示範囲 |
| --- | --- | --- | --- |
| VIN0 | MFAO0 | MFAO1 インジケータ | 0.0V..5.0V |
| VIN1 | MFAO1 | MFAO2 インジケータ | 0.0V..5.0V |

## 4. ソフトウェア構成

実装モジュール: pi/rpi_service/spi1_gaia.py

- Spi1GaiaService
  - 500 us 周期で DAC書込み + ADC読取りを実行
  - ADC読取り値には 100ms 時定数の 1 次遅れフィルタを適用して MFAO モニタ値として公開
  - スレッド単位で運用し、既存制御系と疎結合
- API連携
  - POST /api/v1/io/ao で AI1/AI2 の設定値を更新
  - GET /api/v1/status で ao1/ao2 と spi1 状態を返却

## 5. HALと拡張ポイント

- DACは既存 LTC2668 ドライバを SPI1 CE0 で利用
- ADCは HAL 抽象で実装し、既定実装は AD7928（12bit）読み出しを提供
- MFAO モニタ値（ao1/ao2）は平均化ではなく 100ms フィルタ値を使用する
- ADC型番が異なる場合は `SMARTCHECKER_SPI1_ADC_MODEL` で切り替える
  - `ad7928`（既定）: SPI 16bit フレームで VIN0/VIN1 を取得
  - `mcp3202`: 互換モード（既存検証用）

### 5.1 AD7928 固有設定（MFAO）

#### 5.1.1 SPI インターフェース設定

| パラメータ | 設定値 | 根拠 |
| --- | --- | --- |
| SPI モード | **mode=1（CPHA=1）** | AD7928 データシート: DINはSCLK立下りエッジでラッチ（t9/t10仕様） |
| ADC クロック | 1MHz（既定） | `SMARTCHECKER_SPI1_ADC_SPEED_HZ` 環境変数で変更可 |
| DAC クロック | 10MHz（既定） | ADCとDACで独立したクロック設定を持つ |

> **重要**: SPIモード誤設定（mode=0）は受信データが 1bit ずれて見え、  
> チャネルタグが `rx=1/3` のように誤判定されるため正しい電圧値を返さない。

#### 5.1.2 制御語（コントロールレジスタ）設定

- MFAO 用 ADC は AD7928 を前提とする
- 制御語は `WRITE=1, SEQ=0, PM=11, SHADOW=0, RANGE=0, CODING=1` で送信する
  - `RANGE=0` により入力レンジは `0..2×REF`（REF=2.5V 時に 0..5V）
  - `CODING=1` はストレートバイナリ出力
  - 16bit SPI フレームでは制御語 12bit を上位側（先頭 12 クロック）に左詰めして送信する
- 受信 16bit データは `[0][ADD2:ADD0][DB11:DB0]` として復号する

#### 5.1.3 2チャネル同時読み取り（パイプライン方式）

AD7928 はパイプライン動作のため、**1回の転送でそのサイクルの変換結果**が返る。  
つまり「CH0 を指示した転送」では、直前のサイクルの変換結果が返ってくる。  
このため、両チャネルを確実に取得するには以下の 3 転送シーケンスを使用する：

```
1. tx: CH0 指示（プライム：次回変換先を CH0 に設定）
2. tx: CH1 指示 / rx: CH0 の変換結果を受信
3. tx: CH0 指示 / rx: CH1 の変換結果を受信
```

実装: `Spi1GaiaService._read_ad7928_pair()` in `pi/rpi_service/spi1_gaia.py`

#### 5.1.4 チャネルマッピング（環境変数）

| 環境変数 | 既定値 | 意味 |
| --- | --- | --- |
| `SMARTCHECKER_SPI1_ADC_CH0` | `0` | MFAO1 インジケータに対応する AD7928 チャネル番号（VIN0..VIN7） |
| `SMARTCHECKER_SPI1_ADC_CH1` | `1` | MFAO2 インジケータに対応する AD7928 チャネル番号（VIN0..VIN7） |

回路図上の配線が変わった場合はこれらの環境変数で対応する（再ビルド不要）。  
systemd override.conf または起動時環境変数として設定する。

## 6. 非機能要件

- 既存機能非破壊: SPI1未接続環境でも dry-run で動作継続
- 保守性: SPI1関連処理は専用モジュールに閉じ込める
- 可観測性: /api/v1/status の spi1 セクションで周期・速度・ハード状態を確認可能

## 7. トラブルシュート

### 7.1 デバイスノード確認

- `dac_spi_enabled=false` の場合、まず SPI1 のデバイスノードが存在するか確認する。
- 想定デバイスノード:
  - DAC2: `/dev/spidev1.0`
  - ADC : `/dev/spidev1.2`
- Raspberry Pi OS 側では、SPI1 と 3 chip-select を有効化して上記ノードが生成されている必要がある。
- `/api/v1/status` の `spi1.hardware.dac_dev_exists` / `adc_dev_exists` を見ると、ノード存在有無を確認できる。

### 7.2 MFAO 値が正しく変化しない場合

以下のコマンドで内部状態を確認：

```bash
curl -s http://localhost:8000/api/v1/status | python3 -c '
import sys,json
d=json.load(sys.stdin); s=d.get("spi1",{}); h=s.get("hardware",{})
print("format  =", h.get("ad7928_resp_format"))  # "a" が正常
print("tags    =", h.get("last_adc_tags"))        # [0, 1] が正常
print("codes   =", h.get("last_adc_codes"))       # 入力変化で変わるはず
print("ok      =", s.get("last_adc_ok"))          # [True, True] が正常
print("err     =", s.get("last_error"))
'
```

| 症状 | 原因 | 対処 |
| --- | --- | --- |
| `format=b` | SPI モードが mode=0 になっている | コードまたは環境を確認 |
| `ok=[False, False]` / `rx=7/7` | CS（チップセレクト）が別デバイスを選択している | `adc_device` が 2（`spidev1.2`）であることを確認 |
| `ok=[True, True]` だが値が固定 | ADC チャネルと回路配線が不一致 | `SMARTCHECKER_SPI1_ADC_CH0/CH1` で正しいチャネル番号を指定 |
