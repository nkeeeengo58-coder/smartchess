"""
Simple mock RPi server for local testing of the Tkinter GUI.
Provides minimal HTTP endpoints and a WebSocket that emits status.update events.

Usage:
  python host_client/mock_server.py

Dependencies:
  pip install aiohttp

Then run the GUI in another terminal (PC samples moved to `gui/pc`):
    python gui/pc/ws_tk_sample.py

The mock server listens on 0.0.0.0:8000 by default and exposes:
  - HTTP: /api/v1/di (GET), /api/v1/di/pending (PUT), /api/v1/di/start (POST), /api/v1/di/stop (POST)
  - WS: /ws/v1

This is intentionally tiny — good enough to demo the GUI.

This version uses pi.rpi_service.dac for realistic SPWM voltage and sinusoidal current waveforms.
"""
import asyncio
import math
import time as _time
import json
import sys
import os

from aiohttp import web, WSMsgType

# Add parent directory to sys.path to import pi.rpi_service.dac
_HERE = os.path.dirname(os.path.abspath(__file__))
_ICHECKER_ROOT = os.path.dirname(_HERE)
if _ICHECKER_ROOT not in sys.path:
    sys.path.insert(0, _ICHECKER_ROOT)

# Import the DAC module for realistic waveform generation
try:
    from pi.rpi_service import dac as dac_module
    DAC_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Could not import dac module: {e}")
    DAC_AVAILABLE = False

DEFAULT_VPNX_THMX = 1.6
DEFAULT_CH8_CH10 = 1.6


def _voltage_class_to_vdc(voltage_class) -> float:
    value = str(voltage_class or "200V").strip().upper()
    return 400.0 if value == "400V" else 200.0

# Shared state
STATE = {
    "di_byte": 0,
    "pending_di_byte": 0,
    "dac": {
        "cur_freq": 0.0,
        "target_freq": 60.0,
        "highest_freq": 60.0,
        "cmd_freq": 0.0,
        "acc_time": 10.0,  # acceleration time in seconds
        "dec_time": 10.0,  # deceleration time in seconds
        "vf_enable": True,
        "vf_fbase": 50.0,
        "vf_vbase": 200.0,
        "vf_vboost": 0.0,
        "vmax_applied": 180.0,
        "vdc": 200.0,  # DC bus voltage (Vpn)
        "vpnx_override": DEFAULT_VPNX_THMX,
        "thmx_override": DEFAULT_VPNX_THMX,
        "ch8_override": DEFAULT_CH8_CH10,
        "ch9_override": DEFAULT_CH8_CH10,
        "ch10_override": DEFAULT_CH8_CH10,
        "output_enabled": False,
    },
    "ao1": 0.0,
    "ao2": 0.0,
    # Run simulation state
    "run_state": "idle",  # idle, accelerating, running, decelerating
    "run_start_time": None,
    "run_hold_until": None,
    # Capture state for high-resolution data logging (1ms)
    "capture_active": False,
    "capture_id": None,
    "capture_start_time": None,
    "capture_buffer": [],  # List of (time, freq, iu, iv, iw, vu, vv, vw)
    "capture_max_samples": 60000,  # 60 seconds at 1ms = 60000 samples
    # Waveform output mode: "auto" = control model, "fixed" = fixed DAC voltages
    "waveform_mode": "fixed",
    "fixed_iu": 1.65,  # Initial value per spec: 1.65V (DAC center = 0A)
    "fixed_iv": 1.65,
    "fixed_iw": 1.65,
    "fixed_vu": 0.0,   # Initial value per spec: 0V
    "fixed_vv": 0.0,
    "fixed_vw": 0.0,
}

WS_CLIENTS = set()

# Initialize DAC module with default parameters
def _init_dac_module():
    """Initialize the dac module with default V/f and PWM parameters."""
    if not DAC_AVAILABLE:
        return
    try:
        dac_module.set_vf_params(
            fbase=STATE["dac"]["vf_fbase"],
            vbase=STATE["dac"]["vf_vbase"],
            vboost=STATE["dac"]["vf_vboost"]
        )
        dac_module.set_vmax(STATE["dac"]["vmax_applied"])
        dac_module.enable_vf(STATE["dac"]["vf_enable"])
        dac_module.set_vdc(STATE["dac"]["vdc"])
        dac_module.set_vpnx_override(STATE["dac"]["vpnx_override"])
        dac_module.set_thmx_override(STATE["dac"]["thmx_override"])
        if hasattr(dac_module, "set_aux_override"):
            dac_module.set_aux_override(8, STATE["dac"]["ch8_override"])
            dac_module.set_aux_override(9, STATE["dac"]["ch9_override"])
            dac_module.set_aux_override(10, STATE["dac"]["ch10_override"])
        # PWM parameters: 2kHz carrier, 300V DC bus
        dac_module.set_pwm_params(fc_hz=2000.0, vdc=300.0)
        # Current parameters: 20A amplitude, 30° phase lag
        dac_module.set_current_params(i_amp=20.0, i_offset=0.0, phase_lag_deg=30.0)
        print("DAC module initialized successfully")
    except Exception as e:
        print(f"Warning: DAC module initialization failed: {e}")

