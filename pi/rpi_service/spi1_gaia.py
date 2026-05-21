"""SPI1 service for GAIA MFAI/MFAO path.

Responsibilities:
- DAC2 (SPI1 CE0): output MFAI0/MFAI1 from GUI AI1/AI2 setpoints.
- ADC  (SPI1 CE2): sample MFAO0/MFAO1 and expose them to status API.

Design goals:
- Keep existing behavior untouched when hardware is unavailable.
- Isolate SPI1-specific logic from Flask routing and other subsystems.
- Run periodic transfer loop at 500 us with 10 MHz SPI settings.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import os
from pathlib import Path
import threading
import time
from typing import Dict, Optional

LOG = logging.getLogger("ichecker.rpi_service.spi1_gaia")

try:
    import spidev  # type: ignore
except Exception:  # pragma: no cover - optional hardware dependency
    spidev = None


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(v)))


def _decode_mcp3202_response(rx: list[int]) -> int:
    if len(rx) != 2:
        raise ValueError("mcp3202 response must contain exactly 2 bytes")
    return ((int(rx[0]) & 0x0F) << 8) | (int(rx[1]) & 0xFF)


def _build_ad7928_control_word(ch: int, *, range_0_to_2ref: bool = True, coding_straight_binary: bool = True) -> int:
    if ch < 0 or ch > 7:
        raise ValueError("ad7928 channel must be in range 0..7")

    # AD7928 control register bits [11:0]
    # WRITE=1, SEQ=0, ADD2..0=ch, PM=11(normal), SHADOW=0,
    # RANGE=0(0..2*REF) or 1(0..REF), CODING=1(straight) or 0(2's comp)
    write = 1 << 11
    add = (ch & 0x7) << 6
    pm = 0b11 << 4
    range_bit = 0 if range_0_to_2ref else 1
    coding_bit = 1 if coding_straight_binary else 0
    return write | add | pm | (range_bit << 1) | coding_bit


def _pack_ad7928_control_frame(ctrl12: int) -> list[int]:
    # AD7928 latches control bits during the first 12 SCLK edges in a 16-bit frame.
    # Pack the 12-bit control word into the upper 12 bits of the transfer.
    word16 = (int(ctrl12) & 0x0FFF) << 4
    return [(word16 >> 8) & 0xFF, word16 & 0xFF]


def _decode_ad7928_candidates(rx: list[int]) -> tuple[tuple[int, int], tuple[int, int]]:
    if len(rx) != 2:
        raise ValueError("ad7928 response must contain exactly 2 bytes")
    raw16 = ((int(rx[0]) & 0xFF) << 8) | (int(rx[1]) & 0xFF)

    # Format A (datasheet-style): [0][ADD2:ADD0][DB11:DB0]
    ch_a = (raw16 >> 12) & 0x7
    code_a = raw16 & 0x0FFF

    # Format B (seen on some SPI captures): [ADD2:ADD0][DB11:DB0][0]
    # Equivalent to a 1-bit right shift relative to format A.
    ch_b = (raw16 >> 13) & 0x7
    code_b = (raw16 >> 1) & 0x0FFF
    return (ch_a, code_a), (ch_b, code_b)


def _decode_ad7928_response(rx: list[int], expected_ch: int | None = None) -> tuple[int, int]:
    (ch_a, code_a), (ch_b, code_b) = _decode_ad7928_candidates(rx)

    if expected_ch is not None:
        if ch_a == expected_ch and ch_b != expected_ch:
            return ch_a, code_a
        if ch_b == expected_ch and ch_a != expected_ch:
            return ch_b, code_b

    return ch_a, code_a


@dataclass(frozen=True)
class Spi1Config:
    bus: int = int(os.environ.get("SMARTCHECKER_SPI1_BUS", "1"))
    dac_device: int = int(os.environ.get("SMARTCHECKER_SPI1_DAC_DEVICE", "0"))
    adc_device: int = int(os.environ.get("SMARTCHECKER_SPI1_ADC_DEVICE", "2"))
    speed_hz: int = int(os.environ.get("SMARTCHECKER_SPI1_SPEED_HZ", "10000000"))
    adc_speed_hz: int = int(os.environ.get("SMARTCHECKER_SPI1_ADC_SPEED_HZ", "1000000"))
    adc_ch0: int = int(os.environ.get("SMARTCHECKER_SPI1_ADC_CH0", "0"))
    adc_ch1: int = int(os.environ.get("SMARTCHECKER_SPI1_ADC_CH1", "1"))
    period_s: float = float(os.environ.get("SMARTCHECKER_SPI1_PERIOD_S", "0.0005"))
    adc_model: str = os.environ.get("SMARTCHECKER_SPI1_ADC_MODEL", "ad7928").strip().lower()
    adc_filter_ms: float = float(os.environ.get("SMARTCHECKER_SPI1_ADC_FILTER_MS", "100.0"))


class Spi1GaiaService:
    def __init__(self, cfg: Optional[Spi1Config] = None):
        self._cfg = cfg or Spi1Config()
        self._lock = threading.Lock()
        self._target_mfai = [0.0, 0.0]  # AI1->MFAI0, AI2->MFAI1
        self._latest_mfao = [0.0, 0.0]  # VIN0->MFAO0, VIN1->MFAO1
        self._raw_mfao = [0.0, 0.0]

        self._ltc2668 = None
        self._adc_spi = None

        self._running = False
        self._worker: Optional[threading.Thread] = None

        self._cycle_count = 0
        self._last_cycle_ts = 0.0
        self._last_dac_ok = [False, False]
        self._last_adc_ok = [False, False]
        self._span_ok = [False, False]
        self._last_dac_codes = [0, 0]
        self._last_adc_codes = [0, 0]
        self._last_adc_tags = [-1, -1]
        self._last_adc_rx = [[0, 0], [0, 0]]
        self._last_error = ""
        self._last_filter_perf_ts = 0.0
        self._ad7928_resp_format: str = "a"

        self._init_hardware()

    def _init_hardware(self) -> None:
        self._init_dac()
        self._init_adc()

    def _init_dac(self) -> None:
        try:
            from . import ltc2668

            dev = ltc2668.LTC2668(
                bus=self._cfg.bus,
                device=self._cfg.dac_device,
                max_speed_hz=self._cfg.speed_hz,
            )

            # MFAI outputs require bipolar +-10V span on DAC CH0/CH1.
            self._span_ok[0] = bool(dev.configure_span(0, ltc2668.SPAN_PM10V))
            self._span_ok[1] = bool(dev.configure_span(1, ltc2668.SPAN_PM10V))
            self._ltc2668 = dev
        except Exception:
            LOG.exception("Failed to initialize SPI1 DAC2 backend")
            self._ltc2668 = None

    def _init_adc(self) -> None:
        if spidev is None:
            LOG.info("spidev not available, SPI1 ADC backend runs in dry-run mode")
            self._adc_spi = None
            return
        try:
            spi = spidev.SpiDev()
            spi.open(self._cfg.bus, self._cfg.adc_device)
            spi.max_speed_hz = self._cfg.adc_speed_hz
            spi.mode = 1  # CPOL=0, CPHA=1: DIN latched on SCLK falling edge per AD7928 spec
            spi.bits_per_word = 8
            self._adc_spi = spi
        except Exception:
            LOG.exception("Failed to initialize SPI1 ADC backend")
            self._adc_spi = None

    def set_mfai(self, channel: int, value_v: float) -> float:
        if channel not in (1, 2):
            raise ValueError("channel must be 1 or 2")
        v = _clamp(float(value_v), -10.0, 10.0)
        with self._lock:
            self._target_mfai[channel - 1] = v
        return v

    def get_state(self) -> Dict[str, object]:
        with self._lock:
            ai = list(self._target_mfai)
            ao = list(self._latest_mfao)

        dac_enabled = bool(getattr(self._ltc2668, "is_spi_enabled", False)) if self._ltc2668 else False
        adc_enabled = self._adc_spi is not None
        dac_dev_path = f"/dev/spidev{self._cfg.bus}.{self._cfg.dac_device}"
        adc_dev_path = f"/dev/spidev{self._cfg.bus}.{self._cfg.adc_device}"
        return {
            "mfai": ai,
            "mfao": ao,
            "mfao_raw": [float(self._raw_mfao[0]), float(self._raw_mfao[1])],
            "period_us": int(self._cfg.period_s * 1_000_000),
            "speed_hz": int(self._cfg.speed_hz),
            "running": bool(self._running),
            "cycle_count": int(self._cycle_count),
            "last_cycle_ts": float(self._last_cycle_ts),
            "last_dac_ok": [bool(self._last_dac_ok[0]), bool(self._last_dac_ok[1])],
            "last_adc_ok": [bool(self._last_adc_ok[0]), bool(self._last_adc_ok[1])],
            "span_ok": [bool(self._span_ok[0]), bool(self._span_ok[1])],
            "last_dac_codes": [int(self._last_dac_codes[0]), int(self._last_dac_codes[1])],
            "last_error": self._last_error,
            "hardware": {
                "bus": self._cfg.bus,
                "dac_device": self._cfg.dac_device,
                "adc_device": self._cfg.adc_device,
                "dac_dev_path": dac_dev_path,
                "adc_dev_path": adc_dev_path,
                "dac_dev_exists": Path(dac_dev_path).exists(),
                "adc_dev_exists": Path(adc_dev_path).exists(),
                "dac_spi_enabled": dac_enabled,
                "adc_spi_enabled": adc_enabled,
                "adc_model": self._cfg.adc_model,
                "adc_speed_hz": int(self._cfg.adc_speed_hz),
                "adc_channels": [int(self._cfg.adc_ch0), int(self._cfg.adc_ch1)],
                "adc_filter_ms": float(self._cfg.adc_filter_ms),
                "ad7928_resp_format": self._ad7928_resp_format,
                "last_adc_codes": [int(self._last_adc_codes[0]), int(self._last_adc_codes[1])],
                "last_adc_tags": [int(self._last_adc_tags[0]), int(self._last_adc_tags[1])],
                "last_adc_rx": [
                    [int(self._last_adc_rx[0][0]), int(self._last_adc_rx[0][1])],
                    [int(self._last_adc_rx[1][0]), int(self._last_adc_rx[1][1])],
                ],
            },
        }

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._worker = threading.Thread(target=self._loop, daemon=True, name="spi1-gaia")
        self._worker.start()
        LOG.info(
            "SPI1 GAIA loop started: bus=%s dac_dev=%s adc_dev=%s speed=%sHz period=%sus",
            self._cfg.bus,
            self._cfg.dac_device,
            self._cfg.adc_device,
            self._cfg.speed_hz,
            int(self._cfg.period_s * 1_000_000),
        )

    def stop(self) -> None:
        self._running = False
        t = self._worker
        if t and t.is_alive():
            t.join(timeout=1.0)
        self._worker = None
        try:
            if self._adc_spi is not None:
                self._adc_spi.close()
        except Exception:
            pass

    def _loop(self) -> None:
        next_deadline = time.perf_counter()
        while self._running:
            self._do_cycle()
            self._cycle_count += 1
            self._last_cycle_ts = time.time()

            next_deadline += self._cfg.period_s
            sleep_s = next_deadline - time.perf_counter()
            if sleep_s > 0:
                time.sleep(sleep_s)
            else:
                # Recover when delayed by CPU scheduling jitter.
                next_deadline = time.perf_counter()

    def _do_cycle(self) -> None:
        with self._lock:
            v0 = self._target_mfai[0]
            v1 = self._target_mfai[1]

        self._write_dac(0, v0)
        self._write_dac(1, v1)

        if self._cfg.adc_model == "ad7928":
            (ao0, ok0), (ao1, ok1) = self._read_ad7928_pair(self._cfg.adc_ch0, self._cfg.adc_ch1)
        else:
            ao0, ok0 = self._read_adc_voltage(0)
            ao1, ok1 = self._read_adc_voltage(1)

        # Apply 100ms low-pass filter (or value from env override).
        now_perf = time.perf_counter()
        prev_perf = self._last_filter_perf_ts
        if prev_perf <= 0.0:
            dt = self._cfg.period_s
        else:
            dt = max(1e-6, now_perf - prev_perf)
        self._last_filter_perf_ts = now_perf

        tau = max(1e-6, float(self._cfg.adc_filter_ms) / 1000.0)
        alpha = dt / (tau + dt)

        with self._lock:
            raw0 = _clamp(ao0, 0.0, 5.0)
            raw1 = _clamp(ao1, 0.0, 5.0)
            self._raw_mfao[0] = raw0
            self._raw_mfao[1] = raw1

            if self._cycle_count <= 1:
                self._latest_mfao[0] = raw0
                self._latest_mfao[1] = raw1
            else:
                self._latest_mfao[0] = _clamp(self._latest_mfao[0] + alpha * (raw0 - self._latest_mfao[0]), 0.0, 5.0)
                self._latest_mfao[1] = _clamp(self._latest_mfao[1] + alpha * (raw1 - self._latest_mfao[1]), 0.0, 5.0)
            self._last_adc_ok[0] = bool(ok0)
            self._last_adc_ok[1] = bool(ok1)

            # Clear stale ADC mismatch errors after a fully valid pair sample.
            if ok0 and ok1 and self._last_error.startswith("ad7928_channel_mismatch"):
                self._last_error = ""

    def _write_dac(self, ch: int, voltage: float) -> None:
        if self._ltc2668 is None:
            self._last_dac_ok[ch] = False
            return
        try:
            code = self._ltc2668.voltage_to_code_bipolar(voltage, v_max=10.0)
            self._last_dac_codes[ch] = int(code)
            ok = bool(self._ltc2668.write_code(ch, code, update=True))
            self._last_dac_ok[ch] = ok
            if not ok:
                self._last_error = f"dac_write_failed_ch{ch}"
        except Exception as e:
            self._last_dac_ok[ch] = False
            self._last_error = f"dac_exception_ch{ch}:{e}"
            LOG.debug("SPI1 DAC2 write failed on channel %s", ch, exc_info=True)

    def _read_adc_voltage(self, ch: int) -> tuple[float, bool]:
        if self._adc_spi is None:
            return 0.0, False

        model = self._cfg.adc_model
        if model == "ad7928":
            return self._read_ad7928(ch)
        if model == "mcp3202":
            return self._read_mcp3202(ch)

        # Unknown models fall back to safe 0.0V.
        self._last_error = f"adc_model_unsupported:{model}"
        return 0.0, False

    def _read_ad7928_pair(self, ch0_req: int = 0, ch1_req: int = 1) -> tuple[tuple[float, bool], tuple[float, bool]]:
        if self._adc_spi is None:
            return (0.0, False), (0.0, False)
        try:
            ch0_req = int(ch0_req) & 0x7
            ch1_req = int(ch1_req) & 0x7
            tx0 = _pack_ad7928_control_frame(
                _build_ad7928_control_word(ch0_req, range_0_to_2ref=True, coding_straight_binary=True)
            )
            tx1 = _pack_ad7928_control_frame(
                _build_ad7928_control_word(ch1_req, range_0_to_2ref=True, coding_straight_binary=True)
            )

            # AD7928 is pipelined: a transfer programs the *next* channel selection.
            # Sequence:
            #   1) program CH0 (prime),
            #   2) program CH1 and read CH0 result,
            #   3) program CH0 and read CH1 result.
            self._adc_spi.xfer2(tx0)
            rx0 = self._adc_spi.xfer2(tx1)
            rx1 = self._adc_spi.xfer2(tx0)

            (ch0_a, code0_a), (ch0_b, code0_b) = _decode_ad7928_candidates(rx0)
            (ch1_a, code1_a), (ch1_b, code1_b) = _decode_ad7928_candidates(rx1)

            # Use CH1 tag to decide the active wire format for this device.
            # CH0 can be ambiguous across formats, so do not infer format from CH0.
            fmt = self._ad7928_resp_format
            if ch1_a == ch1_req and ch1_b != ch1_req:
                fmt = "a"
            elif ch1_b == ch1_req and ch1_a != ch1_req:
                fmt = "b"
            self._ad7928_resp_format = fmt

            if fmt == "b":
                ch0, code0 = ch0_b, code0_b
                ch1, code1 = ch1_b, code1_b
            else:
                ch0, code0 = ch0_a, code0_a
                ch1, code1 = ch1_a, code1_a

            self._last_adc_rx[0] = [int(rx0[0]), int(rx0[1])]
            self._last_adc_rx[1] = [int(rx1[0]), int(rx1[1])]
            self._last_adc_tags[0] = int(ch0)
            self._last_adc_tags[1] = int(ch1)
            self._last_adc_codes[0] = int(code0)
            self._last_adc_codes[1] = int(code1)

            ok0 = ch0 == ch0_req
            ok1 = ch1 == ch1_req
            if not (ok0 and ok1):
                self._last_error = f"ad7928_channel_mismatch:req={ch0_req}/{ch1_req},rx={ch0}/{ch1},fmt={fmt}"

            v0 = (float(code0) * 5.0) / 4095.0
            v1 = (float(code1) * 5.0) / 4095.0
            return (v0, ok0), (v1, ok1)
        except Exception as e:
            self._last_error = f"ad7928_pair_read_exception:{e}"
            LOG.debug("SPI1 AD7928 pair read failed", exc_info=True)
            return (0.0, False), (0.0, False)

    def _read_ad7928(self, ch: int) -> tuple[float, bool]:
        # Current MFAO wiring uses VIN0 and VIN1 only.
        if ch not in (0, 1):
            return 0.0, False
        try:
            ctrl = _build_ad7928_control_word(ch, range_0_to_2ref=True, coding_straight_binary=True)
            tx = _pack_ad7928_control_frame(ctrl)

            # Some AD7928 operating sequences can return a previous channel once.
            # Retry once when channel tag does not match the requested channel.
            for _ in range(2):
                rx = self._adc_spi.xfer2(tx)
                rx_ch, code = _decode_ad7928_response(rx, expected_ch=ch)
                if rx_ch == ch:
                    return (float(code) * 5.0) / 4095.0, True

            self._last_error = f"ad7928_channel_mismatch:req={ch},rx={rx_ch}"
            return (float(code) * 5.0) / 4095.0, False
        except Exception as e:
            self._last_error = f"adc_exception_ch{ch}:{e}"
            LOG.debug("SPI1 ADC read failed on channel %s", ch, exc_info=True)
            return 0.0, False

    def _read_mcp3202(self, ch: int) -> tuple[float, bool]:
        if ch not in (0, 1):
            return 0.0, False
        try:
            # MCP3202 single-ended read sequence.
            # Command bits: start=1, sgl=1, odd=ch, msbf=0
            tx = [0xA0 | (ch << 6), 0x00]
            rx = self._adc_spi.xfer2(tx)
            code = _decode_mcp3202_response(rx)
            return (float(code) * 5.0) / 4095.0, True
        except Exception as e:
            self._last_error = f"adc_exception_ch{ch}:{e}"
            LOG.debug("SPI1 ADC read failed on channel %s", ch, exc_info=True)
            return 0.0, False


_GLOBAL: Optional[Spi1GaiaService] = None


def _get_global() -> Spi1GaiaService:
    global _GLOBAL
    if _GLOBAL is None:
        _GLOBAL = Spi1GaiaService()
    return _GLOBAL


def start() -> None:
    _get_global().start()


def stop() -> None:
    global _GLOBAL
    if _GLOBAL is None:
        return
    _GLOBAL.stop()


def set_mfai(channel: int, value_v: float) -> float:
    return _get_global().set_mfai(channel, value_v)


def get_status() -> Dict[str, object]:
    return _get_global().get_state()
