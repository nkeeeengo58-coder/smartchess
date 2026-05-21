# State names (canonical list)

このファイルは `d5_state_machine.mmd` で用いる状態名の正規一覧です。ドキュメント間の表記ゆれを防ぐため、CI や手動チェッカーはこのファイルを参照してください。

-- DI region --
- DI_IDLE
- DI_PENDING
- DI_APPLIED

-- OUTPUT region --
- OUT_IDLE
- OUT_RAMP_UP
- OUT_RUNNING
- OUT_RAMP_DOWN
- OUT_ERROR

-- V/F region --
- VF_ENABLED
- VF_DISABLED

-- CAPTURE region --
- CAP_IDLE
- CAP_CAPTURING
- CAP_READY_TO_SHOW
- CAP_SAVING
- CAP_VIEWING
- CAP_ERROR

-- Global/Other --
- BOOT
- INIT_HW
- INIT_UI
- READY
- SHUTDOWN

-- Region / auxiliary names --
- CAP_REGION
- OUT_REGION
- DI_REGION
- VF_REGION

-- Global tokens / events --
- STOP_ALL
- STOP_ACK

Usage:
- Keep this list authoritative. To run a quick local check, use the `tools/docs_state_check.py` script which compares occurrences in docs with this canonical list.
