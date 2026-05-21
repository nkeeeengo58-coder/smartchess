"""DAC waveform generation for i-Checker / LUNA board.

LTC2668 DAC Channel Assignment (FIXED - 8 channels):
    CH0 = IuX  (U-phase current, 0-3.3V, center=1.65V)
    CH1 = IvX  (V-phase current, 0-3.3V, center=1.65V)
    CH2 = IwX  (W-phase current, 0-3.3V, center=1.65V)
    CH3 = VuX  (U-phase voltage PWM, 0 or 3.3V)
    CH4 = VvX  (V-phase voltage PWM, 0 or 3.3V)
    CH5 = VwX  (W-phase voltage PWM, 0 or 3.3V)
    CH6 = VpnX (Configurable voltage, 0-3.3V)
    CH7 = THMX (Configurable voltage, 0-3.3V)

Logical extension channels (software only):
    CH8  = AUX8  (Configurable voltage, 0-3.3V)
    CH9  = AUX9  (Configurable voltage, 0-3.3V)
    CH10 = AUX10 (Configurable voltage, 0-3.3V)

Waveform Generation:
    - Voltage (CH3-5): SPWM bipolar PWM (triangular carrier comparison)
    - Current (CH0-2): R-L differential equation model
    - Physical limit: V_ref_phys = Vdc / 2

Dry-run semantics:
    - Default: SPI is NOT opened (hardware["spi"] = False)
    - Set LTC2668_ENABLE_SPI=1 to enable actual SPI output
"""

from typing import Dict, List, Optional
import logging
import os
import time
import math
import threading

LOG = logging.getLogger("ichecker.rpi_service.dac")

# =============================================================================
# CHANNEL ASSIGNMENT (FIXED - DO NOT MODIFY)
# =============================================================================
CH_IU = 0   # U-phase current (IuX)
CH_IV = 1   # V-phase current (IvX)
CH_IW = 2   # W-phase current (IwX)
CH_VU = 3   # U-phase voltage PWM (VuX)
CH_VV = 4   # V-phase voltage PWM (VvX)
CH_VW = 5   # W-phase voltage PWM (VwX)
CH_VPN = 6  # DC bus voltage (VpnX)
CH_THM = 7  # Thermistor (THMX)

# Logical extension channels (not backed by LTC2668 hardware)
CH_AUX8 = 8
CH_AUX9 = 9
CH_AUX10 = 10

HW_CHANNEL_COUNT = 8
LOGICAL_CHANNEL_COUNT = 11

# =============================================================================
# CONFIGURATION CONSTANTS
# =============================================================================
# Sampling/update rate for wave generation thread [Hz]
FS_HZ = float(os.environ.get("DAC_FS_HZ", "40000.0"))

# Default PWM carrier frequency [Hz]
DEFAULT_FC_HZ = float(os.environ.get("DAC_PWM_FC_HZ", "2000.0"))

# Default DC bus voltage [V] (user configurable via GUI)
DEFAULT_VDC = float(os.environ.get("DAC_VDC", "200.0"))

# Default VpnX / THMX output voltage [V] (user configurable via GUI API)
DEFAULT_VPNX = float(os.environ.get("DAC_VPNX", "1.6"))
DEFAULT_THMX = float(os.environ.get("DAC_THMX", "1.6"))
DEFAULT_AUX8 = float(os.environ.get("DAC_CH8", "1.6"))
DEFAULT_AUX9 = float(os.environ.get("DAC_CH9", "1.6"))
DEFAULT_AUX10 = float(os.environ.get("DAC_CH10", "1.6"))

# Maximum DC bus voltage [V] for scaling VpnX output
VDC_MAX = 400.0

# DAC output voltage range [V]
DAC_VMAX = 3.3
DAC_VMID = DAC_VMAX / 2.0  # 1.65V center

# R-L motor model parameters
# Note: To avoid current saturation, ensure Vdc/(2*R) < Imax
# With Vdc=200V, R=10Ω → i_peak = 10A < 20A (OK)
DEFAULT_R = float(os.environ.get("DAC_MOTOR_R", "10.0"))   # Resistance [Ohm]
DEFAULT_L = float(os.environ.get("DAC_MOTOR_L", "0.01"))  # Inductance [H]
DEFAULT_IMAX = float(os.environ.get("DAC_IMAX", "20.0"))  # Max current for scaling [A]

# =============================================================================
# INTERNAL STATE (protected by _lock)
# =============================================================================
_lock = threading.Lock()

# V/f parameters (existing API - MUST NOT CHANGE)
_CUR_FREQ = 0.0
_VF_ENABLE = True
_VF_FBASE = 60.0
_VF_VBASE = 200.0
_VF_VBOOST = 0.0
_VMAX_APPLIED = 180.0

# Acceleration/deceleration control (NEW)
_TARGET_FREQ = 0.0      # Target frequency [Hz]
_HIGHEST_FREQ = 60.0    # Highest frequency for accel rate calculation [Hz]
_ACCEL_TIME = 10.0      # Acceleration time to highest freq [s]

# PWM parameters
_PWM_FC_HZ = DEFAULT_FC_HZ
_VDC = DEFAULT_VDC

# Motor R-L parameters
_MOTOR_R = DEFAULT_R
_MOTOR_L = DEFAULT_L
_IMAX = DEFAULT_IMAX

# Output mode
_OUTPUT_MODE = "both"

# Waveform source mode
_WAVEFORM_MODE = "fixed"
_FIXED_DAC_OUTPUTS: Dict[str, float] = {
    "iu": DAC_VMID,
    "iv": DAC_VMID,
    "iw": DAC_VMID,
    "vu": 0.0,
    "vv": 0.0,
    "vw": 0.0,
}

# Wave generation thread state
_phase = 0.0
_carrier_phase = 0.0
_output_thread: Optional[threading.Thread] = None
_output_running = False

# R-L state variables (internal currents in Amperes)
_iu_internal = 0.0
_iv_internal = 0.0
_iw_internal = 0.0

