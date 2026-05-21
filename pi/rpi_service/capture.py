"""Capture subsystem skeleton.

start_capture returns a simple handle (dict). stop_capture accepts that handle.
In a real implementation, this module would control ADC/DAQ hardware and save CSV files.
"""
import logging
from typing import Any, Dict, List

LOG = logging.getLogger("rpi.capture")

_ACTIVE_CAPTURES: Dict[str, Dict[str, Any]] = {}


def start_capture(rate_hz: int = 1000, channels: List[int] = None) -> Dict[str, Any]:
    if channels is None:
        channels = []
    handle = {"id": "cap-1", "rate_hz": rate_hz, "channels": channels}
    _ACTIVE_CAPTURES[handle["id"]] = handle
    LOG.info("Started capture: %s", handle)
    return handle


def stop_capture(handle: Dict[str, Any]):
    try:
        hid = handle.get("id")
        _ACTIVE_CAPTURES.pop(hid, None)
        LOG.info("Stopped capture: %s", hid)
    except Exception:
        LOG.exception("stop_capture error")


def stop_all():
    _ACTIVE_CAPTURES.clear()


def status() -> Dict[str, Any]:
    return {"active": len(_ACTIVE_CAPTURES)}


def get_last_csv(handle: Dict[str, Any]) -> str:
    # Placeholder path
    return "/tmp/capture_last.csv"
