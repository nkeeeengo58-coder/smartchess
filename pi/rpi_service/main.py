"""Minimal RPi HTTP agent skeleton.

Endpoints provided (skeleton):
- POST /api/v1/control  -- Accepts ControlCommand JSON {corr_id, version, payload}
- POST /api/v1/stop     -- Shortcut to send STOP command
- POST /api/v1/capture/start -- Start capture (rate, channels)
- POST /api/v1/capture/stop  -- Stop capture
- POST /api/v1/di/pending    -- Set DI pending
- POST /api/v1/di/apply      -- Apply pending DI
- GET  /api/v1/status        -- Return agent status

Run as: python -m pi.rpi_service.main
"""
# Enable SPI output before importing dac/ltc2668 (they check env at import time)
import os
os.environ.setdefault("LTC2668_ENABLE_SPI", "1")

import logging
import signal
import sys
import threading
from typing import Any, Dict
from typing import Tuple

from flask import Flask, jsonify, request

from . import __version__
from . import inverter_adapter
from . import capture
from . import di_bank
from . import dac
from . import power as power_ctrl
from . import spi1_gaia

LOG = logging.getLogger("rpi_service")

app = Flask(__name__)

DEFAULT_STOP_TIMEOUT_S = 3

_power_lock = threading.Lock()
_i2c1_health_lock = threading.Lock()
_last_i2c1_health = None
_i2c1_monitor_stop = threading.Event()
_i2c1_monitor_thread = None

_STARTUP_DEFAULT_MFDI_BYTE = 0x00
_STARTUP_DEFAULT_LUNA_BYTE = 0x1E
_STARTUP_DEFAULT_GAIA_BYTE = 0x07
_I2C1_MONITOR_INTERVAL_S = 0.5


def _recover_outputs_after_i2c1_reconnect(current_health: bool):
    """Re-apply cached DI outputs once when I2C1 recovers.

    If checker board power is cycled while this service keeps running, the
    IO expander can return to default Hi-Z until outputs are written again.
    """
    global _last_i2c1_health

    should_reapply = False
    with _i2c1_health_lock:
        prev = _last_i2c1_health
        _last_i2c1_health = bool(current_health)
        if prev is False and current_health is True:
            should_reapply = True

    if not should_reapply:
        return

    try:
        LOG.info("I2C1 recovered; reapplying cached DI outputs")
        di_bank.reapply_current_outputs()
    except Exception:
        LOG.exception("Failed to reapply outputs after I2C1 recovery")


def _update_i2c1_health_and_recover() -> bool:
    """Update I2C1 health state and recover outputs on False->True."""
    health = di_bank.get_i2c1_health()
    _recover_outputs_after_i2c1_reconnect(health)
    return bool(health)


def _i2c1_recovery_monitor_loop(poll_interval_s: float = _I2C1_MONITOR_INTERVAL_S):
    """Monitor I2C1 health and recover outputs without GUI polling."""
    while not _i2c1_monitor_stop.wait(max(0.05, float(poll_interval_s))):
        try:
            _update_i2c1_health_and_recover()
        except Exception:
            LOG.exception("I2C1 recovery monitor loop failed")


def _start_i2c1_recovery_monitor(poll_interval_s: float = _I2C1_MONITOR_INTERVAL_S):
    """Start background I2C1 recovery monitor if not already running."""
    global _i2c1_monitor_thread
    if _i2c1_monitor_thread is not None and _i2c1_monitor_thread.is_alive():
        return

    _i2c1_monitor_stop.clear()
    _i2c1_monitor_thread = threading.Thread(
        target=_i2c1_recovery_monitor_loop,
        args=(poll_interval_s,),
        daemon=True,
        name="i2c1-recovery-monitor",
    )
    _i2c1_monitor_thread.start()


def _stop_i2c1_recovery_monitor():
    """Stop background I2C1 recovery monitor if running."""
    global _i2c1_monitor_thread
    _i2c1_monitor_stop.set()
    t = _i2c1_monitor_thread
    if t is not None and t.is_alive():
        t.join(timeout=1.0)
    _i2c1_monitor_thread = None


def _voltage_class_to_vdc(voltage_class: Any) -> float:
    """Convert voltage class label to Vdc value."""
    value = str(voltage_class or "200V").strip().upper()
    return 400.0 if value == "400V" else 200.0