# Latest computed DAC output values (0-3.3V)
_latest_vux = 0.0
_latest_vvx = 0.0
_latest_vwx = 0.0
_latest_iux = DAC_VMID

# High-resolution capture (1ms sampling from 40kHz thread)
_capture_active = False
_capture_buffer = []  # List of (time, freq, iu, iv, iw, vu, vv, vw)
_capture_start_time = 0.0
_capture_max_samples = 60000
_capture_last_sample_time = 0.0
_CAPTURE_SAMPLE_INTERVAL = 0.001  # 1ms sampling interval
_latest_ivx = DAC_VMID
_latest_iwx = DAC_VMID
_latest_vpnx = max(0.0, min(DAC_VMAX, DEFAULT_VPNX))
_latest_thmx = max(0.0, min(DAC_VMAX, DEFAULT_THMX))
_latest_vouts: List[float] = [DAC_VMID] * 8
_latest_vouts_ext: List[float] = [DAC_VMID] * 8 + [
    max(0.0, min(DAC_VMAX, DEFAULT_AUX8)),
    max(0.0, min(DAC_VMAX, DEFAULT_AUX9)),
    max(0.0, min(DAC_VMAX, DEFAULT_AUX10)),
]

# Optional manual overrides (None = no override)
_vpnx_override: Optional[float] = max(0.0, min(DAC_VMAX, DEFAULT_VPNX))
_thmx_override: Optional[float] = max(0.0, min(DAC_VMAX, DEFAULT_THMX))
_aux_overrides: Dict[int, Optional[float]] = {
    CH_AUX8: max(0.0, min(DAC_VMAX, DEFAULT_AUX8)),
    CH_AUX9: max(0.0, min(DAC_VMAX, DEFAULT_AUX9)),
    CH_AUX10: max(0.0, min(DAC_VMAX, DEFAULT_AUX10)),
}

# LTC2668 hardware driver (lazy-initialized)
_ltc2668 = None


def _get_ltc2668():
    """Lazy-initialize LTC2668 driver."""
    global _ltc2668
    if _ltc2668 is None:
        try:
            from . import ltc2668
            _ltc2668 = ltc2668.LTC2668()
            _configure_ltc2668_spans()
        except Exception as e:
            LOG.warning(f"Failed to initialize LTC2668: {e}")
            _ltc2668 = None
    return _ltc2668


def _configure_ltc2668_spans():
    """Configure LTC2668 channel spans for 0-5V output range."""
    if _ltc2668 is None:
        return
    try:
        from . import ltc2668 as ltc_module
        # All channels use 0-5V span (we output 0-3.3V within this range)
        failed_channels = []
        for ch in range(8):
            configured = False
            for attempt in range(3):
                if _ltc2668.configure_span(ch, ltc_module.SPAN_0_5V):
                    configured = True
                    break
                time.sleep(0.002)
            if not configured:
                failed_channels.append(ch)

        if failed_channels:
            LOG.warning(f"LTC2668 span configure failed for channels: {failed_channels}")
        else:
            LOG.info("LTC2668 spans configured: all 8 channels 0-5V")
    except Exception as e:
        LOG.exception(f"Failed to configure LTC2668 spans: {e}")


# =============================================================================
# EXISTING API (SIGNATURES MUST NOT CHANGE)
# =============================================================================

def set_freq(freq_hz: float) -> None:
    """Set output frequency [Hz]. Signature is fixed.
    
    NOTE: This sets _TARGET_FREQ for ramped output. The actual _CUR_FREQ
    will ramp towards this target according to acceleration settings.
    """
    global _TARGET_FREQ
    with _lock:
        _TARGET_FREQ = float(freq_hz)


def set_accel_params(highest_freq: float, accel_time: float) -> None:
    """Set acceleration/deceleration parameters (NEW API).
    
    Args:
        highest_freq: Highest operating frequency [Hz]. Used to calculate ramp rate.
        accel_time: Time to accelerate from 0 to highest_freq [s].
    
    The ramp rate is: ramp_rate = highest_freq / accel_time [Hz/s]
    """
    global _HIGHEST_FREQ, _ACCEL_TIME
    with _lock:
        _HIGHEST_FREQ = max(0.1, float(highest_freq))  # Avoid div by zero
        _ACCEL_TIME = max(0.01, float(accel_time))     # Minimum 10ms


def set_vf_params(fbase: float, vbase: float, vboost: float) -> None:
    """Set V/f parameters. Signature is fixed."""
    global _VF_FBASE, _VF_VBASE, _VF_VBOOST
    with _lock:
        _VF_FBASE = float(fbase)
        _VF_VBASE = float(vbase)
        _VF_VBOOST = float(vboost)


def set_vmax(v: float) -> None:
    """Set maximum voltage (clipping). Signature is fixed."""
    global _VMAX_APPLIED
    with _lock:
        _VMAX_APPLIED = float(v)


def enable_vf(enable: bool) -> None:
    """Enable/disable V/f mode. Signature is fixed."""
    global _VF_ENABLE
    with _lock:
        _VF_ENABLE = bool(enable)