async def get_di(request):
    return web.json_response({"ok": True, "data": {"di_byte": STATE["di_byte"], "pending_di_byte": STATE["pending_di_byte"]}})

async def put_di_pending(request):
    try:
        body = await request.json()
        v = int(body.get("di_byte", 0))
        STATE["pending_di_byte"] = v & 0xFF
        return web.json_response({"ok": True, "data": {"pending_di_byte": STATE["pending_di_byte"]}})
    except Exception as e:
        return web.json_response({"ok": False, "error": {"code": "BAD_REQUEST", "message": str(e)}} , status=400)

async def post_di_start(request):
    # apply pending (or override if body contains di_byte)
    try:
        body = await request.json()
    except Exception:
        body = {}
    if "di_byte" in body:
        STATE["di_byte"] = int(body.get("di_byte", 0)) & 0xFF
    else:
        STATE["di_byte"] = STATE["pending_di_byte"]
    return web.json_response({"ok": True, "data": {"di_byte": STATE["di_byte"]}})

async def post_di_stop(request):
    STATE["di_byte"] = 0
    return web.json_response({"ok": True, "data": {"di_byte": STATE["di_byte"]}})

async def ws_handler(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    WS_CLIENTS.add(ws)
    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                # echo or ignore
                pass
            elif msg.type == WSMsgType.ERROR:
                print('ws connection closed with exception %s' % ws.exception())
    finally:
        WS_CLIENTS.discard(ws)
    return ws

async def broadcast_loop():
    # Start DAC output thread for realistic waveform generation
    if DAC_AVAILABLE:
        try:
            dac_module.start_output()
            print("DAC waveform generation thread started")
        except Exception as e:
            print(f"Warning: Could not start DAC output: {e}")
    
    while True:
        # Update frequency based on run state (trapezoidal profile)
        now = _time.time()
        run_state = STATE.get("run_state", "idle")
        target_freq = STATE["dac"].get("target_freq", 60.0)
        acc_time = STATE["dac"].get("acc_time", 10.0)
        dec_time = STATE["dac"].get("dec_time", 10.0)
        
        if run_state == "accelerating":
            start_time = STATE.get("run_start_time", now)
            elapsed = now - start_time
            if elapsed < acc_time:
                # Linear ramp up
                STATE["dac"]["cur_freq"] = (elapsed / acc_time) * target_freq
            else:
                STATE["dac"]["cur_freq"] = target_freq
                STATE["run_state"] = "running"
                STATE["run_hold_until"] = now + 5.0  # hold for 5 seconds then decelerate
        elif run_state == "running":
            # Hold at target frequency indefinitely until STOP is called
            STATE["dac"]["cur_freq"] = target_freq
            # NO auto-deceleration - user must press STOP
        elif run_state == "decelerating":
            start_time = STATE.get("run_start_time", now)
            elapsed = now - start_time
            # Use decel_start_freq (current freq when STOP was pressed) for deceleration
            decel_start_freq = STATE.get("decel_start_freq", target_freq)
            # Calculate decel time based on ratio to highest_freq
            highest_freq = STATE["dac"].get("highest_freq", 60.0)
            if highest_freq > 0:
                actual_dec_time = dec_time * (decel_start_freq / highest_freq)
            else:
                actual_dec_time = dec_time
            actual_dec_time = max(actual_dec_time, 0.1)  # Minimum 100ms
            if elapsed < actual_dec_time:
                # Linear ramp down from decel_start_freq to 0
                STATE["dac"]["cur_freq"] = decel_start_freq * (1.0 - elapsed / actual_dec_time)
            else:
                STATE["dac"]["cur_freq"] = 0.0
                STATE["run_state"] = "idle"
        else:
            # idle - maintain current frequency (could be 0)
            pass

        cur_freq = STATE["dac"].get("cur_freq", 0.0)
        
        # Update DAC module frequency for waveform generation
        if DAC_AVAILABLE:
            try:
                dac_module.set_freq(cur_freq)
            except Exception:
                pass
        
        # Get waveform data from DAC module or fallback to simple simulation
        # Fixed mode: always output user-specified fixed DAC voltages
        if STATE.get("waveform_mode") == "fixed":
            i_list = [
                float(STATE.get("fixed_iu", 1.65)),
                float(STATE.get("fixed_iv", 1.65)),
                float(STATE.get("fixed_iw", 1.65)),
            ]
            v_list = [
                float(STATE.get("fixed_vu", 0.0)),
                float(STATE.get("fixed_vv", 0.0)),
                float(STATE.get("fixed_vw", 0.0)),
            ]
        # Auto mode / idle: output initial values when idle, auto-waveform when running
        elif run_state == "idle" or cur_freq <= 0:
            # Per spec: initial values are Iu/Iv/Iw=1.65V (center=0A), Vu/Vv/Vw=0V
            v_list = [0.0, 0.0, 0.0]
            i_list = [1.65, 1.65, 1.65]
        elif DAC_AVAILABLE:
            try:
                dac_status = dac_module.get_status()
                v_list = [dac_status["vu"], dac_status["vv"], dac_status["vw"]]
                i_list = [dac_status["iu"], dac_status["iv"], dac_status["iw"]]
                # Get PWM voltage values from vouts[3:6]
                vouts = dac_status.get("vouts", [0.0] * 6)
                # For display: use envelope voltages (fundamental) for v/vu/vv/vw
                # The actual DAC output is PWM, but for waveform display we show envelope
            except Exception as e:
                # Fallback to simple calculation
                v_list, i_list = _fallback_waveform(cur_freq, now)
        else:
            v_list, i_list = _fallback_waveform(cur_freq, now)
        
        # Determine VpnX / THMX for display (allow manual overrides)
        if "vpnx_override" in STATE["dac"] and STATE["dac"]["vpnx_override"] is not None:
            vpnx_val = float(STATE["dac"]["vpnx_override"])  # expected 0-3.3V
        else:
            vpnx_val = DEFAULT_VPNX_THMX

        if "thmx_override" in STATE["dac"] and STATE["dac"]["thmx_override"] is not None:
            thmx_val = float(STATE["dac"]["thmx_override"])  # expected 0-3.3V
        else:
            thmx_val = DEFAULT_VPNX_THMX

        if "ch8_override" in STATE["dac"] and STATE["dac"]["ch8_override"] is not None:
            ch8_val = float(STATE["dac"]["ch8_override"])
        else:
            ch8_val = DEFAULT_CH8_CH10

        if "ch9_override" in STATE["dac"] and STATE["dac"]["ch9_override"] is not None:
            ch9_val = float(STATE["dac"]["ch9_override"])
        else:
            ch9_val = DEFAULT_CH8_CH10

        if "ch10_override" in STATE["dac"] and STATE["dac"]["ch10_override"] is not None:
            ch10_val = float(STATE["dac"]["ch10_override"])
        else:
            ch10_val = DEFAULT_CH8_CH10

        payload = {
            "type": "status.update",
            "timestamp": asyncio.get_event_loop().time(),
            "di_byte": STATE["di_byte"],
            "pending_di_byte": STATE["pending_di_byte"],
            "dac": dict(STATE["dac"]),
            "ao1": STATE.get("ao1"),
            "ao2": STATE.get("ao2"),
        }
        # inject v/i into dac status
        payload["dac"]["v"] = v_list
        payload["dac"]["vu"] = v_list[0]
        payload["dac"]["vv"] = v_list[1]
        payload["dac"]["vw"] = v_list[2]
        payload["dac"]["i"] = i_list
        payload["dac"]["iu"] = i_list[0]
        payload["dac"]["iv"] = i_list[1]
        payload["dac"]["iw"] = i_list[2]
        # Include VpnX and THMX (either overrides or computed defaults)
        payload["dac"]["vpnx"] = round(vpnx_val, 6)
        payload["dac"]["thmx"] = round(thmx_val, 6)
        payload["dac"]["ch8"] = round(ch8_val, 6)
        payload["dac"]["ch9"] = round(ch9_val, 6)
        payload["dac"]["ch10"] = round(ch10_val, 6)

        # Add to capture buffer if capture is active (high-resolution 1ms data)
        if STATE["capture_active"]:
            t_rel = now - (STATE["capture_start_time"] or now)
            sample = (t_rel, cur_freq, i_list[0], i_list[1], i_list[2], v_list[0], v_list[1], v_list[2])
            STATE["capture_buffer"].append(sample)
            # Enforce max samples limit
            if len(STATE["capture_buffer"]) > STATE["capture_max_samples"]:
                STATE["capture_buffer"] = STATE["capture_buffer"][-STATE["capture_max_samples"]:]

        text = json.dumps(payload)
        to_remove = []
        for ws in list(WS_CLIENTS):
            try:
                await ws.send_str(text)
            except Exception:
                to_remove.append(ws)
        for ws in to_remove:
            WS_CLIENTS.discard(ws)
        await asyncio.sleep(0.001)  # 1ms update rate (1kHz) for high-resolution waveforms


def _fallback_waveform(cur_freq, now):
    """Fallback waveform calculation when DAC module is not available."""
    v_applied = STATE["dac"].get("vmax_applied", 180.0)
    omega = 2.0 * math.pi * max(0.0, float(cur_freq))
    peak = float(v_applied)
    SIM_LOAD_Z = 10.0
    
    # Current: sinusoidal waveform
    iu_ref = math.sin(omega * now + 0.0) if cur_freq > 0 else 0.0
    iv_ref = math.sin(omega * now - 2.0 * math.pi / 3.0) if cur_freq > 0 else 0.0
    iw_ref = math.sin(omega * now + 2.0 * math.pi / 3.0) if cur_freq > 0 else 0.0
    iu_inst = (peak / SIM_LOAD_Z) * iu_ref
    iv_inst = (peak / SIM_LOAD_Z) * iv_ref
    iw_inst = (peak / SIM_LOAD_Z) * iw_ref
    
    # Voltage: PWM pulse waveform
    PWM_FREQ = 2000.0
    carrier = (now * PWM_FREQ) % 1.0
    carrier = 2.0 * abs(carrier - 0.5)
    
    def pwm_output(ref_sin, carrier_val, vdc):
        if cur_freq <= 0:
            return 0.0
        mod_index = min(1.0, cur_freq / 50.0)
        ref_normalized = (ref_sin + 1.0) / 2.0 * mod_index
        if ref_normalized > carrier_val:
            return vdc
        else:
            return -vdc
    
    vu_inst = pwm_output(iu_ref, carrier, peak)
    vv_inst = pwm_output(iv_ref, carrier, peak)
    vw_inst = pwm_output(iw_ref, carrier, peak)
    
    v_list = [round(vu_inst, 6), round(vv_inst, 6), round(vw_inst, 6)]
    i_list = [round(iu_inst, 6), round(iv_inst, 6), round(iw_inst, 6)]
    return v_list, i_list


async def post_run_start(request):
    """Start run simulation: accelerate to target frequency, hold, then decelerate."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    
    target = float(body.get("target_freq", 60.0))
    acc_time = float(body.get("acc_time", 10.0))
    dec_time = float(body.get("dec_time", 10.0))
    hold_time = float(body.get("hold_time", 5.0))
    voltage_class = body.get("voltage_class", "200V")
    vdc = _voltage_class_to_vdc(voltage_class)
    
    STATE["dac"]["target_freq"] = target
    STATE["dac"]["acc_time"] = acc_time
    STATE["dac"]["dec_time"] = dec_time
    STATE["dac"]["vdc"] = vdc
    STATE["dac"]["cur_freq"] = 0.0
    STATE["run_state"] = "accelerating"
    STATE["run_start_time"] = _time.time()
    STATE["run_hold_until"] = None
    STATE["_hold_time"] = hold_time

    if DAC_AVAILABLE:
        try:
            dac_module.set_vdc(vdc)
        except Exception:
            pass
    
    return web.json_response({"ok": True, "data": {"run_state": "accelerating", "target_freq": target}})


async def post_run_stop(request):
    """Stop run simulation with deceleration."""
    # Capture current frequency for deceleration
    cur_freq = STATE["dac"].get("cur_freq", 0.0)
    if cur_freq <= 0:
        # Already stopped
        STATE["run_state"] = "idle"
        STATE["dac"]["cur_freq"] = 0.0
        return web.json_response({"ok": True, "data": {"run_state": "idle"}})
    
    # Store current freq as the "decel_start_freq" for linear ramp down
    STATE["decel_start_freq"] = cur_freq
    STATE["run_state"] = "decelerating"
    STATE["run_start_time"] = _time.time()
    return web.json_response({"ok": True, "data": {"run_state": "decelerating"}})


async def post_profile_run(request):
    """Handle POST /api/v1/profile/run - alias for run/start to support GUI."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    
    target = float(body.get("command_freq", body.get("target_freq", 60.0)))
    target = abs(target)  # Use absolute value for frequency
    highest = float(body.get("highest_freq", 60.0))
    dec_time = float(body.get("decel_time", 10.0))
    voltage_class = body.get("voltage_class", None)
    if voltage_class is not None:
        vdc = _voltage_class_to_vdc(voltage_class)
    else:
        vdc = float(body.get("vdc", 200.0))
        vdc = max(0.0, min(400.0, vdc))  # Clamp to 0-400V
    # Compute acceleration time proportionally
    acc_time = dec_time * (target / highest) if highest > 0 else dec_time
    hold_time = 5.0  # Default hold time
    
    STATE["dac"]["target_freq"] = target
    STATE["dac"]["highest_freq"] = highest
    STATE["dac"]["acc_time"] = acc_time
    STATE["dac"]["dec_time"] = dec_time
    STATE["dac"]["vdc"] = vdc
    STATE["dac"]["cur_freq"] = 0.0
    STATE["run_state"] = "accelerating"
    STATE["run_start_time"] = _time.time()
    STATE["run_hold_until"] = None
    STATE["_hold_time"] = hold_time
    
    # Update DAC module Vdc if available
    if DAC_AVAILABLE:
        try:
            dac_module.set_vdc(vdc)
        except Exception:
            pass
    
    run_id = f"run_{int(_time.time()*1000)}"
    return web.json_response({"ok": True, "run_id": run_id, "data": {"run_state": "accelerating", "target_freq": target, "vdc": vdc}})


async def post_dac_vpnx(request):
    """POST /api/v1/dac/vpnx { vpnx: <float 0-3.3> }

    Allows the GUI to manually override the displayed DAC VpnX output (0-3.3V).
    This only affects the mock server's broadcast values; real hardware path
    may ignore this unless the HIL service exposes a similar control.
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    try:
        v = float(body.get("vpnx", DEFAULT_VPNX_THMX))
    except Exception:
        return web.json_response({"ok": False, "error": {"code": "BAD_REQUEST", "message": "Invalid vpnx value"}}, status=400)
    v = max(0.0, min(3.3, v))
    STATE["dac"]["vpnx_override"] = v
    # If DAC module is available locally, apply override to real DAC module as well
    if DAC_AVAILABLE:
        try:
            dac_module.set_vpnx_override(v)
        except Exception:
            pass
    return web.json_response({"ok": True, "data": {"vpnx": v}})


async def post_dac_thmx(request):
    """POST /api/v1/dac/thmx { thmx: <float 0-3.3> }

    Allows the GUI to manually override the displayed THMX voltage.
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    try:
        v = float(body.get("thmx", DEFAULT_VPNX_THMX))
    except Exception:
        return web.json_response({"ok": False, "error": {"code": "BAD_REQUEST", "message": "Invalid thmx value"}}, status=400)
    v = max(0.0, min(3.3, v))
    STATE["dac"]["thmx_override"] = v
    # If DAC module is available locally, apply override to real DAC module as well
    if DAC_AVAILABLE:
        try:
            dac_module.set_thmx_override(v)
        except Exception:
            pass
    return web.json_response({"ok": True, "data": {"thmx": v}})


async def _post_dac_logical_channel(request, channel: int):
    key = f"ch{channel}"
    state_key = f"{key}_override"
    try:
        body = await request.json()
    except Exception:
        body = {}
    try:
        v = float(body.get(key, body.get("value", DEFAULT_CH8_CH10)))
    except Exception:
        return web.json_response({"ok": False, "error": {"code": "BAD_REQUEST", "message": f"Invalid {key} value"}}, status=400)
    v = max(0.0, min(3.3, v))
    STATE["dac"][state_key] = v

    if DAC_AVAILABLE and hasattr(dac_module, "set_aux_override"):
        try:
            dac_module.set_aux_override(channel, v)
        except Exception:
            pass

    return web.json_response({"ok": True, "data": {key: v}})


async def post_dac_ch8(request):
    return await _post_dac_logical_channel(request, 8)


async def post_dac_ch9(request):
    return await _post_dac_logical_channel(request, 9)


async def post_dac_ch10(request):
    return await _post_dac_logical_channel(request, 10)


async def post_run_waveform_mode(request):
    """POST /api/v1/run/waveform_mode { mode: "auto"|"fixed", iu, iv, iw, vu, vv, vw }

    Set waveform output mode for Iu/Iv/Iw/Vu/Vv/Vw channels.
    - auto: auto-variation based on control model (default)
    - fixed: output user-specified fixed DAC voltages (0-3.3V each)
    THMX and VpnX are unaffected by this setting.
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    mode = str(body.get("mode", "auto")).strip().lower()
    if mode not in ("auto", "fixed"):
        return web.json_response(
            {"ok": False, "error": {"code": "BAD_REQUEST", "message": f"Invalid mode: {mode}. Use 'auto' or 'fixed'"}},
            status=400
        )
    STATE["waveform_mode"] = mode
    resp = {"mode": mode}
    if mode == "fixed":
        for ch in ("iu", "iv", "iw", "vu", "vv", "vw"):
            if ch in body:
                try:
                    v = max(0.0, min(3.3, float(body[ch])))
                    STATE[f"fixed_{ch}"] = v
                    resp[ch] = v
                except Exception:
                    pass
        # Return current fixed values in response
        for ch in ("iu", "iv", "iw", "vu", "vv", "vw"):
            if ch not in resp:
                resp[ch] = STATE.get(f"fixed_{ch}", 1.65 if ch[0] == "i" else 0.0)
    return web.json_response({"ok": True, "data": resp})


# ============================================================================
# CAPTURE ENDPOINTS - High-resolution data logging (1ms intervals)
# ============================================================================

async def post_capture_start(request):
    """Start high-resolution data capture at 1ms intervals.
    
    POST /api/v1/capture/start { max_duration_s: <float> }
    
    Returns capture_id for use with capture_stop.
    Uses dac module capture for precise 1ms sampling (40kHz thread).
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    
    max_duration = float(body.get("max_duration_s", 60.0))
    capture_id = f"cap_{int(_time.time()*1000)}"
    
    # Use DAC module capture for high-resolution sampling
    if DAC_AVAILABLE:
        result = dac_module.capture_start_dac(max_duration_s=max_duration)
        if result.get("status") != "ok":
            return web.json_response({
                "ok": False,
                "error": {"code": "CAPTURE_ERROR", "message": result.get("message")}
            }, status=400)
    else:
        # Fallback to state-based capture (limited resolution)
        max_samples = int(max_duration * 1000)
        STATE["capture_active"] = True
        STATE["capture_id"] = capture_id
        STATE["capture_start_time"] = _time.time()
        STATE["capture_buffer"] = []
        STATE["capture_max_samples"] = max_samples
    
    STATE["capture_id"] = capture_id
    
    return web.json_response({
        "ok": True,
        "data": {
            "capture_id": capture_id,
            "max_duration_s": max_duration,
            "sample_rate_hz": 1000,
            "source": "dac_module" if DAC_AVAILABLE else "state_fallback"
        }
    })


async def post_capture_stop(request):
    """Stop data capture and return buffered data.
    
    POST /api/v1/capture/stop { capture_id: <str>, return_data: <bool>, save_csv: <bool> }
    
    Returns captured data as array or saves to CSV file.
    Uses dac module capture for high-resolution data.
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    
    capture_id = body.get("capture_id", STATE.get("capture_id"))
    return_data = body.get("return_data", True)
    save_csv = body.get("save_csv", False)
    csv_path = body.get("csv_path")
    
    # Stop capture and get data
    if DAC_AVAILABLE:
        dac_result = dac_module.capture_stop_dac(return_data=return_data)
        buffer = []
        if return_data and "samples" in dac_result:
            # Convert from dict format to tuple format for consistency
            for s in dac_result["samples"]:
                buffer.append((
                    s["time_s"], s["freq_hz"],
                    s["iu"], s["iv"], s["iw"],
                    s["vu_pwm"], s["vv_pwm"], s["vw_pwm"]
                ))
        sample_count = dac_result.get("sample_count", len(buffer))
    else:
        # Fallback to state-based capture
        STATE["capture_active"] = False
        buffer = STATE["capture_buffer"]
        STATE["capture_buffer"] = []
        sample_count = len(buffer)
    
    result = {
        "ok": True,
        "data": {
            "capture_id": capture_id,
            "sample_count": sample_count,
            "duration_s": buffer[-1][0] if buffer else 0.0,
            "source": "dac_module" if DAC_AVAILABLE else "state_fallback"
        }
    }
    
    if return_data:
        # Return data as arrays for efficiency
        result["data"]["columns"] = ["time_s", "freq", "iu", "iv", "iw", "vu", "vv", "vw"]
        result["data"]["samples"] = buffer
    
    if save_csv and csv_path:
        try:
            import csv
            with open(csv_path, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["time_s", "freq", "iu", "iv", "iw", "vu", "vv", "vw"])
                for row in buffer:
                    writer.writerow([f"{v:.6f}" if isinstance(v, float) else v for v in row])
            result["data"]["csv_saved"] = csv_path
        except Exception as e:
            result["data"]["csv_error"] = str(e)
    
    return web.json_response(result)


async def get_capture_status(request):
    """Get current capture status.
    
    GET /api/v1/capture/status
    Uses dac module capture for accurate status.
    """
    if DAC_AVAILABLE:
        dac_status = dac_module.capture_status_dac()
        return web.json_response({
            "ok": True,
            "data": {
                "active": dac_status["active"],
                "capture_id": STATE.get("capture_id"),
                "sample_count": dac_status["sample_count"],
                "max_samples": dac_status["max_samples"],
                "sample_interval_ms": dac_status.get("sample_interval_ms", 1.0),
                "source": "dac_module"
            }
        })
    else:
        return web.json_response({
            "ok": True,
            "data": {
                "active": STATE["capture_active"],
                "capture_id": STATE.get("capture_id"),
                "sample_count": len(STATE.get("capture_buffer", [])),
                "max_samples": STATE.get("capture_max_samples", 60000),
                "source": "state_fallback"
            }
        })


async def put_io_ao(request):
    """Handle POST /api/v1/io/ao { channel: "ao1", value: <num>, mode: <str> }
    Stores ao1/ao2 in STATE and returns the stored value.
    """
    try:
        body = await request.json()
        ch = body.get("channel")
        val = body.get("value")
        if ch is None or val is None:
            raise ValueError("channel and value required")
        # normalize channel name (ao1/ao2)
        nch = str(ch).lower()
        if nch not in ("ao1", "ao2"):
            return web.json_response({"ok": False, "error": {"code": "BAD_CHANNEL", "message": f"Unsupported channel {ch}"}}, status=400)
        # store numeric value
        try:
            nv = float(val)
        except Exception:
            return web.json_response({"ok": False, "error": {"code": "BAD_VALUE", "message": f"Invalid value {val}"}}, status=400)
        STATE[nch] = nv
        return web.json_response({"ok": True, "data": {nch: nv}})
    except Exception as e:
        return web.json_response({"ok": False, "error": {"code": "BAD_REQUEST", "message": str(e)}}, status=400)

async def post_modbus_read(request):
    """Handle POST /api/v1/modbus/read { address: int, quantity: int, unit_id: int }
    Returns a JSON response compatible with SmartCheckerClient.modbus_read, e.g.
      { "ok": True, "data": { "values": [ <int>, ... ] } }

    This is a simple simulator for local GUI testing. By convention, if the
    requested address is 0x20 (32) we return the example value 0x0065 to match
    the design doc examples; otherwise we return the address value itself.
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    try:
        address = int(body.get("address", 0)) & 0xFFFF
        quantity = int(body.get("quantity", 1))
    except Exception as e:
        return web.json_response({"ok": False, "error": {"code": "BAD_REQUEST", "message": str(e)}}, status=400)

    # configurable mapping for realistic examples
    ADDRESS_MAP = {
        0x20: 0x0065,  # design doc example
        0x21: 0x0001,
        0x22: 0x00F4,
        0x23: 0x00AF,
        0x4D: 1021,  # test mapping: return expected inverter value for addr 0x004D
    }

    values = []
    for i in range(max(1, quantity)):
        addr = (address + i) & 0xFFFF
        if addr in ADDRESS_MAP:
            values.append(ADDRESS_MAP[addr])
        else:
            # simple deterministic dummy: echo address
            values.append(addr)

    # optional: simulate error response when client requests it
    # if JSON body contains { "simulate_error": true } return an error
    if isinstance(body, dict) and body.get("simulate_error"):
        return web.json_response({"ok": False, "error": {"code": "SIMULATED_ERROR", "message": "Simulated Modbus exception"}}, status=500)

    return web.json_response({"ok": True, "data": {"values": values}})

async def get_status(request):
    """Return full status including simulated v/i for GUI polling."""
    dac = STATE.get("dac", {})
    cur_freq = dac.get("cur_freq", 0.0)
    run_state = STATE.get("run_state", "idle")
    
    # Fixed mode: always output user-specified fixed DAC voltages
    if STATE.get("waveform_mode") == "fixed":
        iu = float(STATE.get("fixed_iu", 1.65))
        iv = float(STATE.get("fixed_iv", 1.65))
        iw = float(STATE.get("fixed_iw", 1.65))
        vu = float(STATE.get("fixed_vu", 0.0))
        vv = float(STATE.get("fixed_vv", 0.0))
        vw = float(STATE.get("fixed_vw", 0.0))
    # When idle or frequency is 0, output initial values per spec
    elif run_state == "idle" or cur_freq <= 0:
        vu = vv = vw = 0.0
        iu = iv = iw = 1.65
    # Get waveform data from DAC module or fallback
    elif DAC_AVAILABLE:
        try:
            # Ensure DAC module frequency is up-to-date
            dac_module.set_freq(cur_freq)
            dac_status = dac_module.get_status()
            
            vu = dac_status["vu"]
            vv = dac_status["vv"]
            vw = dac_status["vw"]
            iu = dac_status["iu"]
            iv = dac_status["iv"]
            iw = dac_status["iw"]
        except Exception:
            # Fallback
            t = _time.time()
            v_list, i_list = _fallback_waveform(cur_freq, t)
            vu, vv, vw = v_list
            iu, iv, iw = i_list
    else:
        t = _time.time()
        v_list, i_list = _fallback_waveform(cur_freq, t)
        vu, vv, vw = v_list
        iu, iv, iw = i_list

    dac_resp = dict(dac)
    dac_resp.update({
        "v": vu,
        "i": iu,
        "vu": vu, "vv": vv, "vw": vw,
        "iu": iu, "iv": iv, "iw": iw,
    })

    # Simulated I2C0 monitor values
    i2c0_exp1_raw = int(STATE.get("i2c0_exp1_raw", 0xFFFF)) & 0xFFFF
    i2c0_exp2_raw = int(STATE.get("i2c0_exp2_raw", 0xFFFF)) & 0xFFFF

    return web.json_response({
        "ok": True,
        "data": {
            "di_byte": STATE.get("di_byte", 0),
            "do_byte": STATE.get("pending_di_byte", 0),
            "i2c0_exp1_raw": i2c0_exp1_raw,
            "i2c0_exp2_raw": i2c0_exp2_raw,
            "i2c0_speed_kbps": 200,
            "i2c0_period_us": 500,
            "dac": dac_resp,
            "ao1": STATE.get("ao1", 0.0),
            "ao2": STATE.get("ao2", 0.0),
        }
    })

async def start_background(app):
    # Initialize DAC module
    _init_dac_module()
    app['broadcaster'] = asyncio.create_task(broadcast_loop())

async def cleanup_background(app):
    app['broadcaster'].cancel()
    try:
        await app['broadcaster']
    except asyncio.CancelledError:
        pass
    # Stop DAC output thread
    if DAC_AVAILABLE:
        try:
            dac_module.stop_output()
            print("DAC output stopped")
        except Exception:
            pass

def create_app():
    app = web.Application()
    app.router.add_get('/api/v1/status', get_status)
    app.router.add_get('/api/v1/di', get_di)
    app.router.add_put('/api/v1/di/pending', put_di_pending)
    app.router.add_post('/api/v1/di/start', post_di_start)
    app.router.add_post('/api/v1/di/stop', post_di_stop)
    app.router.add_post('/api/v1/io/ao', put_io_ao)
    # Run simulation endpoints
    app.router.add_post('/api/v1/run/start', post_run_start)
    app.router.add_post('/api/v1/run/stop', post_run_stop)
    app.router.add_post('/api/v1/run/waveform_mode', post_run_waveform_mode)
    app.router.add_post('/api/v1/profile/run', post_profile_run)
    app.router.add_post('/api/v1/profile/stop', post_run_stop)
    # DAC manual override endpoints for GUI
    app.router.add_post('/api/v1/dac/vpnx', post_dac_vpnx)
    app.router.add_post('/api/v1/dac/thmx', post_dac_thmx)
    app.router.add_post('/api/v1/dac/ch8', post_dac_ch8)
    app.router.add_post('/api/v1/dac/ch9', post_dac_ch9)
    app.router.add_post('/api/v1/dac/ch10', post_dac_ch10)
    # Capture endpoints for high-resolution data logging (1ms)
    app.router.add_post('/api/v1/capture/start', post_capture_start)
    app.router.add_post('/api/v1/capture/stop', post_capture_stop)
    app.router.add_get('/api/v1/capture/status', get_capture_status)
    # Modbus read simulator for GUI testing
    app.router.add_post('/api/v1/modbus/read', post_modbus_read)
    app.router.add_get('/ws/v1', ws_handler)
    app.on_startup.append(start_background)
    app.on_cleanup.append(cleanup_background)
    return app

if __name__ == '__main__':
    # Allow selecting the port via command-line or environment variable so a
    # developer can run multiple instances or avoid conflicts with other apps.
    import os, sys

    port = 8000
    # CLI overrides
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except Exception:
            pass
    # Environment variable override
    try:
        port = int(os.environ.get('MOCK_SERVER_PORT', port))
    except Exception:
        pass

    app = create_app()
    web.run_app(app, host='0.0.0.0', port=port)