def _apply_startup_di_defaults() -> Tuple[bool, bool, bool]:
    """Apply documented startup DI defaults for MFDI/LUNA/GAIA."""
    di_bank.set_pending(_STARTUP_DEFAULT_MFDI_BYTE)
    di_bank.set_luna_pending(_STARTUP_DEFAULT_LUNA_BYTE)
    di_bank.set_gaia_pending(_STARTUP_DEFAULT_GAIA_BYTE)

    mfdi_ok = di_bank.apply_pending()
    luna_ok = di_bank.apply_luna_pending()
    gaia_ok = di_bank.apply_gaia_pending()
    return mfdi_ok, luna_ok, gaia_ok


def validate_control_command(data: Dict[str, Any]) -> Tuple[bool, str]:
    if not isinstance(data, dict):
        return False, "payload must be object"
    if "corr_id" not in data:
        return False, "missing corr_id"
    if "payload" not in data:
        return False, "missing payload"
    return True, ""


@app.route("/api/v1/control", methods=["POST"])
def control():
    data = request.get_json(force=True)
    ok, msg = validate_control_command(data)
    if not ok:
        return jsonify({"result": "error", "reason": msg}), 400

    corr_id = data.get("corr_id")
    payload = data.get("payload")
    cmd_type = payload.get("type") if isinstance(payload, dict) else None

    LOG.info("Received control: corr_id=%s type=%s", corr_id, cmd_type)

    # STOP takes priority
    if cmd_type == "STOP":
        try:
            res = inverter_adapter.send_stop(corr_id=corr_id)
            # Wait for ACK up to timeout (synchronous placeholder)
            return jsonify({"result": "ok", "corr_id": corr_id, "detail": res})
        except Exception as e:
            LOG.exception("Failed to send STOP")
            return jsonify({"result": "error", "reason": str(e)}), 500

    # Other commands: validate locally then forward
    try:
        valid, reason = inverter_adapter.validate_command(payload)
        if not valid:
            return jsonify({"result": "nack", "reason": reason}), 400
        forward_res = inverter_adapter.forward_command(payload, corr_id=corr_id)
        return jsonify({"result": "ok", "corr_id": corr_id, "forward": forward_res})
    except Exception as e:
        LOG.exception("Error handling control")
        return jsonify({"result": "error", "reason": str(e)}), 500


@app.route("/api/v1/stop", methods=["POST"])
def stop_endpoint():
    data = request.get_json(silent=True) or {}
    corr_id = data.get("corr_id")
    try:
        res = inverter_adapter.send_stop(corr_id=corr_id)
        return jsonify({"result": "ok", "detail": res})
    except Exception as e:
        LOG.exception("stop failed")
        return jsonify({"result": "error", "reason": str(e)}), 500


@app.route("/api/v1/capture/start", methods=["POST"])
def capture_start():
    """Start high-resolution capture (1ms sampling from DAC)."""
    data = request.get_json(silent=True) or {}
    max_duration_s = data.get("max_duration_s", 60.0)
    result = dac.capture_start_dac(max_duration_s=float(max_duration_s))
    return jsonify({"ok": True, "data": result})


@app.route("/api/v1/capture/stop", methods=["POST"])
def capture_stop():
    """Stop capture and return data."""
    data = request.get_json(silent=True) or {}
    return_data = data.get("return_data", True)
    result = dac.capture_stop_dac(return_data=bool(return_data))
    result["source"] = "dac"
    return jsonify({"ok": True, "data": result})


@app.route("/api/v1/capture/status", methods=["GET"])
def capture_status():
    """Get capture status."""
    result = dac.capture_status_dac()
    return jsonify({"ok": True, "data": result})


@app.route("/api/v1/di/pending", methods=["POST", "PUT"])
def di_pending():
    data = request.get_json(force=True)
    di_byte = data.get("di_byte")
    di_bank.set_pending(di_byte)
    return jsonify({"result": "ok"})


@app.route("/api/v1/di/apply", methods=["POST"])
def di_apply():
    # Accept an optional di_byte in the request to apply in one call.
    data = request.get_json(silent=True) or {}
    di_byte = data.get("di_byte")
    if di_byte is not None:
        di_bank.set_pending(di_byte)

    success = di_bank.apply_pending()
    return jsonify({"result": "ok" if success else "error"})


@app.route("/api/v1/di/luna/apply", methods=["POST"])
def di_luna_apply():
    # Accept an optional luna_byte in the request to apply in one call.
    data = request.get_json(silent=True) or {}
    luna_byte = data.get("luna_byte")
    if luna_byte is not None:
        di_bank.set_luna_pending(luna_byte)

    success = di_bank.apply_luna_pending()
    return jsonify({"result": "ok" if success else "error"})