def get_status() -> Dict[str, object]:
    """Get current DAC status. Return dict keys are fixed."""
    with _lock:
        cur = float(_CUR_FREQ)
        vf_enable = bool(_VF_ENABLE)
        fbase = float(_VF_FBASE)
        vbase = float(_VF_VBASE)
        vboost = float(_VF_VBOOST)
        vmax = float(_VMAX_APPLIED)
        vdc = float(_VDC)
        waveform_mode = str(_WAVEFORM_MODE)
        fixed_outputs = dict(_FIXED_DAC_OUTPUTS)
        
        if _output_running:
            # Use thread-computed DAC output values (0-3.3V)
            vux = _latest_vux
            vvx = _latest_vvx
            vwx = _latest_vwx
            iux = _latest_iux
            ivx = _latest_ivx
            iwx = _latest_iwx
            vpnx = _latest_vpnx
            thmx = _latest_thmx
            vouts = _latest_vouts.copy()
            vouts_ext = _latest_vouts_ext.copy()
        elif waveform_mode == "fixed":
            iux = _clamp(float(fixed_outputs["iu"]), 0.0, DAC_VMAX)
            ivx = _clamp(float(fixed_outputs["iv"]), 0.0, DAC_VMAX)
            iwx = _clamp(float(fixed_outputs["iw"]), 0.0, DAC_VMAX)
            vux = _clamp(float(fixed_outputs["vu"]), 0.0, DAC_VMAX)
            vvx = _clamp(float(fixed_outputs["vv"]), 0.0, DAC_VMAX)
            vwx = _clamp(float(fixed_outputs["vw"]), 0.0, DAC_VMAX)
            vpnx = _clamp(DEFAULT_VPNX, 0.0, DAC_VMAX)
            thmx = _clamp(DEFAULT_THMX, 0.0, DAC_VMAX)
            if _vpnx_override is not None:
                vpnx = _clamp(_vpnx_override, 0.0, DAC_VMAX)
            if _thmx_override is not None:
                thmx = _clamp(_thmx_override, 0.0, DAC_VMAX)
            vouts = [
                round(iux, 4), round(ivx, 4), round(iwx, 4),
                round(vux, 4), round(vvx, 4), round(vwx, 4),
                round(vpnx, 4), round(thmx, 4),
            ]
            aux8 = _clamp(_aux_overrides.get(CH_AUX8, DEFAULT_AUX8), 0.0, DAC_VMAX)
            aux9 = _clamp(_aux_overrides.get(CH_AUX9, DEFAULT_AUX9), 0.0, DAC_VMAX)
            aux10 = _clamp(_aux_overrides.get(CH_AUX10, DEFAULT_AUX10), 0.0, DAC_VMAX)
            vouts_ext = vouts + [round(aux8, 4), round(aux9, 4), round(aux10, 4)]
        else:
            # Fallback: on-the-fly computation
            vux, vvx, vwx, iux, ivx, iwx, vpnx, thmx, vouts = \
                _compute_instant_values(cur, vf_enable, fbase, vbase, vboost, vmax, vdc)
            aux8 = _clamp(_aux_overrides.get(CH_AUX8, DEFAULT_AUX8), 0.0, DAC_VMAX)
            aux9 = _clamp(_aux_overrides.get(CH_AUX9, DEFAULT_AUX9), 0.0, DAC_VMAX)
            aux10 = _clamp(_aux_overrides.get(CH_AUX10, DEFAULT_AUX10), 0.0, DAC_VMAX)
            vouts_ext = vouts + [round(aux8, 4), round(aux9, 4), round(aux10, 4)]

    # v, vu, vv, vw: DAC output voltage (0-3.3V)
    v_list = [round(vux, 6), round(vvx, 6), round(vwx, 6)]
    # i, iu, iv, iw: DAC output current (0-3.3V)
    i_list = [round(iux, 6), round(ivx, 6), round(iwx, 6)]
    
    # Hardware status
    hw_spi = False
    ltc = _get_ltc2668()
    if ltc is not None:
        hw_spi = ltc.is_spi_enabled
    
    return {
        # Existing keys (MUST NOT CHANGE)
        "cur_freq": cur,
        "vf_enable": vf_enable,
        "vf_fbase": fbase,
        "vf_vbase": vbase,
        "vf_vboost": vboost,
        "vmax_applied": vmax,
        "vouts": vouts,  # 8 elements: [IuX, IvX, IwX, VuX, VvX, VwX, VpnX, THMX]
        "v": v_list,
        "vu": v_list[0],
        "vv": v_list[1],
        "vw": v_list[2],
        "i": i_list,
        "iu": i_list[0],
        "iv": i_list[1],
        "iw": i_list[2],
        "hardware": {
            "spi": hw_spi,
            "bus": int(os.environ.get('LTC2668_SPI_BUS', 0)),
            "device": int(os.environ.get('LTC2668_SPI_DEVICE', 0)),
            "hw_channels": HW_CHANNEL_COUNT,
            "logical_channels": LOGICAL_CHANNEL_COUNT,
        },
        # New keys (additions allowed)
        "vdc": vdc,
        "vpnx": round(vpnx, 6),
        "thmx": round(thmx, 6),
        "ch8": round(vouts_ext[8], 6),
        "ch9": round(vouts_ext[9], 6),
        "ch10": round(vouts_ext[10], 6),
        "vouts_ext": vouts_ext,
        "waveform_mode": waveform_mode,
        "fixed_outputs": {
            "iu": round(float(fixed_outputs["iu"]), 6),
            "iv": round(float(fixed_outputs["iv"]), 6),
            "iw": round(float(fixed_outputs["iw"]), 6),
            "vu": round(float(fixed_outputs["vu"]), 6),
            "vv": round(float(fixed_outputs["vv"]), 6),
            "vw": round(float(fixed_outputs["vw"]), 6),
        },
    }


# =============================================================================
# NEW API (ADDITIONS ALLOWED)
# =============================================================================

def set_vdc(vdc: float) -> None:
    """Set DC bus voltage [V].
    
    This is the user-configurable DC bus voltage (Vpn).
    Range: 0 to VDC_MAX (400V). Values outside range are clamped.
    
    Physical impact:
        - Maximum output voltage V_ref_phys = Vdc / 2
        - At Vdc=0, all outputs converge to zero
    
    Args:
        vdc: DC bus voltage in Volts
    """
    global _VDC
    with _lock:
        _VDC = _clamp(float(vdc), 0.0, VDC_MAX)


def set_vpnx_override(volts: Optional[float]) -> None:
    """Set or clear manual override for VpnX (DAC channel CH6).

    Args:
        volts: Voltage in range 0.0-3.3 to force VpnX output, or None to clear override.
    """
    global _vpnx_override
    with _lock:
        if volts is None:
            _vpnx_override = None
        else:
            _vpnx_override = _clamp(float(volts), 0.0, DAC_VMAX)


