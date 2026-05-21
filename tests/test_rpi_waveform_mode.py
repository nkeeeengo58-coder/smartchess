import time

import pytest

from pi.rpi_service import dac


def test_dac_fixed_waveform_mode_updates_status():
    try:
        dac.stop_output()
    except Exception:
        pass

    try:
        dac.set_waveform_mode(
            "fixed",
            iu=2.0,
            iv=1.5,
            iw=1.8,
            vu=0.5,
            vv=0.6,
            vw=0.7,
        )
        dac.start_output()
        status = None
        deadline = time.time() + 0.3
        while time.time() < deadline:
            status = dac.get_status()
            if abs(float(status["iu"]) - 2.0) < 1e-6 and abs(float(status["vu"]) - 0.5) < 1e-6:
                break
            time.sleep(0.01)

        assert status is not None

        assert status["waveform_mode"] == "fixed"
        assert abs(float(status["iu"]) - 2.0) < 1e-6
        assert abs(float(status["iv"]) - 1.5) < 1e-6
        assert abs(float(status["iw"]) - 1.8) < 1e-6
        assert abs(float(status["vu"]) - 0.5) < 1e-6
        assert abs(float(status["vv"]) - 0.6) < 1e-6
        assert abs(float(status["vw"]) - 0.7) < 1e-6
        assert abs(float(status["vouts"][0]) - 2.0) < 1e-4
        assert abs(float(status["vouts"][3]) - 0.5) < 1e-4
    finally:
        dac.set_waveform_mode("auto")
        dac.set_freq(0.0)
        try:
            dac.stop_output()
        except Exception:
            pass


def test_run_waveform_mode_endpoint(monkeypatch):
    pytest.importorskip("flask")
    from pi.rpi_service import main as rpi_main

    recorded = {}

    def fake_start_output():
        recorded["started"] = True

    def fake_set_waveform_mode(mode, **kwargs):
        recorded["mode"] = mode
        recorded["kwargs"] = kwargs
        return {"mode": mode, "fixed_outputs": kwargs}

    monkeypatch.setattr(rpi_main.dac, "start_output", fake_start_output)
    monkeypatch.setattr(rpi_main.dac, "set_waveform_mode", fake_set_waveform_mode)

    client = rpi_main.app.test_client()
    response = client.post(
        "/api/v1/run/waveform_mode",
        json={
            "mode": "fixed",
            "iu": 1.7,
            "iv": 1.6,
            "iw": 1.5,
            "vu": 0.1,
            "vv": 0.2,
            "vw": 0.3,
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert recorded["started"] is True
    assert recorded["mode"] == "fixed"
    assert recorded["kwargs"]["iu"] == 1.7
    assert recorded["kwargs"]["vw"] == 0.3


def test_run_waveform_mode_endpoint_rejects_invalid_mode():
    pytest.importorskip("flask")
    from pi.rpi_service import main as rpi_main

    client = rpi_main.app.test_client()
    response = client.post("/api/v1/run/waveform_mode", json={"mode": "invalid"})
    assert response.status_code == 400
    payload = response.get_json()
    assert payload["ok"] is False