@app.route("/api/v1/di/gaia/apply", methods=["POST"])
def di_gaia_apply():
    # Accept an optional gaia_byte in the request to apply in one call.
    data = request.get_json(silent=True) or {}
    gaia_byte = data.get("gaia_byte")
    if gaia_byte is not None:
        di_bank.set_gaia_pending(gaia_byte)

    success = di_bank.apply_gaia_pending()
    return jsonify({"result": "ok" if success else "error"})


@app.route("/api/v1/power", methods=["GET", "POST"])
def power():
    """Get or set power request signal (PW_EN)."""
    if request.method == "GET":
        with _power_lock:
            return jsonify({"ok": True, "on": power_ctrl.get_power()})
    else:  # POST
        data = request.get_json(force=True) if request.data else {}
        on_val = data.get("on", False)
        with _power_lock:
            was_on = bool(power_ctrl.get_power())
            requested = bool(on_val)
            ok = power_ctrl.set_power(requested)
            current = power_ctrl.get_power()
            if not ok:
                return jsonify({"ok": False, "on": current, "reason": "gpio_control_failed"}), 500

            # When checker board power transitions OFF->ON while RPi service
            # stays alive, re-apply cached outputs so hardware leaves Hi-Z.
            if requested and (not was_on) and current:
                try:
                    di_bank.reset_i2c1_bus()
                    di_bank.reapply_current_outputs()
                except Exception:
                    LOG.exception("Failed to reapply outputs after power ON")

            return jsonify({"ok": True, "on": current})


@app.route("/api/v1/dac/freq", methods=["POST"])
def dac_freq():
    data = request.get_json(force=True)
    freq = data.get("freq_hz")
    if freq is None:
        return jsonify({"result": "error", "reason": "freq_hz required"}), 400
    try:
        dac.set_freq(float(freq))
        return jsonify({"result": "ok"})
    except Exception as e:
        LOG.exception("Failed to set freq")
        return jsonify({"result": "error", "reason": str(e)}), 500