def set_thmx_override(volts: Optional[float]) -> None:
    """Set or clear manual override for THMX (DAC channel CH7).

    Args:
        volts: Voltage in range 0.0-3.3 to force THMX output, or None to clear override.
    """
    global _thmx_override
    with _lock:
        if volts is None:
            _thmx_override = None
        else:
            _thmx_override = _clamp(float(volts), 0.0, DAC_VMAX)


def set_aux_override(channel: int, volts: Optional[float]) -> None:
    """Set or clear logical CH8-CH10 override voltage (software-only channels).

    Args:
        channel: Logical channel number (8, 9, 10)
        volts: Voltage in range 0.0-3.3 to force output, or None to clear override.
    """
    if channel not in (CH_AUX8, CH_AUX9, CH_AUX10):
        raise ValueError(f"Unsupported logical channel: {channel}. Use 8, 9, or 10")

    with _lock:
        if volts is None:
            _aux_overrides[channel] = None
        else:
            _aux_overrides[channel] = _clamp(float(volts), 0.0, DAC_VMAX)


def set_ch8_override(volts: Optional[float]) -> None:
    """Set or clear CH8 override (0.0-3.3V)."""
    set_aux_override(CH_AUX8, volts)


def set_ch9_override(volts: Optional[float]) -> None:
    """Set or clear CH9 override (0.0-3.3V)."""
    set_aux_override(CH_AUX9, volts)


def set_ch10_override(volts: Optional[float]) -> None:
    """Set or clear CH10 override (0.0-3.3V)."""
    set_aux_override(CH_AUX10, volts)


def set_waveform_mode(mode: str, *, iu: Optional[float] = None,
                      iv: Optional[float] = None, iw: Optional[float] = None,
                      vu: Optional[float] = None, vv: Optional[float] = None,
                      vw: Optional[float] = None) -> Dict[str, object]:
    """Set waveform mode and optional fixed DAC outputs.

    Args:
        mode: "auto" or "fixed"
        iu/iv/iw/vu/vv/vw: Optional fixed DAC voltages in range 0.0-3.3V.

    Returns:
        Current waveform mode state.
    """
    global _WAVEFORM_MODE, _CUR_FREQ, _TARGET_FREQ
    normalized_mode = str(mode or "auto").strip().lower()
    if normalized_mode not in ("auto", "fixed"):
        raise ValueError(f"Unsupported waveform mode: {mode}")

    updates = {
        "iu": iu,
        "iv": iv,
        "iw": iw,
        "vu": vu,
        "vv": vv,
        "vw": vw,
    }

    with _lock:
        _WAVEFORM_MODE = normalized_mode
        for key, value in updates.items():
            if value is not None:
                _FIXED_DAC_OUTPUTS[key] = _clamp(float(value), 0.0, DAC_VMAX)
        if normalized_mode == "fixed":
            _CUR_FREQ = 0.0
            _TARGET_FREQ = 0.0
        return {
            "mode": _WAVEFORM_MODE,
            "fixed_outputs": dict(_FIXED_DAC_OUTPUTS),
        }


def set_motor_params(r: float, l: float, imax: float) -> None:
    """Set motor R-L model parameters.
    
    Args:
        r: Motor resistance [Ohm]
        l: Motor inductance [H]
        imax: Maximum current for DAC scaling [A]
    """
    global _MOTOR_R, _MOTOR_L, _IMAX
    with _lock:
        _MOTOR_R = max(0.01, float(r))
        _MOTOR_L = max(0.0001, float(l))
        _IMAX = max(0.1, float(imax))


def set_output_mode(mode: str) -> None:
    """Set output mode.
    
    Args:
        mode: "both" | "current_only" | "voltage_only"
    """
    global _OUTPUT_MODE
    if mode not in ("both", "current_only", "voltage_only"):
        LOG.warning(f"Invalid output mode '{mode}', using 'both'")
        mode = "both"
    with _lock:
        _OUTPUT_MODE = mode


def set_pwm_params(fc_hz: float, vdc: float = None) -> None:
    """Set PWM carrier frequency (and optionally DC bus voltage).
    
    Args:
        fc_hz: PWM carrier frequency [Hz]
        vdc: DC bus voltage [V] (deprecated, use set_vdc instead)
    """
    global _PWM_FC_HZ, _VDC
    with _lock:
        _PWM_FC_HZ = max(100.0, float(fc_hz))
        if vdc is not None:
            _VDC = _clamp(float(vdc), 0.0, VDC_MAX)
    
    if FS_HZ < 20 * _PWM_FC_HZ:
        LOG.warning(f"FS_HZ={FS_HZ} may be too low for fc={fc_hz}Hz")


def set_current_params(i_amp: float = None, i_offset: float = None,
                       phase_lag_deg: float = None) -> None:
    """Set current output parameters (legacy compatibility).
    
    Note: Current is now computed via R-L model. This function is kept
    for backward compatibility but only affects Imax scaling.
    
    Args:
        i_amp: Current amplitude for scaling [A] (sets Imax)
        i_offset: Ignored (R-L model determines current)
        phase_lag_deg: Ignored (R-L model determines phase)
    """
    global _IMAX
    if i_amp is not None:
        with _lock:
            _IMAX = max(0.1, float(i_amp))


def start_output() -> None:
    """Start the waveform generation thread."""
    global _output_thread, _output_running
    global _phase, _carrier_phase
    global _iu_internal, _iv_internal, _iw_internal
    
    with _lock:
        if _output_running:
            LOG.warning("Output already running")
            return
        
        _phase = 0.0
        _carrier_phase = 0.0
        _iu_internal = 0.0
        _iv_internal = 0.0
        _iw_internal = 0.0
        _output_running = True
    
    _output_thread = threading.Thread(target=_output_loop, daemon=True)
    _output_thread.start()
    LOG.info(f"DAC output started at FS_HZ={FS_HZ}")


def stop_output() -> None:
    """Stop the waveform generation thread."""
    global _output_running, _output_thread
    
    with _lock:
        _output_running = False
    
    if _output_thread is not None:
        _output_thread.join(timeout=1.0)
        _output_thread = None
    LOG.info("DAC output stopped")