@app.route("/api/v1/run/start", methods=["POST"])
def run_start():
    """Start DAC output at target frequency with acceleration control."""
    data = request.get_json(force=True) if request.data else {}
    target_freq = data.get("target_freq", 60.0)
    highest_freq = data.get("highest_freq", 60.0)
    accel_time = data.get("accel_time", 10.0)  # Default 10s
    voltage_class = str(data.get("voltage_class", "200V"))
    try:

        # Ensure DAC output thread is running so ramping actually occurs.
        # Calling start_output() is idempotent (it checks _output_running).
        try:
            dac.start_output()
        except Exception:
            # If starting the thread fails, continue and let set_* calls raise as needed
            LOG.debug("dac.start_output() failed or already running")
        # Set acceleration parameters first
        dac.set_accel_params(float(highest_freq), float(accel_time))
        # Apply Vdc from voltage class
        dac.set_vdc(_voltage_class_to_vdc(voltage_class))
        # Then set target frequency (will ramp towards it)
        dac.set_freq(float(target_freq))
        LOG.info("Run started: target_freq=%s Hz, highest_freq=%s Hz, accel_time=%s s, voltage_class=%s",
                 target_freq, highest_freq, accel_time, voltage_class)
        return jsonify({"ok": True, "data": {
            "run_state": "running", 
            "target_freq": target_freq,
            "highest_freq": highest_freq,
            "accel_time": accel_time,
            "voltage_class": voltage_class,
            "vdc": _voltage_class_to_vdc(voltage_class),
        }})
    except Exception as e:
        LOG.exception("Failed to start run")
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/v1/run/stop", methods=["POST"])
def run_stop():
    """Stop DAC output (set frequency to 0)."""
    try:
        dac.set_freq(0.0)
        LOG.info("Run stopped")
        return jsonify({"ok": True, "data": {"run_state": "idle"}})
    except Exception as e:
        LOG.exception("Failed to stop run")
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/v1/run/waveform_mode", methods=["POST"])
def run_waveform_mode():
    """Set run waveform mode.

    Payload:
        {"mode": "auto"}
        or
        {"mode": "fixed", "iu": 1.65, "iv": 1.65, "iw": 1.65,
         "vu": 0.0, "vv": 0.0, "vw": 0.0}

    In fixed mode, DAC output thread continues to run and writes the supplied
    DAC voltages directly to LTC2668 over SPI.
    """
    data = request.get_json(force=True) if request.data else {}
    mode = str(data.get("mode", "auto")).strip().lower()
    if mode not in ("auto", "fixed"):
        return jsonify({"ok": False, "error": "mode must be 'auto' or 'fixed'"}), 400
    try:
        try:
            dac.start_output()
        except Exception:
            LOG.debug("dac.start_output() failed or already running")

        state = dac.set_waveform_mode(
            mode,
            iu=data.get("iu"),
            iv=data.get("iv"),
            iw=data.get("iw"),
            vu=data.get("vu"),
            vv=data.get("vv"),
            vw=data.get("vw"),
        )
        return jsonify({"ok": True, "data": state})
    except Exception as e:
        LOG.exception("Failed to set waveform mode")
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/v1/dac/vdc", methods=["POST"])
def dac_vdc():
    """Set DC bus voltage class (preferred) or Vdc (legacy)."""
    data = request.get_json(force=True) if request.data else {}
    voltage_class = data.get("voltage_class")
    vdc = data.get("vdc")
    if voltage_class is None and vdc is None:
        return jsonify({"ok": False, "error": "voltage_class required"}), 400
    try:
        if voltage_class is not None:
            resolved_vdc = _voltage_class_to_vdc(voltage_class)
            resolved_class = str(voltage_class)
        else:
            resolved_vdc = 400.0 if float(vdc) >= 300.0 else 200.0
            resolved_class = "400V" if resolved_vdc >= 400.0 else "200V"

        dac.set_vdc(resolved_vdc)
        LOG.info("Vdc set from voltage_class=%s -> %.1fV", resolved_class, resolved_vdc)
        return jsonify({"ok": True, "data": {"voltage_class": resolved_class, "vdc": resolved_vdc}})
    except Exception as e:
        LOG.exception("Failed to set Vdc")
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/v1/dac/voltage-class", methods=["POST"])
def dac_voltage_class():
    """Set DC bus voltage class (200V / 400V)."""
    data = request.get_json(force=True) if request.data else {}
    voltage_class = data.get("voltage_class")
    if voltage_class is None:
        return jsonify({"ok": False, "error": "voltage_class required"}), 400
    try:
        resolved_vdc = _voltage_class_to_vdc(voltage_class)
        dac.set_vdc(resolved_vdc)
        return jsonify({"ok": True, "data": {"voltage_class": str(voltage_class), "vdc": resolved_vdc}})
    except Exception as e:
        LOG.exception("Failed to set voltage class")
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/v1/dac/vpnx", methods=["POST"])
def dac_vpnx():
    """Set VpnX output override voltage (0.0-3.3V)."""
    data = request.get_json(force=True) if request.data else {}
    vpnx = data.get("vpnx")
    if vpnx is None:
        return jsonify({"ok": False, "error": "vpnx required"}), 400
    try:
        value = max(0.0, min(3.3, float(vpnx)))
        dac.set_vpnx_override(value)
        return jsonify({"ok": True, "data": {"vpnx": value}})
    except Exception as e:
        LOG.exception("Failed to set VpnX")
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/v1/dac/thmx", methods=["POST"])
def dac_thmx():
    """Set THMX output override voltage (0.0-3.3V)."""
    data = request.get_json(force=True) if request.data else {}
    thmx = data.get("thmx")
    if thmx is None:
        return jsonify({"ok": False, "error": "thmx required"}), 400
    try:
        value = max(0.0, min(3.3, float(thmx)))
        dac.set_thmx_override(value)
        return jsonify({"ok": True, "data": {"thmx": value}})
    except Exception as e:
        LOG.exception("Failed to set THMX")
        return jsonify({"ok": False, "error": str(e)}), 500


def _set_logical_dac_channel(ch: int, field_name: str):
    """Set logical DAC channel voltage override (CH8-CH10)."""
    data = request.get_json(force=True) if request.data else {}
    raw = data.get(field_name, data.get("value"))
    if raw is None:
        return jsonify({"ok": False, "error": f"{field_name} or value required"}), 400
    try:
        value = max(0.0, min(3.3, float(raw)))
        dac.set_aux_override(ch, value)
        return jsonify({"ok": True, "data": {field_name: value}})
    except Exception as e:
        LOG.exception("Failed to set logical DAC channel CH%s", ch)
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route("/api/v1/dac/ch8", methods=["POST"])
def dac_ch8():
    """Set CH8 output override voltage (0.0-3.3V, software logical channel)."""
    return _set_logical_dac_channel(8, "ch8")


@app.route("/api/v1/dac/ch9", methods=["POST"])
def dac_ch9():
    """Set CH9 output override voltage (0.0-3.3V, software logical channel)."""
    return _set_logical_dac_channel(9, "ch9")


@app.route("/api/v1/dac/ch10", methods=["POST"])
def dac_ch10():
    """Set CH10 output override voltage (0.0-3.3V, software logical channel)."""
    return _set_logical_dac_channel(10, "ch10")


@app.route("/api/v1/dac/vf", methods=["POST"])
def dac_vf():
    data = request.get_json(force=True)
    fbase = data.get("fbase")
    vbase = data.get("vbase")
    vboost = data.get("vboost", 0.0)
    if fbase is None or vbase is None:
        return jsonify({"result": "error", "reason": "fbase and vbase required"}), 400
    try:
        dac.set_vf_params(float(fbase), float(vbase), float(vboost))
        return jsonify({"result": "ok"})
    except Exception as e:
        LOG.exception("Failed to set vf params")
        return jsonify({"result": "error", "reason": str(e)}), 500


@app.route("/api/v1/io/ao", methods=["POST"])
def io_ao_set():
    """Set GAIA MFAI outputs.

    Payload example:
        {"channel": "ao1", "mode": "-10-10V", "value": 1.2}

    Mapping:
    - ao1 -> SPI1 DAC2 VOUT0 (MFAI0)
    - ao2 -> SPI1 DAC2 VOUT1 (MFAI1)
    """
    data = request.get_json(force=True) if request.data else {}
    channel = str(data.get("channel", "")).strip().lower()
    value = data.get("value")

    if channel not in ("ao1", "ao2"):
        return jsonify({"ok": False, "error": {"code": "BAD_CHANNEL", "message": f"Unsupported channel {channel}"}}), 400
    if value is None:
        return jsonify({"ok": False, "error": {"code": "BAD_VALUE", "message": "value is required"}}), 400

    try:
        ch_num = 1 if channel == "ao1" else 2
        applied = spi1_gaia.set_mfai(ch_num, float(value))
        spi1_st = spi1_gaia.get_status()
        hw = spi1_st.get("hardware") if isinstance(spi1_st, dict) else {}
        dac_ok = spi1_st.get("last_dac_ok") if isinstance(spi1_st, dict) else []
        running = bool(spi1_st.get("running")) if isinstance(spi1_st, dict) else False
        idx = ch_num - 1
        last_ok = bool(dac_ok[idx]) if isinstance(dac_ok, list) and len(dac_ok) > idx else False
        warning = None
        if not running:
            warning = "spi1_loop_not_running"
        elif not bool(hw.get("dac_dev_exists")):
            warning = f"spi1_dac_device_missing:{hw.get('dac_dev_path', '')}"
        elif not bool(hw.get("adc_dev_exists")):
            warning = f"spi1_adc_device_missing:{hw.get('adc_dev_path', '')}"
        elif not bool(hw.get("dac_spi_enabled")):
            warning = "spi1_dac_not_enabled"
        elif not last_ok:
            warning = "spi1_dac_write_not_confirmed"

        resp = {
            "ok": True,
            "data": {
                channel: applied,
                "spi1": {
                    "running": running,
                    "dac_spi_enabled": bool(hw.get("dac_spi_enabled")),
                    "adc_spi_enabled": bool(hw.get("adc_spi_enabled")),
                    "speed_hz": int(spi1_st.get("speed_hz", 0)),
                    "period_us": int(spi1_st.get("period_us", 0)),
                    "last_dac_ok": dac_ok,
                    "span_ok": spi1_st.get("span_ok", []),
                    "last_dac_codes": spi1_st.get("last_dac_codes", []),
                    "last_error": str(spi1_st.get("last_error", "")),
                },
            },
        }
        if warning:
            resp["warning"] = warning
        return jsonify(resp)
    except Exception as e:
        LOG.exception("Failed to set %s via SPI1 DAC2", channel)
        return jsonify({"ok": False, "error": {"code": "SET_FAILED", "message": str(e)}}), 500