# =============================================================================
# INTERNAL FUNCTIONS
# =============================================================================

def _clamp(value: float, vmin: float, vmax: float) -> float:
    """Clamp value to [vmin, vmax]."""
    return max(vmin, min(vmax, value))


def _triangle(phase_rad: float) -> float:
    """Generate triangle wave value from phase.
    
    Returns:
        Triangle wave value in range [-1, +1]
    """
    p = phase_rad % (2.0 * math.pi)
    t = (p / (2.0 * math.pi)) * 4.0
    if t < 1.0:
        return t
    elif t < 3.0:
        return 2.0 - t
    else:
        return t - 4.0


def _compute_vf_voltage(f_out: float, f_base: float, v_base: float,
                        v_boost: float, v_max: float, vf_enable: bool,
                        vdc: float) -> float:
    """Compute reference voltage with V/f and Vdc physical limit.
    
    Order of operations:
        1) V/f calculation: V_ref_vf
        2) User limit: clamp to v_max
        3) Physical limit: clamp to Vdc/2
    
    Returns:
        Final V_ref in Volts
    """
    # 1) V/f calculation
    if not vf_enable:
        v_ref_vf = v_base
    elif f_base <= 0.0:
        v_ref_vf = 0.0
    elif f_out <= 0.0:
        v_ref_vf = v_boost
    elif f_out <= f_base:
        v_ref_vf = v_boost + (v_base - v_boost) * (f_out / f_base)
    else:
        v_ref_vf = v_base
    
    # 2) User limit (v_max / vmax_applied)
    v_ref_vf = _clamp(v_ref_vf, 0.0, v_max)
    
    # 3) Physical limit: V_ref_phys = Vdc / 2
    v_ref_phys = vdc / 2.0 if vdc > 0.0 else 0.0
    
    # Final V_ref
    v_ref = min(v_ref_vf, v_ref_phys)
    
    return v_ref


def _compute_instant_values(cur_freq: float, vf_enable: bool,
                            fbase: float, vbase: float, vboost: float,
                            vmax: float, vdc: float):
    """Compute instantaneous DAC output values (fallback for non-threaded mode).
    
    Returns:
        (VuX, VvX, VwX, IuX, IvX, IwX, VpnX, THMX, vouts)
        All values are DAC output voltages (0-3.3V)
    """
    # Compute V_ref with Vdc limit
    v_ref = _compute_vf_voltage(cur_freq, fbase, vbase, vboost, vmax,
                                 vf_enable, vdc)
    
    # Time-based phase
    now = time.time()
    omega = 2.0 * math.pi * max(0.0, cur_freq)
    theta_u = omega * now
    theta_v = theta_u - 2.0 * math.pi / 3.0
    theta_w = theta_u + 2.0 * math.pi / 3.0
    
    # Carrier phase for PWM
    fc_hz = _PWM_FC_HZ
    carrier_phase = (2.0 * math.pi * fc_hz * now) % (2.0 * math.pi)
    tri = _triangle(carrier_phase)
    
    # Modulation index
    if vdc > 0:
        m = _clamp(v_ref / (vdc / 2.0), 0.0, 1.0)
    else:
        m = 0.0
    
    # SPWM comparison (internal bipolar: +/-Vdc/2)
    ref_u = m * math.sin(theta_u)
    ref_v = m * math.sin(theta_v)
    ref_w = m * math.sin(theta_w)
    
    half_vdc = vdc / 2.0 if vdc > 0 else 0.0
    vu_internal = half_vdc if ref_u >= tri else -half_vdc
    vv_internal = half_vdc if ref_v >= tri else -half_vdc
    vw_internal = half_vdc if ref_w >= tri else -half_vdc
    
    if vdc <= 0:
        vu_internal = vv_internal = vw_internal = 0.0
    
    # Simplified current estimate (steady-state sinusoidal approximation)
    r = _MOTOR_R
    l = _MOTOR_L
    imax = _IMAX
    
    # Approximate: I = V_ref / Z where Z = sqrt(R^2 + (wL)^2)
    omega_e = 2.0 * math.pi * cur_freq
    z = math.sqrt(r * r + (omega_e * l) ** 2) if omega_e > 0 else r
    z = max(z, 0.01)
    i_amp = v_ref / z
    phi = math.atan2(omega_e * l, r) if omega_e > 0 else 0.0
    
    iu = i_amp * math.sin(theta_u - phi)
    iv = i_amp * math.sin(theta_v - phi)
    iw = i_amp * math.sin(theta_w - phi)
    
    # Convert to DAC output (0-3.3V)
    # When freq=0 (not running), output 0V for both voltage and current
    if cur_freq <= 0.0:
        vux = 0.0
        vvx = 0.0
        vwx = 0.0
        iux = 0.0
        ivx = 0.0
        iwx = 0.0
    else:
        # Voltage PWM: 0V (low) or 3.3V (high)
        vux = DAC_VMAX if vu_internal > 0 else 0.0
        vvx = DAC_VMAX if vv_internal > 0 else 0.0
        vwx = DAC_VMAX if vw_internal > 0 else 0.0
        # Current: 1.65V center +/- (i/Imax)*1.65V
        iux = _clamp(DAC_VMID + (iu / imax) * DAC_VMID, 0.0, DAC_VMAX)
        ivx = _clamp(DAC_VMID + (iv / imax) * DAC_VMID, 0.0, DAC_VMAX)
        iwx = _clamp(DAC_VMID + (iw / imax) * DAC_VMID, 0.0, DAC_VMAX)
    
    # VpnX / THMX: configurable fixed outputs (0-3.3V)
    vpnx = _clamp(DEFAULT_VPNX, 0.0, DAC_VMAX)
    thmx = _clamp(DEFAULT_THMX, 0.0, DAC_VMAX)

    # Apply manual overrides if present
    if _vpnx_override is not None:
        vpnx = _clamp(_vpnx_override, 0.0, DAC_VMAX)
    if _thmx_override is not None:
        thmx = _clamp(_thmx_override, 0.0, DAC_VMAX)
    
    # vouts: 8 elements [IuX, IvX, IwX, VuX, VvX, VwX, VpnX, THMX]
    vouts = [
        round(iux, 4), round(ivx, 4), round(iwx, 4),
        round(vux, 4), round(vvx, 4), round(vwx, 4),
        round(vpnx, 4), round(thmx, 4)
    ]
    
    return vux, vvx, vwx, iux, ivx, iwx, vpnx, thmx, vouts