@app.route("/api/v1/status", methods=["GET"])
def status():
    mfdi_raw = di_bank.read_switch_inputs()
    mfdo_raw = di_bank.read_mfdo_raw()
    i2c0_exp1_raw = di_bank.read_i2c0_exp1_raw()
    i2c0_exp2_raw = di_bank.read_i2c0_exp2_raw()
    luna_di = di_bank.get_luna_state()
    gaia_di = di_bank.get_gaia_state()
    spi1_status = spi1_gaia.get_status()
    mfao = spi1_status.get("mfao") if isinstance(spi1_status, dict) else None
    ao1 = float(mfao[0]) if isinstance(mfao, list) and len(mfao) > 0 else 0.0
    ao2 = float(mfao[1]) if isinstance(mfao, list) and len(mfao) > 1 else 0.0
    st = {
        "agent": "smartchecker-rpi",
        "version": __version__,
        "inverter": inverter_adapter.status(),
        "capture": capture.status(),
        # MFDI monitor: I2C 0x23 register 0x00
        "di_byte": mfdi_raw,
        # LUNA DI output state (BTA/MCA/VACON*/SC*/FU* as bit0..bit4)
        "luna_di_byte": luna_di,
        # GAIA DI output state (CUV*/PUV*/FANFLT* as bit0..bit2)
        "gaia_di_byte": gaia_di,
        # Compatibility field used by GUI fallback path (same source as mfdo_raw)
        "do_byte": mfdo_raw,
        # MFDO monitor: I2C 0x23 register 0x01
        "mfdo_raw": mfdo_raw,
        # I2C0 monitor raws (Expander#1: PWM, Expander#2: DO)
        "i2c0_exp1_raw": i2c0_exp1_raw,
        "i2c0_exp2_raw": i2c0_exp2_raw,
        "i2c0_speed_kbps": 200,
        "i2c0_period_us": 500,
        "dac": dac.get_status(),
        # MFAO indicator values for GUI (MFAO1/MFAO2)
        "ao1": ao1,
        "ao2": ao2,
        "spi1": spi1_status,
    }

    i2c1_health = _update_i2c1_health_and_recover()
    st["i2c1_health"] = i2c1_health
    st["i2c1_status"] = di_bank.get_i2c1_status()

    return jsonify(st)


def _handle_sigterm(signum, frame):
    LOG.info("SIGTERM received, shutting down")
    # Implement graceful shutdown hooks
    try:
        capture.stop_all()
    except Exception:
        pass
    try:
        dac.stop_output()
    except Exception:
        pass
    try:
        spi1_gaia.stop()
    except Exception:
        pass
    try:
        _stop_i2c1_recovery_monitor()
    except Exception:
        pass
    try:
        power_ctrl.cleanup()
    except Exception:
        pass
    sys.exit(0)


def run(host: str = "0.0.0.0", port: int = 8000, debug: bool = False):
    global _last_i2c1_health
    logging.basicConfig(level=logging.INFO)
    signal.signal(signal.SIGTERM, _handle_sigterm)
    LOG.info("Starting RPi agent on %s:%s", host, port)
    
    # Start DAC output thread for SPI output
    dac.start_output()
    spi1_gaia.start()

    # Initialize power GPIO line to known state (default OFF).
    try:
        power_ctrl.set_power(power_ctrl.get_power())
    except Exception:
        LOG.exception("Failed to initialize power GPIO")

    # Initialize I2C1 bus on service startup.
    try:
        LOG.info("Initializing I2C1 bus...")
        ok = di_bank.reset_i2c1_bus()

        # Force DI outputs to documented defaults so startup does not depend
        # on the GUI's best-effort auto-send.
        mfdi_ok, luna_ok, gaia_ok = _apply_startup_di_defaults()

        health = di_bank.get_i2c1_health()
        with _i2c1_health_lock:
            _last_i2c1_health = bool(health)
        if ok and mfdi_ok and luna_ok and gaia_ok and health:
            LOG.info("I2C1 bus initialized successfully")
        else:
            LOG.warning(
                "I2C1 startup initialization incomplete "
                "(reset_ok=%s mfdi_ok=%s luna_ok=%s gaia_ok=%s health=%s)",
                ok,
                mfdi_ok,
                luna_ok,
                gaia_ok,
                health,
            )
    except Exception:
        LOG.exception("Failed to initialize I2C1 bus")

    _start_i2c1_recovery_monitor()
    
    # In production, run under gunicorn/uvicorn + workers
    try:
        app.run(host=host, port=port, debug=debug)
    finally:
        _stop_i2c1_recovery_monitor()


if __name__ == "__main__":
    run()