def _output_loop():
    """Main waveform generation loop running at FS_HZ.
    
    Implements:
        - SPWM voltage generation (bipolar PWM) for DAC voltage output
        - R-L current model using fundamental sinusoidal voltage
        - DAC output mapping (0-3.3V)
    """
    global _phase, _carrier_phase
    global _iu_internal, _iv_internal, _iw_internal
    global _latest_vux, _latest_vvx, _latest_vwx
    global _latest_iux, _latest_ivx, _latest_iwx
    global _latest_vpnx, _latest_thmx, _latest_vouts, _latest_vouts_ext
    global _capture_active, _capture_buffer, _capture_last_sample_time
    global _CUR_FREQ, _TARGET_FREQ, _HIGHEST_FREQ, _ACCEL_TIME
    
    # Target timestep (nominal) and realtime tracker
    Ts = 1.0 / FS_HZ
    next_time = time.perf_counter()
    last_perf = next_time
    loop_counter = 0  # For capture sampling timing
    # Diagnostics for effective loop rate measurement
    loop_stats_last = time.perf_counter()
    loop_stats_count = 0
    
    # Initialize LTC2668 if available
    ltc = _get_ltc2668()
    
    while True:
        # Read parameters under lock
        with _lock:
            if not _output_running:
                break
            
            # Acceleration/deceleration ramp control
            target_freq = _TARGET_FREQ
            highest_freq = _HIGHEST_FREQ
            accel_time = _ACCEL_TIME
            cur_freq = _CUR_FREQ
            
            # Calculate ramp rate [Hz/s]
            if accel_time > 0 and highest_freq > 0:
                ramp_rate = highest_freq / accel_time  # Hz/s
            else:
                ramp_rate = 1000.0  # Instant (very fast)

            # Measure actual elapsed time since last loop iteration (real Ts)
            now_perf_d = time.perf_counter()
            real_Ts = now_perf_d - last_perf if 'last_perf' in locals() else Ts
            # Guard against unreasonable dt
            if real_Ts <= 0:
                real_Ts = Ts
            last_perf = now_perf_d

            # Apply ramp towards target using real elapsed time (time-based integration)
            delta = ramp_rate * real_Ts
            # --- Diagnostics: count loop iterations and periodically log actual loop rate ---
            loop_stats_count += 1
            # Log diagnostics approximately every second using measured real_Ts
            if now_perf_d - loop_stats_last >= 1.0:
                try:
                    actual_rate = loop_stats_count / (now_perf_d - loop_stats_last)
                    LOG.info(
                        f"DAC loop rate approx {actual_rate:.1f} Hz (target {FS_HZ:.0f} Hz), "
                        f"ramp_rate={ramp_rate:.3f} Hz/s, delta={delta:.6f}, real_Ts={real_Ts:.8f}"
                    )
                except Exception:
                    LOG.exception("Failed to compute DAC loop diagnostics")
                loop_stats_last = now_perf_d
                loop_stats_count = 0
            if cur_freq < target_freq:
                cur_freq = min(cur_freq + delta, target_freq)
                _CUR_FREQ = cur_freq
            elif cur_freq > target_freq:
                cur_freq = max(cur_freq - delta, target_freq)
                _CUR_FREQ = cur_freq
            vf_enable = _VF_ENABLE
            fbase = _VF_FBASE
            vbase = _VF_VBASE
            vboost = _VF_VBOOST
            vmax = _VMAX_APPLIED
            fc_hz = _PWM_FC_HZ
            vdc = _VDC
            motor_r = _MOTOR_R
            motor_l = _MOTOR_L
            imax = _IMAX
            output_mode = _OUTPUT_MODE
            waveform_mode = _WAVEFORM_MODE
            fixed_outputs = dict(_FIXED_DAC_OUTPUTS)
            
            iu = _iu_internal
            iv = _iv_internal
            iw = _iw_internal
        
        # ------------------------------------------------------------------
        # Phase integration
        # ------------------------------------------------------------------
            # Use real_Ts (measured) for integration of phase and carrier
            d_phase = 2.0 * math.pi * cur_freq * real_Ts
            _phase = (_phase + d_phase) % (2.0 * math.pi)

            d_carrier = 2.0 * math.pi * fc_hz * real_Ts
            _carrier_phase = (_carrier_phase + d_carrier) % (2.0 * math.pi)
        
        # Three-phase angles
        theta_u = _phase
        theta_v = _phase - 2.0 * math.pi / 3.0
        theta_w = _phase + 2.0 * math.pi / 3.0
        
        if waveform_mode == "fixed":
            iu = iv = iw = 0.0
            cur_freq = 0.0
            v_ref = 0.0
            vux = _clamp(float(fixed_outputs["vu"]), 0.0, DAC_VMAX)
            vvx = _clamp(float(fixed_outputs["vv"]), 0.0, DAC_VMAX)
            vwx = _clamp(float(fixed_outputs["vw"]), 0.0, DAC_VMAX)
            iux = _clamp(float(fixed_outputs["iu"]), 0.0, DAC_VMAX)
            ivx = _clamp(float(fixed_outputs["iv"]), 0.0, DAC_VMAX)
            iwx = _clamp(float(fixed_outputs["iw"]), 0.0, DAC_VMAX)
        else:
            # ------------------------------------------------------------------
            # V_ref calculation with Vdc physical limit
            # ------------------------------------------------------------------
            v_ref = _compute_vf_voltage(cur_freq, fbase, vbase, vboost, vmax,
                                         vf_enable, vdc)

            # Modulation index
            if vdc > 0:
                m = _clamp(v_ref / (vdc / 2.0), 0.0, 1.0)
            else:
                m = 0.0

            # ------------------------------------------------------------------
            # SPWM: Bipolar PWM for DAC voltage output (0V or 3.3V)
            # ------------------------------------------------------------------
            tri = _triangle(_carrier_phase)

            ref_u = m * math.sin(theta_u)
            ref_v = m * math.sin(theta_v)
            ref_w = m * math.sin(theta_w)

            half_vdc = vdc / 2.0 if vdc > 0 else 0.0

            # PWM switching voltages for DAC output (internal +/-Vdc/2)
            vu_pwm = half_vdc if ref_u >= tri else -half_vdc
            vv_pwm = half_vdc if ref_v >= tri else -half_vdc
            vw_pwm = half_vdc if ref_w >= tri else -half_vdc

            if vdc <= 0:
                vu_pwm = vv_pwm = vw_pwm = 0.0

            # ------------------------------------------------------------------
            # Fundamental sinusoidal voltage for current calculation
            # ------------------------------------------------------------------
            vu_fundamental = v_ref * math.sin(theta_u)
            vv_fundamental = v_ref * math.sin(theta_v)
            vw_fundamental = v_ref * math.sin(theta_w)

            # ------------------------------------------------------------------
            # R-L Current Model using fundamental voltage: i += (Ts/L) * (v - R*i)
            # ------------------------------------------------------------------
            if motor_l > 0:
                k = Ts / motor_l
                iu = iu + k * (vu_fundamental - motor_r * iu)
                iv = iv + k * (vv_fundamental - motor_r * iv)
                iw = iw + k * (vw_fundamental - motor_r * iw)
            else:
                if motor_r > 0:
                    iu = vu_fundamental / motor_r
                    iv = vv_fundamental / motor_r
                    iw = vw_fundamental / motor_r
                else:
                    iu = iv = iw = 0.0

            iu = _clamp(iu, -imax, imax)
            iv = _clamp(iv, -imax, imax)
            iw = _clamp(iw, -imax, imax)

            # ------------------------------------------------------------------
            # DAC Output Mapping (0-3.3V)
            # ------------------------------------------------------------------
            if cur_freq <= 0.0:
                vux = 0.0
                vvx = 0.0
                vwx = 0.0
                iux = DAC_VMID
                ivx = DAC_VMID
                iwx = DAC_VMID
            else:
                vux = DAC_VMAX if vu_pwm > 0 else 0.0
                vvx = DAC_VMAX if vv_pwm > 0 else 0.0
                vwx = DAC_VMAX if vw_pwm > 0 else 0.0
                iux = _clamp(DAC_VMID + (iu / imax) * DAC_VMID, 0.0, DAC_VMAX)
                ivx = _clamp(DAC_VMID + (iv / imax) * DAC_VMID, 0.0, DAC_VMAX)
                iwx = _clamp(DAC_VMID + (iw / imax) * DAC_VMID, 0.0, DAC_VMAX)
        
        # VpnX / THMX: configurable fixed outputs (0-3.3V)
        vpnx = _clamp(DEFAULT_VPNX, 0.0, DAC_VMAX)
        thmx = _clamp(DEFAULT_THMX, 0.0, DAC_VMAX)
        
        # vouts: 8 elements [IuX, IvX, IwX, VuX, VvX, VwX, VpnX, THMX]
        vouts_new = [
            round(iux, 4), round(ivx, 4), round(iwx, 4),
            round(vux, 4), round(vvx, 4), round(vwx, 4),
            round(vpnx, 4), round(thmx, 4)
        ]
        
        # ------------------------------------------------------------------
        # Update shared state
        # ------------------------------------------------------------------
        # Apply manual overrides just before updating shared state and writing to hardware
        with _lock:
            if _vpnx_override is not None:
                vpnx = _clamp(_vpnx_override, 0.0, DAC_VMAX)
            if _thmx_override is not None:
                thmx = _clamp(_thmx_override, 0.0, DAC_VMAX)
            aux8 = _aux_overrides.get(CH_AUX8)
            aux9 = _aux_overrides.get(CH_AUX9)
            aux10 = _aux_overrides.get(CH_AUX10)
            aux8 = _clamp(DEFAULT_AUX8 if aux8 is None else aux8, 0.0, DAC_VMAX)
            aux9 = _clamp(DEFAULT_AUX9 if aux9 is None else aux9, 0.0, DAC_VMAX)
            aux10 = _clamp(DEFAULT_AUX10 if aux10 is None else aux10, 0.0, DAC_VMAX)
            # Reflect overrides into vouts_new as well
            vouts_new[6] = round(vpnx, 4)
            vouts_new[7] = round(thmx, 4)

        with _lock:
            _iu_internal = iu
            _iv_internal = iv
            _iw_internal = iw
            _latest_vux = vux
            _latest_vvx = vvx
            _latest_vwx = vwx
            _latest_iux = iux
            _latest_ivx = ivx
            _latest_iwx = iwx
            _latest_vpnx = vpnx
            _latest_thmx = thmx
            _latest_vouts = vouts_new
            _latest_vouts_ext = vouts_new + [round(aux8, 4), round(aux9, 4), round(aux10, 4)]
        
        # ------------------------------------------------------------------
        # High-resolution Capture (1ms sampling in 40kHz thread)
        # ------------------------------------------------------------------
        loop_counter += 1
        current_time = time.perf_counter()
        if _capture_active:
            # Sample every ~1ms (40 iterations at 40kHz)
            if current_time - _capture_last_sample_time >= _CAPTURE_SAMPLE_INTERVAL:
                elapsed = current_time - _capture_start_time
                # Store sample: (time_s, freq_hz, iux, ivx, iwx, vux, vvx, vwx)
                # Using DAC output voltages (0-3.3V) instead of physical values
                sample = (
                    round(elapsed, 6),
                    cur_freq,
                    round(iux, 6),  # DAC current U output (0-3.3V, center 1.65V)
                    round(ivx, 6),  # DAC current V output (0-3.3V, center 1.65V)
                    round(iwx, 6),  # DAC current W output (0-3.3V, center 1.65V)
                    round(vux, 6),  # DAC voltage U output (0V or 3.3V SPWM)
                    round(vvx, 6),  # DAC voltage V output (0V or 3.3V SPWM)
                    round(vwx, 6),  # DAC voltage W output (0V or 3.3V SPWM)
                )
                _capture_buffer.append(sample)
                _capture_last_sample_time = current_time
                
                # Enforce max samples limit
                if len(_capture_buffer) >= _capture_max_samples:
                    _capture_active = False
        
        # ------------------------------------------------------------------
        # Output to LTC2668 (if SPI enabled)
        # ------------------------------------------------------------------
        if ltc is not None and ltc.is_spi_enabled:
            try:
                from . import ltc2668 as ltc_module
                LTC_SPAN_V = 5.0  # LTC2668 configured for 0-5V span
                v2c = ltc_module.LTC2668.voltage_to_code_unipolar

                # Determine active channels and their codes based on output_mode.
                active_channels: list = []
                active_codes: list = []
                if output_mode in ("both", "current_only"):
                    active_channels += [CH_IU, CH_IV, CH_IW]
                    active_codes    += [v2c(iux, LTC_SPAN_V),
                                        v2c(ivx, LTC_SPAN_V),
                                        v2c(iwx, LTC_SPAN_V)]
                if output_mode in ("both", "voltage_only"):
                    active_channels += [CH_VU, CH_VV, CH_VW]
                    active_codes    += [v2c(vux, LTC_SPAN_V),
                                        v2c(vvx, LTC_SPAN_V),
                                        v2c(vwx, LTC_SPAN_V)]
                # VpnX and THMX are written in all modes.
                active_channels += [CH_VPN, CH_THM]
                active_codes    += [v2c(vpnx, LTC_SPAN_V),
                                    v2c(thmx, LTC_SPAN_V)]

                # Single ioctl call (SPI_IOC_MESSAGE(n)) → minimises kernel
                # round-trips from 9 down to 1 for ≤25 µs update cycles.
                if not ltc.write_all_atomic(active_codes, channels=active_channels):
                    # Fallback: individual writes if batch path unavailable
                    for ch, code in zip(active_channels, active_codes):
                        ltc.write_code(ch, code, update=False)
                    ltc.update_all()
            except Exception as e:
                LOG.exception(f"LTC2668 output error: {e}")
        
        # ------------------------------------------------------------------
        # Time synchronization
        # ------------------------------------------------------------------
        next_time += Ts
        remaining = next_time - time.perf_counter()
        if remaining > 0:
            # For intervals longer than 200 µs, sleep to yield the CPU.
            # Then busy-wait the tail so the actual loop interval is precise.
            if remaining > 200e-6:
                time.sleep(remaining - 200e-6)
            while time.perf_counter() < next_time:
                pass
        else:
            # Already overdue; reset the deadline to now to avoid drift.
            next_time = time.perf_counter()


# =============================================================================
# HIGH-RESOLUTION CAPTURE API
# =============================================================================

def capture_start_dac(max_duration_s: float = 60.0) -> dict:
    """Start high-resolution capture (1ms sampling in 40kHz thread).
    
    Args:
        max_duration_s: Maximum capture duration in seconds (default 60s)
    
    Returns:
        dict with status and message
    """
    global _capture_active, _capture_buffer, _capture_start_time
    global _capture_max_samples, _capture_last_sample_time
    
    # If capture already active, stop it first and clear buffer
    if _capture_active:
        _capture_active = False
        _capture_buffer = []
    
    # Ensure output thread is running for capture sampling
    # The capture samples from the 40kHz output loop
    if not _output_running:
        start_output()
    
    # Calculate max samples (1 sample per 1ms)
    _capture_max_samples = int(max_duration_s * 1000)
    _capture_buffer = []
    _capture_start_time = time.perf_counter()
    _capture_last_sample_time = _capture_start_time
    _capture_active = True
    
    return {
        "status": "ok",
        "message": f"Capture started, max {max_duration_s}s ({_capture_max_samples} samples)"
    }


def capture_stop_dac(return_data: bool = True) -> dict:
    """Stop high-resolution capture and optionally return data.
    
    Args:
        return_data: If True, return captured samples
    
    Returns:
        dict with status, sample_count, and optionally samples array
    """
    global _capture_active, _capture_buffer
    
    was_active = _capture_active
    _capture_active = False
    
    sample_count = len(_capture_buffer)
    result = {
        "status": "ok",
        "was_active": was_active,
        "sample_count": sample_count,
    }
    
    if return_data and sample_count > 0:
        # Convert to list of dicts for JSON serialization
        samples = []
        for s in _capture_buffer:
            samples.append({
                "time_s": s[0],
                "freq_hz": s[1],
                "iu": s[2],
                "iv": s[3],
                "iw": s[4],
                "vu_pwm": s[5],
                "vv_pwm": s[6],
                "vw_pwm": s[7],
            })
        result["samples"] = samples
    
    # Clear buffer after retrieval
    _capture_buffer = []
    
    return result


def capture_status_dac() -> dict:
    """Get current capture status.
    
    Returns:
        dict with active status and sample count
    """
    return {
        "active": _capture_active,
        "sample_count": len(_capture_buffer),
        "max_samples": _capture_max_samples,
        "sample_interval_ms": _CAPTURE_SAMPLE_INTERVAL * 1000,
    }


# =============================================================================
# MODULE CLEANUP
# =============================================================================

def _cleanup():
    """Cleanup on module unload."""
    global _output_running, _ltc2668
    
    _output_running = False
    
    if _ltc2668 is not None:
        try:
            _ltc2668.close()
        except Exception:
            pass
        _ltc2668 = None


import atexit
atexit.register(_cleanup)
