"""
PC-specific MF Tab GUI (moved into `gui.pc`)

This file is the same GUI code but placed under `gui.pc` to make it explicit
that it targets a developer PC (Tkinter) rather than Raspberry Pi hardware.
"""
import sys
import os

# Suppress multiprocessing executable path warning on Windows
# The warning is printed to stderr, so we temporarily redirect it
if sys.platform == "win32":
    import io
    _old_stderr = sys.stderr
    sys.stderr = io.StringIO()
    try:
        import multiprocessing
        multiprocessing.set_executable(sys.executable)
    finally:
        sys.stderr = _old_stderr

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
from pathlib import Path as _Path

# When running this file directly, ensure the project root is on sys.path
# so top-level packages like `host_client` can be imported.
try:
    # Resolve project root to the `smartchess` folder (two levels up from this file)
    _project_root = _Path(__file__).resolve().parents[2]
    if str(_project_root) not in sys.path:
        sys.path.insert(0, str(_project_root))
except Exception:
    pass

from host_client.client import SmartCheckerClient
from gui.pc.ws_tk_sample import WSApp
import requests
import time
import json
import math
import random
import re
import ast
from pathlib import Path
try:
    import serial
    from serial.tools import list_ports
    HAS_PYSERIAL = True
except Exception:
    serial = None
    list_ports = None
    HAS_PYSERIAL = False
try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    HAS_MATPLOTLIB = True
except Exception:
    HAS_MATPLOTLIB = False


def _friendly_error_message(e: Exception) -> str:
    """Return a user-friendly Japanese message for common connection errors."""
    msg = str(e)
    if any(s in msg for s in (
        'Failed to establish a new connection',
        'Connection refused',
        'WinError 10061',
        'Max retries exceeded'
    )):
        return (
            "モックサーバに接続できませんでした。\n"
            "`host_client/mock_server.py` が起動しているか、ホストとポート(例: 127.0.0.1:8000)を確認してください。\n\n"
            f"詳細: {msg}"
        )
    try:
        import requests
        if isinstance(e, requests.exceptions.ConnectionError):
            return (
                "接続エラー: サーバが起動していないかホスト/ポートが間違っています。\n"
                f"詳細: {msg}"
            )
    except Exception:
        pass
    return msg


class LEDIndicator(ttk.Frame):
    def __init__(self, parent, label: str):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, width=24, height=24, highlightthickness=0)
        self.canvas.grid(row=0, column=0, padx=(0, 6))
        self.text = ttk.Label(self, text=label)
        self.text.grid(row=0, column=1)
        self._id = self.canvas.create_oval(2, 2, 22, 22, fill="#888888")

    def set_on(self, on: bool):
        color = "#33cc33" if on else "#888888"
        self.canvas.itemconfigure(self._id, fill=color)


class MFDIControls(ttk.Frame):
    def __init__(self, parent, base_url: str):
        super().__init__(parent, padding=8)
        ttk.Label(self, text="MFDI Controls", font=(None, 12, "bold")).pack(anchor="w")

        self.client = SmartCheckerClient(base_url=base_url)

        # RasPi (I2C bridge) target
        target_frame = ttk.Frame(self)
        target_frame.pack(anchor="w", pady=(2, 6))
        ttk.Label(target_frame, text="RasPi host:").pack(side="left")
        self._pi_host_var = tk.StringVar(value="192.168.11.41")
        ttk.Entry(target_frame, textvariable=self._pi_host_var, width=16).pack(side="left", padx=4)
        ttk.Label(target_frame, text=":").pack(side="left")
        self._pi_port_var = tk.StringVar(value="8000")
        ttk.Entry(target_frame, textvariable=self._pi_port_var, width=6).pack(side="left", padx=4)

        cb_frame = ttk.Frame(self)
        cb_frame.pack(anchor="w", pady=6)

        self.bit_vars = [tk.IntVar(value=0) for _ in range(4)]
        for i in range(4):
            cb = ttk.Checkbutton(cb_frame, text=f"CH{i+1}", variable=self.bit_vars[i])
            cb.grid(row=0, column=i, padx=4)

        btn_frame = ttk.Frame(self)
        btn_frame.pack(anchor="w", pady=8)
        ttk.Button(btn_frame, text="反映", command=self._do_reflect).grid(row=0, column=0, padx=6)
        ttk.Button(btn_frame, text="STOP", command=self._do_stop).grid(row=0, column=1, padx=6)

        # --- MFAI: Analog Input controls (AI1, AI2)
        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill="x", pady=(8,6))
        ttk.Label(self, text="MFAI (Analog Input to inverter)", font=(None, 10, "bold")).pack(anchor="w")
        self._aip_frame = ttk.Frame(self)
        self._aip_frame.pack(fill="x", pady=4)

        self._ai_param_vars = []
        self._ai_value_vars = []
        for i in range(2):
            row = ttk.Frame(self._aip_frame)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=f"AI{i+1}:").grid(row=0, column=0, sticky="w")
            param_var = tk.StringVar(value="0-10V")
            cb = ttk.Combobox(row, values=["0-10V", "-10-10V", "0-20mA", "4-20mA"], textvariable=param_var, width=10)
            cb.grid(row=0, column=1, padx=6)
            val_var = tk.StringVar(value="0.0")
            ttk.Entry(row, textvariable=val_var, width=10).grid(row=0, column=2, padx=6)
            ttk.Button(row, text="Set", command=(lambda idx=i, p=param_var, v=val_var: self._do_set_ai(idx+1, p.get(), v.get()))).grid(row=0, column=3, padx=6)
            lbl = ttk.Label(row, text=" ")
            lbl.grid(row=0, column=4, padx=6)
            self._ai_param_vars.append(param_var)
            self._ai_value_vars.append((val_var, lbl))

        # --- LUNA DI Signals: digital outputs via IO Expander I/O0..I/O4
        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill="x", pady=(8, 6))
        ttk.Label(self, text="LUNA DI Signals", font=(None, 10, "bold")).pack(anchor="w")

        self._luna_signal_names = ["BTA", "MCA", "VACON*", "SC*", "FU*"]
        self._luna_bit_vars = [tk.IntVar(value=0) for _ in self._luna_signal_names]

        luna_frame = ttk.Frame(self)
        luna_frame.pack(anchor="w", pady=(4, 6))
        for i, name in enumerate(self._luna_signal_names):
            cb = ttk.Checkbutton(luna_frame, text=name, variable=self._luna_bit_vars[i])
            cb.grid(row=0, column=i, padx=4, sticky="w")

        luna_btn_frame = ttk.Frame(self)
        luna_btn_frame.pack(anchor="w", pady=(0, 6))
        ttk.Button(luna_btn_frame, text="反映", command=self._do_luna_reflect).grid(row=0, column=0, padx=6)
        ttk.Button(luna_btn_frame, text="STOP", command=self._do_luna_stop).grid(row=0, column=1, padx=6)

        # --- GAIA DI Signals: digital outputs via IO Expander I/O8..I/O10
        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill="x", pady=(8, 6))
        ttk.Label(self, text="GAIA DI Signals", font=(None, 10, "bold")).pack(anchor="w")

        self._gaia_signal_names = ["CUV*", "PUV*", "FANFLT*"]
        self._gaia_bit_vars = [tk.IntVar(value=0) for _ in self._gaia_signal_names]

        gaia_frame = ttk.Frame(self)
        gaia_frame.pack(anchor="w", pady=(4, 6))
        for i, name in enumerate(self._gaia_signal_names):
            cb = ttk.Checkbutton(gaia_frame, text=name, variable=self._gaia_bit_vars[i])
            cb.grid(row=0, column=i, padx=4, sticky="w")

        gaia_btn_frame = ttk.Frame(self)
        gaia_btn_frame.pack(anchor="w", pady=(0, 6))
        ttk.Button(gaia_btn_frame, text="反映", command=self._do_gaia_reflect).grid(row=0, column=0, padx=6)
        ttk.Button(gaia_btn_frame, text="STOP", command=self._do_gaia_stop).grid(row=0, column=1, padx=6)

    def _run_in_bg(self, fn, *args, on_done=None):
        def worker():
            try:
                res = fn(*args)
            except Exception as e:
                msg = _friendly_error_message(e)
                self.after(0, lambda m=msg: messagebox.showerror("Error", m))
                return
            if on_done:
                self.after(0, lambda: on_done(res))

        threading.Thread(target=worker, daemon=True).start()

    def _assemble_bits(self) -> int:
        v = 0
        for i in range(4):
            try:
                b = int(self.bit_vars[i].get())
            except Exception:
                b = 0
            if b:
                v |= (1 << i)
        return v

    def _do_reflect(self):
        v = self._assemble_bits()
        self._run_in_bg(lambda: self._pi_apply(v), on_done=lambda r: messagebox.showinfo("OK", f"RasPi di_byte set to {v}"))

    def _do_stop(self):
        for i in range(4):
            try:
                self.bit_vars[i].set(0)
            except Exception:
                pass
        self._run_in_bg(lambda: self._pi_apply(0), on_done=lambda r: messagebox.showinfo("OK", "all channels STOPPED (RasPi)"))

    def _pi_apply(self, di_byte: int):
        host = self._pi_host_var.get().strip() or "127.0.0.1"
        port = self._pi_port_var.get().strip() or "8000"
        url = f"http://{host}:{port}/api/v1/di/apply"
        resp = requests.post(url, json={"di_byte": int(di_byte)}, timeout=5)
        resp.raise_for_status()
        return resp.json()

    def _assemble_luna_bits(self) -> int:
        v = 0
        for i in range(len(self._luna_bit_vars)):
            try:
                b = int(self._luna_bit_vars[i].get())
            except Exception:
                b = 0
            if b:
                v |= (1 << i)
        return v

    def _do_luna_reflect(self):
        v = self._assemble_luna_bits()
        self._run_in_bg(lambda: self._pi_luna_apply(v), on_done=lambda r: messagebox.showinfo("OK", f"LUNA DI set to {v}"))

    def _do_luna_stop(self):
        for i in range(len(self._luna_bit_vars)):
            try:
                self._luna_bit_vars[i].set(0)
            except Exception:
                pass
        self._run_in_bg(lambda: self._pi_luna_apply(0), on_done=lambda r: messagebox.showinfo("OK", "LUNA DI STOPPED"))

    def _pi_luna_apply(self, luna_byte: int):
        host = self._pi_host_var.get().strip() or "127.0.0.1"
        port = self._pi_port_var.get().strip() or "8000"
        url = f"http://{host}:{port}/api/v1/di/luna/apply"
        resp = requests.post(url, json={"luna_byte": int(luna_byte)}, timeout=5)
        resp.raise_for_status()
        return resp.json()

    def _assemble_gaia_bits(self) -> int:
        v = 0
        for i in range(len(self._gaia_bit_vars)):
            try:
                b = int(self._gaia_bit_vars[i].get())
            except Exception:
                b = 0
            if b:
                v |= (1 << i)
        return v

    def _do_gaia_reflect(self):
        v = self._assemble_gaia_bits()
        self._run_in_bg(lambda: self._pi_gaia_apply(v), on_done=lambda r: messagebox.showinfo("OK", f"GAIA DI set to {v}"))

    def _do_gaia_stop(self):
        for i in range(len(self._gaia_bit_vars)):
            try:
                self._gaia_bit_vars[i].set(0)
            except Exception:
                pass
        self._run_in_bg(lambda: self._pi_gaia_apply(0), on_done=lambda r: messagebox.showinfo("OK", "GAIA DI STOPPED"))

    def _pi_gaia_apply(self, gaia_byte: int):
        host = self._pi_host_var.get().strip() or "127.0.0.1"
        port = self._pi_port_var.get().strip() or "8000"
        url = f"http://{host}:{port}/api/v1/di/gaia/apply"
        resp = requests.post(url, json={"gaia_byte": int(gaia_byte)}, timeout=5)
        resp.raise_for_status()
        return resp.json()

    def _do_set_ai(self, channel: int, mode: str, raw_value: str):
        try:
            if mode in ("0-10V", "-10-10V"):
                v = round(float(raw_value), 1)
            else:
                v = int(float(raw_value))
        except Exception:
            messagebox.showerror("Invalid", f"Invalid value for {mode}: {raw_value}")
            return

        def worker():
            try:
                payload = {"channel": f"ao{channel}", "mode": mode, "value": v}
                res = self.client._post("/io/ao", payload)
            except Exception as e:
                msg = _friendly_error_message(e)
                self.after(0, lambda m=msg: messagebox.showerror("Error", m))
                return
            err = abs(v) * 0.0001
            import time as _time
            ts = _time.strftime("%Y-%m-%d %H:%M:%S")
            try:
                val_var, lbl = self._ai_value_vars[channel-1]
                self.after(0, lambda: lbl.config(text=f"err±{err:.4f} ts:{ts}"))
                self.after(0, lambda: messagebox.showinfo("OK", f"AO{channel} set: {res}"))
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

class PowerFrame(ttk.Frame):
    def __init__(self, parent, base_url: str):
        super().__init__(parent, padding=8)
        ttk.Label(self, text="POWER", font=(None, 12, "bold")).pack(anchor="w")

        self.base_url = base_url
        
        # Parse host and port from base_url
        from urllib.parse import urlparse
        parsed = urlparse(base_url)
        default_host = parsed.hostname or "192.168.11.41"
        default_port = str(parsed.port) if parsed.port else "8000"

        host_frame = ttk.Frame(self)
        host_frame.pack(anchor="w", pady=(4, 6))
        ttk.Label(host_frame, text="RasPi host:").pack(side="left")
        self._pi_host_var = tk.StringVar(value=default_host)
        ttk.Entry(host_frame, textvariable=self._pi_host_var, width=16).pack(side="left", padx=4)
        ttk.Label(host_frame, text=":").pack(side="left")
        self._pi_port_var = tk.StringVar(value=default_port)
        ttk.Entry(host_frame, textvariable=self._pi_port_var, width=6).pack(side="left", padx=4)

        status_frame = ttk.Frame(self)
        status_frame.pack(anchor="w", pady=(6, 8))
        # PW_EN is the request signal to the inverter to enable its power stage
        self._led = LEDIndicator(status_frame, "INV PW_EN")
        self._led.pack(side="left")
        self._status_var = tk.StringVar(value="DISABLED")
        ttk.Label(status_frame, textvariable=self._status_var).pack(side="left", padx=8)

        btn_frame = ttk.Frame(self)
        btn_frame.pack(anchor="w")
        ttk.Button(btn_frame, text="ENABLE", command=lambda: self._do_set(True)).pack(side="left", padx=6)
        ttk.Button(btn_frame, text="DISABLE", command=lambda: self._do_set(False)).pack(side="left", padx=6)

        # query initial status
        try:
            self._run_in_bg(self._query_status, on_done=self._update_ui)
        except Exception:
            pass

    def _run_in_bg(self, fn, *args, on_done=None):
        def worker():
            try:
                res = fn(*args)
            except Exception as e:
                msg = _friendly_error_message(e)
                self.after(0, lambda m=msg: messagebox.showerror("Error", m))
                return
            if on_done:
                self.after(0, lambda: on_done(res))

        threading.Thread(target=worker, daemon=True).start()

    def _query_status(self):
        host = self._pi_host_var.get().strip() or "127.0.0.1"
        port = self._pi_port_var.get().strip() or "8000"
        url = f"http://{host}:{port}/api/v1/power"
        resp = requests.get(url, timeout=5)
        resp.raise_for_status()
        j = resp.json()
        # accept either {"ok": True, "on": bool} or {"on": bool}
        return bool(j.get("on") if isinstance(j, dict) else False)

    def _do_set(self, val: bool):
        self._run_in_bg(lambda: self._set_power(val), on_done=lambda r: self._update_ui(r))

    def _set_power(self, val: bool):
        host = self._pi_host_var.get().strip() or "127.0.0.1"
        port = self._pi_port_var.get().strip() or "8000"
        url = f"http://{host}:{port}/api/v1/power"
        resp = requests.post(url, json={"on": bool(val)}, timeout=5)
        resp.raise_for_status()
        j = resp.json()
        return bool(j.get("on", val))

    def _update_ui(self, is_on: bool):
        try:
            self._led.set_on(bool(is_on))
            self._status_var.set("ON" if is_on else "OFF")
        except Exception:
            pass
    


class MFDOIndicators(ttk.Frame):
    ITEMS = ["P2-PC", "P1-PC", "MA-MB-MC", "M1-M2", "M3-M4"]

    def __init__(self, parent, base_url: str, ws_url: str = None):
        super().__init__(parent, padding=8)
        ttk.Label(self, text="MFDO Indicators", font=(None, 12, "bold")).pack(anchor="w")

        self.leds = []
        grid = ttk.Frame(self)
        grid.pack(anchor="w", pady=6)
        for i, name in enumerate(self.ITEMS):
            li = LEDIndicator(grid, name)
            li.grid(row=i, column=0, sticky="w", pady=4)
            self.leds.append(li)

        self.status_label = ttk.Label(self, text="waiting for data...")
        self.status_label.pack(pady=6)

        ctrl = ttk.Frame(self)
        ctrl.pack(fill="x", pady=(2,6))
        ttk.Label(ctrl, text="MFAO Update:").pack(side="left")
        self._mfao_interval_var = tk.StringVar(value="20 ms")
        self._mfao_interval_cb = ttk.Combobox(ctrl, values=["1 ms", "5 ms", "10 ms", "20 ms", "50 ms", "100 ms", "200 ms", "500 ms"], textvariable=self._mfao_interval_var, width=8)
        self._mfao_interval_cb.pack(side="left", padx=6)
        ttk.Label(ctrl, text="(client throttle)").pack(side="left")
        self._mfao_interval_ms = 20
        self._last_mfao_update = 0.0
        def _on_interval_change(event=None):
            try:
                s = self._mfao_interval_var.get()
                self._mfao_interval_ms = int(s.split()[0])
            except Exception:
                self._mfao_interval_ms = 20
        self._mfao_interval_cb.bind("<<ComboboxSelected>>", _on_interval_change)

        mfaof = ttk.Frame(self)
        mfaof.pack(fill="x", pady=(4,0))
        ttk.Label(mfaof, text="MFAO (Analog Output)").grid(row=0, column=0, columnspan=3, sticky="w")
        self._mfao_vars = [tk.StringVar(value="-"), tk.StringVar(value="-")]
        self._mfao_pbars = []
        for i in range(2):
            ttk.Label(mfaof, text=f"MFAO{i+1}:").grid(row=i+1, column=0, sticky="w", padx=(0,6))
            ttk.Label(mfaof, textvariable=self._mfao_vars[i]).grid(row=i+1, column=1, sticky="w")
            pb = ttk.Progressbar(mfaof, orient=tk.HORIZONTAL, length=150, mode='determinate')
            pb.grid(row=i+1, column=2, sticky="w", padx=6)
            self._mfao_pbars.append(pb)

        # Initialize client and polling
        self.client = SmartCheckerClient(base_url=base_url)
        self._polling_thread = None
        self._stop_polling = False
        # allow other UI components to register for status updates
        self._status_listeners = []
        self._start_polling()

    def add_status_listener(self, cb):
        """Register a callback to be invoked with status `data` dict on each poll.

        The callback will be invoked in the Tk main thread (scheduled via `after`).
        """
        try:
            if callable(cb):
                self._status_listeners.append(cb)
        except Exception:
            pass

    def _start_polling(self):
        """Start background polling thread for status updates."""
        self._stop_polling = False
        def poll_worker():
            while not self._stop_polling:
                try:
                    # Poll REST API /api/v1/status at user-configured interval
                    response = self.client._get("/status")
                    if response and isinstance(response, dict):
                        data = response.get("data") or response
                        self.after(0, lambda d=data: self._apply_status(d))
                except Exception as e:
                    # Suppress errors for now
                    pass
                # Use configurable interval (default 100ms)
                interval_sec = getattr(self, '_mfao_interval_ms', 100) / 1000.0
                time.sleep(interval_sec)
        
        self._polling_thread = threading.Thread(target=poll_worker, daemon=True)
        self._polling_thread.start()

    def on_status(self, data: dict):
        self.after(0, lambda: self._apply_status(data))

    def _apply_status(self, data: dict):
        now_ms = time.time() * 1000.0
        mfao_allowed = (now_ms - getattr(self, '_last_mfao_update', 0.0)) >= getattr(self, '_mfao_interval_ms', 500)
        
        # Read do_byte (switch input state) and prefer mfdo_raw (reg 0x01)
        do_byte = data.get("do_byte")
        mfdo_raw = data.get('mfdo_raw')
        v = None
        if do_byte is not None:
            try:
                v = int(do_byte) & 0xFF
            except Exception:
                v = None
        # Prefer raw MFDO register (reg 0x01) if provided by status: use
        # active-LOW mapping where 0==ON. Expected raw values:
        # 0xFF -> P1=OFF,P2=OFF; 0xFD -> P1=ON,P2=OFF; 0xFE -> P1=OFF,P2=ON; 0xFC -> P1=ON,P2=ON
        try:
            raw = None
            if mfdo_raw is not None:
                raw = int(mfdo_raw) & 0xFF
                p1_on = ((raw >> 1) & 1) == 0
                p2_on = ((raw >> 0) & 1) == 0
            elif v is not None:
                # Fallback to do_byte semantics (processed nibble)
                p1_on = ((v >> 1) & 1) == 1
                p2_on = ((v >> 0) & 1) == 1
            else:
                p1_on = False
                p2_on = False
            if len(self.leds) > 1:
                self.leds[1].set_on(bool(p1_on))
            if len(self.leds) > 0:
                self.leds[0].set_on(bool(p2_on))
        except Exception:
            pass
        # Turn off other indicators (except P1/P2)
        for i in range(2, len(self.leds)):
            self.leds[i].set_on(False)
        # Show mfdo_raw if available, otherwise show do_byte or an informative message
        try:
            if raw is not None:
                disp = f"mfdo_raw=0x{raw:02X}"
            elif v is not None:
                disp = f"do_byte={v}"
            else:
                disp = "no mfdo_raw/do_byte"
        except Exception:
            disp = "status unknown"
        self.status_label.config(text=disp)
        dac = data.get("dac") or {}
        cur = dac.get("cur_freq")
        if cur is not None and mfao_allowed:
            try:
                self._mfao_vars[0].set(f"{cur:.2f} Hz")
                pct = min(100, max(0, (float(cur) / 60.0) * 100.0))
                self._mfao_pbars[0]['value'] = pct
            except Exception:
                pass
        ao1 = data.get("ao1")
        ao2 = data.get("ao2")
        if ao1 is not None and mfao_allowed:
            try:
                self._mfao_vars[0].set(str(ao1))
                self._mfao_pbars[0]['value'] = min(100, float(ao1))
            except Exception:
                pass
        if ao2 is not None and mfao_allowed:
            try:
                self._mfao_vars[1].set(str(ao2))
                self._mfao_pbars[1]['value'] = min(100, float(ao2))
            except Exception:
                pass
        if mfao_allowed:
            self._last_mfao_update = now_ms
        # notify listeners (e.g. RUN tab) about the raw status
        try:
            for cb in list(getattr(self, '_status_listeners', []) or []):
                try:
                    # schedule on main thread
                    self.after(0, lambda d=data, c=cb: c(d))
                except Exception:
                    pass
        except Exception:
            pass

    def stop(self):
        self._stop_polling = True
        try:
            if self._polling_thread and self._polling_thread.is_alive():
                self._polling_thread.join(timeout=1.0)
        except Exception:
            pass
        # cancel plot updater if running
        try:
            if getattr(self, '_plot_after_id', None):
                self.after_cancel(self._plot_after_id)
                self._plot_after_id = None
        except Exception:
            pass


class MemobusFrame(ttk.Frame):
    BAUDS = ["1.2", "2.4", "4.8", "9.6", "19.2", "38.4", "57.6", "76.8", "115.2"]

    def __init__(self, parent, base_url: str):
        super().__init__(parent, padding=8)
        self.client = SmartCheckerClient(base_url=base_url)
        ctrl = ttk.Frame(self)
        ctrl.pack(fill="x", pady=4)

        ttk.Label(ctrl, text="ボーレート:").grid(row=0, column=0, sticky="w")
        self.baud_cb = ttk.Combobox(ctrl, values=self.BAUDS, width=6)
        self.baud_cb.set(self.BAUDS[4])
        self.baud_cb.grid(row=0, column=1, sticky="w", padx=4)

        # Slave address input (default 'F' -> 0x0F). Place next to baud selector.
        ttk.Label(ctrl, text="スレーブ:").grid(row=0, column=2, sticky="w", padx=(12,0))
        self._slave_var = tk.StringVar(value="F")
        self._slave_entry = ttk.Entry(ctrl, textvariable=self._slave_var, width=6)
        self._slave_entry.grid(row=0, column=3, sticky="w", padx=(4,0))

        ttk.Label(ctrl, text="データ長:").grid(row=0, column=4, sticky="w", padx=(12,0))
        ttk.Label(ctrl, text="8 bit").grid(row=0, column=5, sticky="w")

        ttk.Label(ctrl, text="パリティ:").grid(row=0, column=6, sticky="w", padx=(12,0))
        self.parity_cb = ttk.Combobox(ctrl, values=["None", "Even", "Odd"], width=6)
        self.parity_cb.set("None")
        self.parity_cb.grid(row=0, column=7, sticky="w")

        ttk.Label(ctrl, text="ストップビット:").grid(row=0, column=8, sticky="w", padx=(12,0))
        ttk.Label(ctrl, text="1").grid(row=0, column=9, sticky="w")

        # Display format selection: Dec or Hex
        ttk.Label(ctrl, text="表示:").grid(row=0, column=10, sticky="w", padx=(12,0))
        self._display_format_var = tk.StringVar(value="Dec")
        self._display_format_cb = ttk.Combobox(ctrl, values=["Dec", "Hex", "Bin"], textvariable=self._display_format_var, width=6)
        self._display_format_cb.grid(row=0, column=11, sticky="w")

        # --- COM port selector (tabbed) ---
        self._com_notebook = ttk.Notebook(ctrl)
        # place notebook on its own row so tabs don't overlap other controls
        self._com_notebook.grid(row=1, column=0, columnspan=13, sticky="w", padx=(12,0), pady=(6,0))
        # mapping from notebook tab id -> device name (e.g. 'COM5')
        self._com_tab_device_map = {}
        # whether we've auto-connected once to a detected device
        self._auto_connect_done = False
        # populate with current ports
        self._populate_com_tabs()

        self._connected = False
        self._serial = None
        self._conn_status_var = tk.StringVar(value="Disconnected")
        self._conn_btn = ttk.Button(ctrl, text="接続", command=self._do_connect)
        self._conn_btn.grid(row=0, column=12, padx=6)
        ttk.Label(ctrl, textvariable=self._conn_status_var).grid(row=0, column=13, sticky="w")

        # Legacy online button left for compatibility with other UI flows
        self._online = False
        self.online_btn = ttk.Button(ctrl, text="OFFLINE", command=self._toggle_online)
        self.online_btn.grid(row=0, column=14, padx=12)

        # Refresh button for COM tabs
        ttk.Button(ctrl, text="更新", command=self._populate_com_tabs).grid(row=0, column=15, padx=(6,2))

        log_frame = ttk.Frame(self)
        log_frame.pack(fill="both", expand=False, pady=6)
        filt_frame = ttk.Frame(log_frame)
        filt_frame.pack(anchor="w")
        self.show_tx = tk.BooleanVar(value=True)
        self.show_rx = tk.BooleanVar(value=True)
        self.auto_scroll = tk.BooleanVar(value=True)
        ttk.Checkbutton(filt_frame, text="TX", variable=self.show_tx, command=self._render_logs).pack(side="left")
        ttk.Checkbutton(filt_frame, text="RX", variable=self.show_rx, command=self._render_logs).pack(side="left")

        self.log_text = tk.Text(log_frame, height=8, wrap="none")
        vs = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=vs.set)
        self.log_text.pack(side="left", fill="x", expand=True)
        vs.pack(side="left", fill="y")
        try:
            self.log_text.tag_config('TX', foreground='#1f77b4')
            self.log_text.tag_config('RX', foreground='#2ca02c')
            self.log_text.tag_config('ERR', foreground='#d62728')
            self.log_text.tag_config('TS', foreground='#888888')
        except Exception:
            pass

        tbl_frame = ttk.Frame(self)
        tbl_frame.pack(fill="both", expand=True, pady=6)

        hdr = ttk.Frame(tbl_frame)
        hdr.pack(fill="x")
        ttk.Label(hdr, text="Address", width=12).grid(row=0, column=0)
        ttk.Label(hdr, text="Read", width=8).grid(row=0, column=1)
        ttk.Label(hdr, text="Write", width=8).grid(row=0, column=2)
        ttk.Label(hdr, text="Data", width=12).grid(row=0, column=3)
        ttk.Label(hdr, text="上位(Byte)", width=10).grid(row=0, column=4)
        ttk.Label(hdr, text="下位(Byte)", width=10).grid(row=0, column=5)
        # small display format control here too so it's visible on narrow windows
        # Per-row display selector remains; remove redundant header-level selector to avoid confusion

        canvas = tk.Canvas(tbl_frame, height=180)
        vs = ttk.Scrollbar(tbl_frame, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vs.set)
        canvas.pack(side="left", fill="both", expand=True)
        vs.pack(side="left", fill="y")

        self.rows_container = ttk.Frame(canvas)
        self._rows_window = canvas.create_window((0, 0), window=self.rows_container, anchor="nw")

        def _on_frame_config(event):
            canvas.configure(scrollregion=canvas.bbox("all"))
        self.rows_container.bind("<Configure>", _on_frame_config)

        def _on_canvas_config(event):
            canvas.itemconfig(self._rows_window, width=event.width)
        canvas.bind("<Configure>", _on_canvas_config)

        self._rows = []

        ttk.Button(self, text="行を追加", command=self._add_row).pack(anchor="w", pady=(4,0))
        # Pre-populate with 10 rows for convenience (editable by user)
        try:
            for _ in range(10):
                self._add_row()
        except Exception:
            # if any problem occurs during startup, ignore and allow manual add
            pass

        self._logs = []
        self._log_capacity = 200

    def _insert_log_line(self, kind: str, text: str):
        ts = time.strftime("[%Y-%m-%d %H:%M:%S]")
        prefix = f"{ts} [{kind}] "
        body = text
        if kind == 'RX':
            try:
                j = json.loads(text)
                body = json.dumps(j, ensure_ascii=False, indent=2)
            except Exception:
                body = text
        self.log_text.insert('end', prefix, ('TS',))
        self.log_text.insert('end', body + "\n", (kind,))
        if self.auto_scroll.get():
            self.log_text.see('end')

    # --- Serial helpers ---
    def _list_com_ports(self):
        if not HAS_PYSERIAL:
            return []
        try:
            ports = list_ports.comports()
            # return list of (device, description)
            out = []
            for p in ports:
                desc = getattr(p, 'description', '') or ''
                out.append((p.device, desc))
            return out
        except Exception:
            return []

    def _populate_com_tabs(self):
        try:
            # remove existing tabs
            for t in list(self._com_notebook.tabs()):
                try:
                    self._com_notebook.forget(t)
                except Exception:
                    pass
        except Exception:
            pass
        ports = self._list_com_ports()
        # reset mapping
        self._com_tab_device_map = {}
        if not ports:
            f = ttk.Frame(self._com_notebook)
            ttk.Label(f, text="No COM ports found").pack(padx=6, pady=4)
            self._com_notebook.add(f, text="(none)")
            return
        sel_tab_to_choose = None
        # prefer device with description matching YASKAWA
        for device, desc in ports:
            f = ttk.Frame(self._com_notebook)
            label_text = f"{desc} ({device})" if desc else device
            ttk.Label(f, text=label_text).pack(anchor='w', padx=6, pady=2)
            self._com_notebook.add(f, text=label_text)
            # notebook.tabs() returns tab ids; last added is the recently appended
            try:
                tab_id = self._com_notebook.tabs()[-1]
                self._com_tab_device_map[tab_id] = device
                if desc and 'yaskawa' in desc.lower():
                    sel_tab_to_choose = tab_id
            except Exception:
                pass
        # auto-select YASKAWA tab if found
        try:
            if sel_tab_to_choose:
                self._com_notebook.select(sel_tab_to_choose)
                # auto-connect once when a YASKAWA device is detected
                try:
                    if not getattr(self, '_auto_connect_done', False):
                        # schedule connect after short delay to allow UI to settle
                        self.after(200, lambda: (self._do_connect(), setattr(self, '_auto_connect_done', True)))
                except Exception:
                    pass
        except Exception:
            pass

    def _get_selected_com(self) -> str:
        try:
            sel = self._com_notebook.select()
            if not sel:
                return ''
            return self._com_tab_device_map.get(sel, '')
        except Exception:
            return ''

    def _get_slave_addr(self) -> int:
        """Return the configured slave address as an int. Defaults to 0x0F on parse error."""
        try:
            s = getattr(self, '_slave_var', None)
            if s is None:
                return 0x0F
            return self._parse_int_allow_hex(s.get())
        except Exception:
            return 0x0F

    def _parse_int_allow_hex(self, s: str) -> int:
        """Parse integer allowing hex formats: '0x1F', '1Fh' or decimal.

        Raises ValueError on invalid input.
        """
        if s is None:
            raise ValueError('empty')
        t = str(s).strip()
        if not t:
            raise ValueError('empty')
        # 0x prefix
        if t.lower().startswith('0x'):
            return int(t, 16)
        # trailing h/H (e.g., '1Fh')
        if t.lower().endswith('h'):
            return int(t[:-1], 16)
        # If the string contains hex letters A-F, and is otherwise hex chars,
        # treat it as hexadecimal even without 0x (e.g. '004d' or '4D').
        import re
        if re.fullmatch(r"[0-9A-Fa-f]+", t) and re.search(r"[A-Fa-f]", t):
            return int(t, 16)
        # otherwise decimal
        return int(t, 10)

    def _refresh_com_ports(self):
        # repopulate notebook tabs
        try:
            self._populate_com_tabs()
        except Exception:
            pass

    def _open_serial(self, port: str, baud: int):
        if not HAS_PYSERIAL:
            raise RuntimeError('pyserial not installed; pip install pyserial')
        ser = serial.Serial(port=port, baudrate=baud, timeout=1)
        return ser

    def _close_serial(self):
        try:
            if self._serial is not None:
                self._serial.close()
        except Exception:
            pass
        self._serial = None

    def _modbus_crc16(self, data: bytes) -> int:
        """Compute Modbus RTU CRC16 (returns 16-bit int)."""
        crc = 0xFFFF
        for a in data:
            crc ^= a
            for _ in range(8):
                if (crc & 0x0001):
                    crc >>= 1
                    crc ^= 0xA001
                else:
                    crc >>= 1
        return crc

    def _modbus_rtu_request(self, unit: int, function: int, address: int, quantity: int) -> bytes:
        # pack into 6 bytes then append CRC (little-endian)
        msg = bytes([unit & 0xFF, function & 0xFF, (address >> 8) & 0xFF, address & 0xFF, (quantity >> 8) & 0xFF, quantity & 0xFF])
        crc = self._modbus_crc16(msg)
        msg += bytes([crc & 0xFF, (crc >> 8) & 0xFF])
        return msg

    def _modbus_rtu_read_response(self, resp: bytes, quantity: int):
        # expected: unit(1) func(1) byte_count(1) data(2*quantity) crc(2)
        if len(resp) < 5:
            raise ValueError('short response')
        # verify CRC
        body = resp[:-2]
        crc_recv = resp[-2] | (resp[-1] << 8)
        crc_calc = self._modbus_crc16(body)
        if crc_recv != crc_calc:
            raise ValueError('CRC mismatch')
        func = body[1]
        if func & 0x80:
            raise ValueError(f'Modbus exception code {body[2]}')
        byte_count = body[2]
        data_bytes = body[3:3+byte_count]
        vals = []
        for i in range(0, len(data_bytes), 2):
            hi = data_bytes[i]
            lo = data_bytes[i+1] if i+1 < len(data_bytes) else 0
            vals.append((hi << 8) | lo)
        return vals

    def _log(self, kind: str, text: str):
        self._logs.append((kind, text))
        if len(self._logs) > getattr(self, '_log_capacity', 1000):
            excess = len(self._logs) - self._log_capacity
            if excess > 0:
                del self._logs[0:excess]
        if (kind == "TX" and self.show_tx.get()) or (kind == "RX" and self.show_rx.get()):
            try:
                # Ensure UI updates always happen on the Tk main thread
                self.after(0, lambda k=kind, t=text: self._insert_log_line(k, t))
            except Exception:
                # Fallback: try direct insert (best-effort)
                try:
                    self._insert_log_line(kind, text)
                except Exception:
                    pass

    def _render_logs(self):
        self.log_text.delete("1.0", "end")
        for kind, text in self._logs:
            if (kind == "TX" and self.show_tx.get()) or (kind == "RX" and self.show_rx.get()):
                self._insert_log_line(kind, text)

    def _toggle_online(self):
        self._online = not self._online
        if self._online:
            self.online_btn.config(text="ONLINE")
            self.online_btn.config(style="Online.TButton")
            self._log("TX", "ONLINE pressed (simulated connect)")
        else:
            self.online_btn.config(text="OFFLINE")
            self.online_btn.config(style="TButton")
            self._log("TX", "OFFLINE pressed (simulated disconnect)")

    def _add_row(self):
        row = ttk.Frame(self.rows_container)
        row.pack(fill="x", pady=2, padx=2)
        self._rows.append(row)

        addr_var = tk.StringVar(value="0")
        data_var = tk.StringVar(value="-")
        addr_entry = ttk.Entry(row, textvariable=addr_var, width=12)
        addr_entry.grid(row=0, column=0, padx=4)
        data_entry = ttk.Entry(row, textvariable=data_var, width=24)
        data_entry.grid(row=0, column=3, padx=4)
        # per-row display selector (Dec/Hex/Bin) - defaults to global setting
        row_display_var = tk.StringVar(value=getattr(self, '_display_format_var', tk.StringVar(value='Dec')).get())
        row_display_cb = ttk.Combobox(row, values=["Dec", "Hex", "Bin"], textvariable=row_display_var, width=5, state='readonly')
        # place near the end to avoid shifting main columns; align under header combobox
        row_display_cb.grid(row=0, column=7, padx=(6,4))
        high_var = tk.StringVar(value="-")
        low_var = tk.StringVar(value="-")
        high_lbl = ttk.Label(row, textvariable=high_var, width=10)
        high_lbl.grid(row=0, column=4, padx=4)
        low_lbl = ttk.Label(row, textvariable=low_var, width=10)
        low_lbl.grid(row=0, column=5, padx=4)

        def do_read(event=None):
            try:
                addr = self._parse_int_allow_hex(addr_var.get())
            except Exception:
                messagebox.showerror("Invalid", "Address must be integer")
                return
            if not getattr(self, '_connected', False):
                messagebox.showerror("Not connected", "接続されていません。COMポートを選択して接続するか、HTTP接続を確立してください。")
                return
            self._log("TX", f"modbus_read addr={addr} unit=0x{self._get_slave_addr():02X}")

            def on_done(res):
                try:
                    # Support multiple response shapes:
                    # 1) {"ok": True, "data": {"values": [...]}}
                    # 2) {"values": [...]} (older/alternate)
                    # 3) plain list or scalar
                    data = None
                    if isinstance(res, dict):
                        # preferred: nested under data.values
                        d = res.get("data")
                        if isinstance(d, dict) and "values" in d:
                            data = d.get("values")
                        elif "values" in res:
                            data = res.get("values")
                        else:
                            # fallback: maybe data is direct
                            data = d if d is not None else res
                    else:
                        data = res

                    if isinstance(data, list) and data:
                        val = data[0]
                        data_entry.delete(0, "end")
                        # per-row format overrides global
                        fmt = row_display_var.get() if row_display_var is not None else getattr(self, '_display_format_var', tk.StringVar(value='Dec')).get()
                        try:
                            ival = int(val) & 0xFFFF
                        except Exception:
                            ival = None
                        # format data field
                        try:
                            # When Hex selected, show uppercase hex WITHOUT '0x' prefix (e.g., 03FD)
                            if fmt == 'Hex' and ival is not None:
                                data_entry.insert(0, f"{ival:04X}")
                            elif fmt == 'Bin' and ival is not None:
                                # show 16-bit binary
                                data_entry.insert(0, format(ival, '016b'))
                            else:
                                data_entry.insert(0, str(val))
                        except Exception:
                            data_entry.insert(0, str(val))
                        # display high/low bytes (16-bit register)
                        try:
                            if ival is None:
                                raise Exception('no int')
                            high = (ival >> 8) & 0xFF
                            low = ival & 0xFF
                            if fmt == 'Hex':
                                high_var.set(f"0x{high:02X}")
                                low_var.set(f"0x{low:02X}")
                            elif fmt == 'Bin':
                                high_var.set(f"{high:08b}")
                                low_var.set(f"{low:08b}")
                            else:
                                high_var.set(str(high))
                                low_var.set(str(low))
                        except Exception:
                            high_var.set("-")
                            low_var.set("-")
                    else:
                        data_entry.delete(0, "end")
                        fmt = row_display_var.get() if row_display_var is not None else getattr(self, '_display_format_var', tk.StringVar(value='Dec')).get()
                        try:
                            # Match list-case: Hex/Bin display
                            if isinstance(data, int) and fmt == 'Hex':
                                data_entry.insert(0, f"{data:04X}")
                            elif isinstance(data, int) and fmt == 'Bin':
                                data_entry.insert(0, format(data & 0xFFFF, '016b'))
                            else:
                                data_entry.insert(0, str(data))
                        except Exception:
                            data_entry.insert(0, str(data))
                        high_var.set("-")
                        low_var.set("-")
                    self._log("RX", json.dumps(res))
                except Exception:
                    self._log("RX", f"invalid read response: {res}")

            threading.Thread(target=lambda: self._call_read(addr, on_done), daemon=True).start()

        def do_write():
            # Parse address
            try:
                addr = self._parse_int_allow_hex(addr_var.get())
            except Exception:
                messagebox.showerror("Invalid", "Address must be integer")
                return

            # Parse data field: allow comma or whitespace separated values and hex formats
            raw = (data_var.get() or "").strip()
            if not raw:
                messagebox.showerror("Invalid", "Data is empty")
                return
            import re
            parts = [p for p in re.split(r"[,\s]+", raw) if p]
            vals = []
            # Interpret input based on per-row display selector (Dec/Hex/Bin)
            fmt = row_display_var.get() if row_display_var is not None else getattr(self, '_display_format_var', tk.StringVar(value='Dec')).get()
            try:
                for p in parts:
                    sp = p.strip()
                    if fmt == 'Bin':
                        # Accept optional 0b prefix, otherwise expect only 0/1 digits
                        if sp.lower().startswith('0b'):
                            sp2 = sp[2:]
                        else:
                            sp2 = sp
                        if not re.fullmatch(r"[01]+", sp2):
                            raise ValueError('binary digits only')
                        v = int(sp2, 2)
                    elif fmt == 'Hex':
                        # Accept 0x prefix, trailing 'h', or bare hex digits; treat plain digits as hex
                        # Use _parse_int_allow_hex to support 0x and trailing h; fall back to int(...,16)
                        try:
                            # if it contains hex letters or 0x/h, let helper parse
                            if sp.lower().startswith('0x') or sp.lower().endswith('h') or re.search(r"[A-Fa-f]", sp):
                                v = self._parse_int_allow_hex(sp)
                            else:
                                v = int(sp, 16)
                        except Exception:
                            # final fallback: try helper which may accept more forms
                            v = self._parse_int_allow_hex(sp)
                    else:
                        # Dec (default): keep flexible parsing to accept 0x/..h forms as before
                        v = self._parse_int_allow_hex(sp)

                    if v < 0 or v > 0xFFFF:
                        raise ValueError("value out of range")
                    vals.append(v)
            except Exception:
                messagebox.showerror("Invalid", "Data must match the selected display format (Dec/Hex/Bin). Max 0xFFFF per value.")
                return

            if len(vals) == 0:
                messagebox.showerror("Invalid", "No data values parsed")
                return

            if len(vals) > 16:
                messagebox.showerror("Invalid", "Can write at most 16 registers at once")
                return

            if not getattr(self, '_connected', False):
                messagebox.showerror("Not connected", "接続されていません。COMポートを選択して接続するか、HTTP接続を確立してください。")
                return

            # log summary
            if len(vals) == 1:
                self._log("TX", f"modbus_write addr={addr} val={vals[0]} unit=0x{self._get_slave_addr():02X}")
            else:
                self._log("TX", f"modbus_write addr={addr} qty={len(vals)} vals={vals} unit=0x{self._get_slave_addr():02X}")

            def on_done(res):
                try:
                    self._log("RX", json.dumps(res))
                except Exception:
                    self._log("RX", str(res))

            # Allow tests to request synchronous invocation of _call_write by
            # setting `self._sync_write = True`. Default behaviour is to run the
            # write in a background thread to avoid blocking the UI.
            sync = getattr(self, '_sync_write', False)
            if sync:
                try:
                    self._call_write(addr, vals, on_done)
                except Exception:
                    pass
            else:
                threading.Thread(target=lambda: self._call_write(addr, vals, on_done), daemon=True).start()

        read_btn = ttk.Button(row, text="Read", command=do_read)
        read_btn.grid(row=0, column=1, padx=4)
        write_btn = ttk.Button(row, text="Write", command=do_write)
        write_btn.grid(row=0, column=2, padx=4)

        def do_delete(r=row):
            try:
                r.destroy()
            except Exception:
                pass
            try:
                self._rows.remove(r)
            except ValueError:
                pass

        del_btn = ttk.Button(row, text="削除", command=do_delete)
        del_btn.grid(row=0, column=8, padx=4)

        addr_entry.bind("<Return>", do_read)

    def _call_read(self, addr: int, on_done):
        # Allow read via serial (if connected) or HTTP client.
        if not getattr(self, '_connected', False):
            self.after(0, lambda: messagebox.showerror("Not connected", "接続されていません。COMポートを選択して接続するか、HTTP接続を確立してください。"))
            return

        # Serial path (Modbus RTU)
        if getattr(self, '_serial', None):
            try:
                unit = self._get_slave_addr()
                func = 0x03
                qty = 1
                msg = self._modbus_rtu_request(unit, func, addr, qty)
                try:
                    self._log("TX", f"RAW {msg.hex().upper()}")
                except Exception:
                    pass
                # write
                self._serial.reset_input_buffer()
                self._serial.write(msg)
                # read until we can parse a full frame or timeout
                resp = b''
                deadline = time.time() + getattr(self._serial, 'timeout', 1.0)
                while time.time() < deadline:
                    chunk = self._serial.read(256)
                    if chunk:
                        resp += chunk
                        try:
                            vals = self._modbus_rtu_read_response(resp, qty)
                            break
                        except Exception:
                            # incomplete or CRC mismatch; keep reading until timeout
                            pass
                    else:
                        time.sleep(0.01)
                if not resp:
                    raise ValueError('short serial response')
                vals = self._modbus_rtu_read_response(resp, qty)
                res = {"ok": True, "data": {"values": vals}}
            except Exception as e:
                emsg = str(e)
                # Report serial read error to user
                self.after(0, lambda m=emsg: messagebox.showerror("Serial Error", m))
                return
            self.after(0, lambda: on_done(res))
            return

        # HTTP client path
        if getattr(self, 'client', None):
            try:
                # Log HTTP payload so we can confirm unit being sent
                try:
                    self._log("TX", json.dumps({"address": addr, "quantity": 1, "unit_id": self._get_slave_addr(), "function_code": 0x03}))
                except Exception:
                    pass
                res = self.client.modbus_read(address=addr, quantity=1, unit_id=self._get_slave_addr(), function_code=0x03)
            except Exception as e:
                msg = _friendly_error_message(e)
                self.after(0, lambda m=msg: messagebox.showerror("Error", m))
                return
            self.after(0, lambda: on_done(res))
            return

        # fallback: not connected
        self.after(0, lambda: messagebox.showerror("Not connected", "接続されていません。COMポートを選択して接続するか、HTTP接続を確立してください。"))

    def _do_connect(self):
        # If a COM tab is selected, open serial; otherwise try existing HTTP client
        com = (self._get_selected_com() or '').strip()
        if com:
            # open serial in background
            def worker_serial():
                try:
                    try:
                        baud = int(float(self.baud_cb.get()) * 1000)
                    except Exception:
                        baud = 19200
                    ser = self._open_serial(com, baud)
                except Exception as e:
                    msg = str(e)
                    try:
                        self._log("ERROR", f"Serial open failed: {msg}")
                    except Exception:
                        pass
                    self.after(0, lambda m=msg: self._conn_status_var.set(f"Serial open failed: {m}"))
                    return
                self._serial = ser
                self.client = None
                self._connected = True
                self.after(0, lambda: self._conn_status_var.set(f"Serial {com} @{baud}"))
                self.after(0, lambda: self._conn_btn.config(text='切断', command=self._do_disconnect))

            threading.Thread(target=worker_serial, daemon=True).start()
            return

        # No COM selected: verify preconfigured HTTP client (created at init)
        def worker_http():
            try:
                self.client.get_di()
            except Exception as e:
                msg = _friendly_error_message(e)
                try:
                    self._log("ERROR", f"HTTP connection failed: {msg}")
                except Exception:
                    pass
                self.after(0, lambda m=msg: self._conn_status_var.set(f"Connection failed: {m}"))
                return
            # success (self.client already configured in __init__)
            self._serial = None
            self._connected = True
            self.after(0, lambda: self._conn_status_var.set("Connected (HTTP)"))
            self.after(0, lambda: self._conn_btn.config(text='切断', command=self._do_disconnect))

        threading.Thread(target=worker_http, daemon=True).start()

    def _do_disconnect(self):
        try:
            # drop client reference
            self.client = None
            # close serial if any
            try:
                self._close_serial()
            except Exception:
                pass
        except Exception:
            pass
        self._connected = False
        self._conn_status_var.set('Disconnected')
        self._conn_btn.config(text='接続', command=self._do_connect)

    def _call_write(self, addr: int, val_or_vals, on_done):
        """Write single or multiple registers. val_or_vals may be an int or list of ints."""
    # Serial path: always use func 0x10 (multiple registers) with configured slave.
        if getattr(self, '_serial', None):
            # normalize to list of values and determine v0 early so fallback can access it
            if isinstance(val_or_vals, (list, tuple)):
                vals_list = list(val_or_vals)
            else:
                vals_list = [int(val_or_vals)]
            if not vals_list:
                self.after(0, lambda: messagebox.showerror("Invalid", "No data values"))
                return
            v0 = int(vals_list[0])
            try:
                unit = self._get_slave_addr()
                func = 0x10
                # Per requirement: always send data quantity = 1 (0x0001) and byte count = 0x02
                qty = 1
                byte_count = 2
                # build data bytes for single register (high then low)
                data_bytes = bytearray([ (v0 >> 8) & 0xFF, v0 & 0xFF ])
                # build data bytes for single register (high then low)
                data_bytes = bytearray([ (v0 >> 8) & 0xFF, v0 & 0xFF ])
                msg = bytes([unit & 0xFF, func & 0xFF, (addr >> 8) & 0xFF, addr & 0xFF, (qty >> 8) & 0xFF, qty & 0xFF, byte_count & 0xFF]) + bytes(data_bytes)

                crc = self._modbus_crc16(msg)
                msg += bytes([crc & 0xFF, (crc >> 8) & 0xFF])
                # write (log raw TX hex for debugging)
                try:
                    self._log("TX", f"RAW {msg.hex().upper()}")
                except Exception:
                    pass
                self._serial.reset_input_buffer()
                self._serial.write(msg)

                # read until timeout; device may return either normal echo (8 bytes)
                # or an exception response (5 bytes). Collect whatever arrives until timeout.
                resp = b''
                deadline = time.time() + getattr(self._serial, 'timeout', 1.0)
                while time.time() < deadline:
                    chunk = self._serial.read(256)
                    if chunk:
                        resp += chunk
                        # if we've got at least 5 bytes we can try to validate CRC and stop early
                        if len(resp) >= 5:
                            # check if CRC present (resp length >=5 means at least unit/func/exc/crc_lo/crc_hi)
                            break
                    else:
                        time.sleep(0.01)
                if len(resp) < 5:
                    raise ValueError('short serial response')
                try:
                    self._log("RX", f"RAW {resp.hex().upper()}")
                except Exception:
                    pass
                # verify CRC on the available frame (use whole resp)
                body = resp[:-2]
                crc_recv = resp[-2] | (resp[-1] << 8)
                crc_calc = self._modbus_crc16(body)
                if crc_recv != crc_calc:
                    raise ValueError(f'CRC mismatch (recv={crc_recv:04X} calc={crc_calc:04X})')
                func_resp = body[1] if len(body) > 1 else None
                # handle Modbus exception (func with MSB set)
                if func_resp and (func_resp & 0x80):
                    exc_code = body[2] if len(body) > 2 else None
                    raise ValueError(f'Modbus exception code {exc_code}')
                # normal response: for func10 we expect the echo (addr, qty) in body
                res = {"ok": True, "data": {"values": [v0]}}
            except Exception as e:
                self.after(0, lambda m=str(e): messagebox.showerror("Serial Error", m))
                return
            self.after(0, lambda: on_done(res))
            return

        # HTTP fallback: use client.modbus_write, forward list if provided
        try:
            # HTTP fallback: request function_code 0x10 and unit_id from UI; server may accept single-value writes as qty=1.
            if isinstance(val_or_vals, (list, tuple)):
                payload_vals = list(val_or_vals)
            else:
                payload_vals = [int(val_or_vals)]
            # Per requirement, send only the first value and set quantity to 1
            if not payload_vals:
                messagebox.showerror("Invalid", "No data to write")
                return
            payload_vals = [int(payload_vals[0])]
            try:
                # log payload for HTTP path too
                try:
                    self._log("TX", json.dumps({"address": addr, "unit_id": self._get_slave_addr(), "function_code": 0x10, "values": payload_vals}))
                except Exception:
                    pass
                res = self.client.modbus_write(address=addr, values=payload_vals, unit_id=self._get_slave_addr(), function_code=0x10)
            except Exception as e:
                msg = _friendly_error_message(e)
                self.after(0, lambda m=msg: messagebox.showerror("Error", m))
                return
        except Exception as e:
            msg = _friendly_error_message(e)
            self.after(0, lambda m=msg: messagebox.showerror("Error", m))
            return
        self.after(0, lambda: on_done(res))


class TestFrame(ttk.Frame):
    # Profiles UI removed: persistent profile list/editor is not present in this variant.
    def __init__(self, parent, base_url: str):
        super().__init__(parent, padding=8)
        self.client = SmartCheckerClient(base_url=base_url)
        self._running = False
        self._paused = False
        self._run_id = None

        main = ttk.Panedwindow(self, orient=tk.HORIZONTAL)
        main.pack(fill="both", expand=True)

        right = ttk.Frame(main)
        main.add(right, weight=1)

        self.voltage_class = tk.StringVar(value="200V")

        ttk.Label(right, text="Running Parameters", font=(None, 10, "bold")).pack(anchor="w")
        ttk.Label(right, text="Set the parameters below and press Start to send a run request to the RPi HIL Service.").pack(anchor="w")

        # 1) Mode selection
        modef = ttk.Frame(right)
        modef.pack(fill="x", pady=4)
        ttk.Label(modef, text="出力モード:").pack(side="left")
        self._waveform_mode_var = tk.StringVar(value="fixed")
        self._radio_auto = ttk.Radiobutton(
            modef, text="自動変動モード", value="auto",
            variable=self._waveform_mode_var, command=self._on_waveform_mode_changed
        )
        self._radio_auto.pack(side="left", padx=(8, 16))
        self._radio_fixed = ttk.Radiobutton(
            modef, text="固定値モード", value="fixed",
            variable=self._waveform_mode_var, command=self._on_waveform_mode_changed
        )
        self._radio_fixed.pack(side="left")

        # 2) Auto mode parameter area (disabled while fixed mode)
        ctrl = ttk.Frame(right)
        ctrl.pack(fill="x", pady=4)
        self._run_btn = ttk.Button(ctrl, text="RUN", command=self._start)
        self._run_btn.pack(side="left", padx=6)
        self._stop_btn = ttk.Button(ctrl, text="Stop", command=self._stop)
        self._stop_btn.pack(side="left", padx=6)
        # Waveform capture controls (kept as existing behavior)
        ttk.Button(ctrl, text="波形取得開始", command=self._capture_start_btn).pack(side="left", padx=6)
        ttk.Button(ctrl, text="波形取得完了", command=self._capture_finish_btn).pack(side="left", padx=6)

        params = ttk.Frame(right)
        params.pack(fill="x", pady=4)
        ttk.Label(params, text="電圧クラス:").grid(row=0, column=0, sticky="w")
        self.voltage_cb = ttk.Combobox(params, values=["200V", "400V"], textvariable=self.voltage_class, width=6)
        self.voltage_cb.grid(row=0, column=1, sticky="w", padx=4)
        self.voltage_cb.set(self.voltage_class.get())
        ttk.Label(params, text="最高周波数(Hz):").grid(row=0, column=2, sticky="w", padx=(12,0))
        self.highest_freq_var = tk.StringVar(value="60.00")
        self.highest_freq_entry = ttk.Entry(params, textvariable=self.highest_freq_var, width=8)
        self.highest_freq_entry.grid(row=0, column=3, sticky="w")
        ttk.Label(params, text="指令周波数(Hz):").grid(row=0, column=4, sticky="w", padx=(12,0))
        self.command_freq_var = tk.StringVar(value="60.00")
        self.command_freq_entry = ttk.Entry(params, textvariable=self.command_freq_var, width=8)
        self.command_freq_entry.grid(row=0, column=5, sticky="w")
        self.direction_var = tk.StringVar(value="FWD")
        dir_frame = ttk.Frame(params)
        dir_frame.grid(row=0, column=6, sticky="w", padx=(8,0))
        self.direction_fwd_radio = ttk.Radiobutton(dir_frame, text="FWD", value="FWD", variable=self.direction_var)
        self.direction_fwd_radio.pack(side="left")
        self.direction_rev_radio = ttk.Radiobutton(dir_frame, text="REV", value="REV", variable=self.direction_var)
        self.direction_rev_radio.pack(side="left")
        ttk.Label(params, text="可減速時間(s):").grid(row=0, column=7, sticky="w", padx=(12,0))
        self.decel_time_var = tk.StringVar(value="10.00")
        self.decel_time_entry = ttk.Entry(params, textvariable=self.decel_time_var, width=8)
        self.decel_time_entry.grid(row=0, column=8, sticky="w")
        ttk.Label(params, text="加速時間(s):").grid(row=0, column=11, sticky="w", padx=(12,0))
        self.accel_time_var = tk.StringVar(value="10.00")
        self.accel_time_entry = ttk.Entry(params, textvariable=self.accel_time_var, width=8)
        self.accel_time_entry.grid(row=0, column=12, sticky="w")
        ttk.Label(params, text="出力周波数(Hz):").grid(row=0, column=9, sticky="w", padx=(12,0))
        self.output_freq_var = tk.StringVar(value="0.00")
        ttk.Label(params, textvariable=self.output_freq_var).grid(row=0, column=10, sticky="w", padx=4)

        # 3) Fixed values for Iu/Iv/Iw/Vu/Vv/Vw — enabled only in fixed mode
        # Initial values per spec: Iu/Iv/Iw = 1.65V (DAC center = 0A), Vu/Vv/Vw = 0V
        self.fixed_iu_var = tk.StringVar(value="1.65")
        self.fixed_iv_var = tk.StringVar(value="1.65")
        self.fixed_iw_var = tk.StringVar(value="1.65")
        self.fixed_vu_var = tk.StringVar(value="0.0")
        self.fixed_vv_var = tk.StringVar(value="0.0")
        self.fixed_vw_var = tk.StringVar(value="0.0")

        _lbl_iu = ttk.Label(params, text="Iu[V]:")
        _lbl_iu.grid(row=1, column=0, sticky="w", pady=(6, 0))
        _entry_iu = ttk.Entry(params, textvariable=self.fixed_iu_var, width=6)
        _entry_iu.grid(row=1, column=1, sticky="w", pady=(6, 0))
        _lbl_iv = ttk.Label(params, text="Iv[V]:")
        _lbl_iv.grid(row=1, column=2, sticky="w", padx=(8, 0), pady=(6, 0))
        _entry_iv = ttk.Entry(params, textvariable=self.fixed_iv_var, width=6)
        _entry_iv.grid(row=1, column=3, sticky="w", pady=(6, 0))
        _lbl_iw = ttk.Label(params, text="Iw[V]:")
        _lbl_iw.grid(row=1, column=4, sticky="w", padx=(8, 0), pady=(6, 0))
        _entry_iw = ttk.Entry(params, textvariable=self.fixed_iw_var, width=6)
        _entry_iw.grid(row=1, column=5, sticky="w", pady=(6, 0))
        _lbl_vu = ttk.Label(params, text="Vu[V]:")
        _lbl_vu.grid(row=1, column=6, sticky="w", padx=(16, 0), pady=(6, 0))
        _entry_vu = ttk.Entry(params, textvariable=self.fixed_vu_var, width=6)
        _entry_vu.grid(row=1, column=7, sticky="w", pady=(6, 0))
        _lbl_vv = ttk.Label(params, text="Vv[V]:")
        _lbl_vv.grid(row=1, column=8, sticky="w", padx=(8, 0), pady=(6, 0))
        _entry_vv = ttk.Entry(params, textvariable=self.fixed_vv_var, width=6)
        _entry_vv.grid(row=1, column=9, sticky="w", pady=(6, 0))
        _lbl_vw = ttk.Label(params, text="Vw[V]:")
        _lbl_vw.grid(row=1, column=10, sticky="w", padx=(8, 0), pady=(6, 0))
        _entry_vw = ttk.Entry(params, textvariable=self.fixed_vw_var, width=6)
        _entry_vw.grid(row=1, column=11, sticky="w", pady=(6, 0))
        _btn_apply_fixed = ttk.Button(params, text="固定値適用", command=self._apply_fixed_values_btn)
        _btn_apply_fixed.grid(row=1, column=12, sticky="w", padx=(8, 0), pady=(6, 0))

        # 4) THMX/VPNX controls (kept available in both modes)
        ttk.Label(params, text="VpnX[V] (0-3.3):").grid(row=2, column=0, sticky="w", padx=(12,0), pady=(6, 0))
        self.vpnx_var = tk.StringVar(value="1.6")
        ttk.Entry(params, textvariable=self.vpnx_var, width=8).grid(row=2, column=1, sticky="w", pady=(6, 0))
        ttk.Button(params, text="Set VpnX", command=self._set_vpnx_btn).grid(row=2, column=2, sticky="w", padx=6, pady=(6, 0))
        ttk.Label(params, text="THMX[V] (0-3.3):").grid(row=2, column=3, sticky="w", padx=(12,0), pady=(6, 0))
        self.thmx_var = tk.StringVar(value="1.6")
        ttk.Entry(params, textvariable=self.thmx_var, width=8).grid(row=2, column=4, sticky="w", pady=(6, 0))
        ttk.Button(params, text="Set THMX", command=self._set_thmx_btn).grid(row=2, column=5, sticky="w", padx=6, pady=(6, 0))

        # Keep fixed-value widgets in a list for enable/disable toggling
        self._fixed_widgets = [
            _entry_iu, _entry_iv, _entry_iw,
            _entry_vu, _entry_vv, _entry_vw,
            _btn_apply_fixed,
        ]
        # Auto mode-only widgets to disable while fixed mode is selected
        self._auto_widgets = [
            self.voltage_cb,
            self.highest_freq_entry,
            self.command_freq_entry,
            self.direction_fwd_radio,
            self.direction_rev_radio,
            self.decel_time_entry,
            self.accel_time_entry,
            self._run_btn,
            self._stop_btn,
        ]
        # Apply initial state (auto mode → fixed widgets disabled)
        self._on_waveform_mode_changed()

        status_frame = ttk.Frame(right)
        status_frame.pack(fill="both", expand=True, pady=4)
        self.status_label = ttk.Label(status_frame, text="idle")
        self.status_label.pack(anchor="w")

        if HAS_MATPLOTLIB:
            # Create 3 stacked subplots: frequency, 3-phase current, 3-phase voltage
            self.fig = Figure(figsize=(6, 4))
            self.ax_freq = self.fig.add_subplot(311)
            self.ax_i = self.fig.add_subplot(312, sharex=self.ax_freq)
            self.ax_v = self.fig.add_subplot(313, sharex=self.ax_freq)

            self.ax_freq.set_title("Output Frequency")
            self.ax_freq.set_ylabel("Hz")
            self.ax_i.set_title("3-Phase Output Current")
            self.ax_i.set_ylabel("A")
            self.ax_v.set_title("3-Phase Output Phase Voltage")
            self.ax_v.set_ylabel("V")
            self.ax_v.set_xlabel("time(s)")

            # time base and buffers (keep limited history)
            self._tbuf = []
            self._t_capacity = 30000  # 30 seconds at 1kHz sampling

            # frequency buffer
            self._y_freq = []
            self._freq_line, = self.ax_freq.plot([], [], label='freq')

            # currents: Iu, Iv, Iw
            self._y_iu = []
            self._y_iv = []
            self._y_iw = []
            (self._iu_line,) = self.ax_i.plot([], [], label='Iu')
            (self._iv_line,) = self.ax_i.plot([], [], label='Iv')
            (self._iw_line,) = self.ax_i.plot([], [], label='Iw')
            self.ax_i.legend(loc='upper right')

            # voltages: Vu, Vv, Vw
            self._y_vu = []
            self._y_vv = []
            self._y_vw = []
            (self._vu_line,) = self.ax_v.plot([], [], label='Vu')
            (self._vv_line,) = self.ax_v.plot([], [], label='Vv')
            (self._vw_line,) = self.ax_v.plot([], [], label='Vw')
            self.ax_v.legend(loc='upper right')

            self.canvas = FigureCanvasTkAgg(self.fig, master=status_frame)
            self.canvas.get_tk_widget().pack(fill="both", expand=True)
        else:
            ttk.Label(status_frame, text="matplotlib not installed — waveform disabled").pack()

        logf = ttk.Frame(right)
        logf.pack(fill="both", expand=False, pady=4)
        ttk.Label(logf, text="Log").pack(anchor="w")
        self.log_text = tk.Text(logf, height=6)
        self.log_text.pack(fill="both", expand=True)
        csvf = ttk.Frame(logf)
        csvf.pack(fill="x")
        ttk.Button(csvf, text="Export CSV", command=self._export_csv).pack(side="left")

        ttk.Label(right, text="Script Console").pack(anchor="w")
        scf = ttk.Frame(right)
        scf.pack(fill="both", expand=False)
        self.script_text = tk.Text(scf, height=4)
        self.script_text.pack(fill="both", expand=True)
        ttk.Button(scf, text="Run Script", command=self._run_script).pack()

        self._start_time = None
        # capture state
        self._capturing = False
        self._capture_handle = None
        # live-plot flag: when False GUI does not record/draw real-time samples
        # Enable after high-resolution capture is fetched and plotted.
        self._live_plot_enabled = False
        # one-shot plot flag: when True, allow a single redraw after capture_finish
        # then automatically disable live plotting so subsequent status updates
        # are not appended to the buffers.
        self._one_shot_plot = False
        # plotting throttle flag
        self._need_redraw = False
        # start periodic plot updater (200ms)
        try:
            self.after(200, self._plot_updater)
        except Exception:
            pass
        # append logging counter for debug
        self._append_counter = 0

    def _run_in_bg(self, fn, *args, on_done=None):
        """Utility: run `fn(*args)` in background thread and call `on_done(res)` on UI thread."""
        def worker():
            try:
                res = fn(*args)
            except Exception as e:
                msg = _friendly_error_message(e)
                # report error on main thread
                try:
                    self.after(0, lambda m=msg: messagebox.showerror("Error", m))
                except Exception:
                    pass
                return
            if on_done:
                try:
                    self.after(0, lambda: on_done(res))
                except Exception:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def _set_vpnx_btn(self):
        try:
            v = float(self.vpnx_var.get())
        except Exception:
            messagebox.showerror("Invalid", "VpnX must be a number (0-3.3)")
            return
        v = max(0.0, min(3.3, v))

        def worker(val):
            try:
                if getattr(self, 'client', None) and hasattr(self.client, 'post_dac_set_vpnx'):
                    return self.client.post_dac_set_vpnx(val)
                else:
                    return self.client._post('/dac/vpnx', {'vpnx': val})
            except Exception as e:
                raise

        def on_done(res):
            try:
                messagebox.showinfo('OK', f'VpnX set: {v} (server response: {res})')
            except Exception:
                pass

        self._run_in_bg(worker, v, on_done=on_done)

    def _set_thmx_btn(self):
        try:
            v = float(self.thmx_var.get())
        except Exception:
            messagebox.showerror("Invalid", "THMX must be a number (0-3.3)")
            return
        v = max(0.0, min(3.3, v))

        def worker(val):
            try:
                if getattr(self, 'client', None) and hasattr(self.client, 'post_dac_set_thmx'):
                    return self.client.post_dac_set_thmx(val)
                else:
                    return self.client._post('/dac/thmx', {'thmx': val})
            except Exception as e:
                raise

        def on_done(res):
            try:
                messagebox.showinfo('OK', f'THMX set: {v} (server response: {res})')
            except Exception:
                pass

        self._run_in_bg(worker, v, on_done=on_done)

    def _on_waveform_mode_changed(self):
        """Toggle fixed-mode and auto-mode widgets based on selected waveform mode."""
        mode_var = getattr(self, '_waveform_mode_var', None)
        is_fixed = (mode_var is not None and mode_var.get() == "fixed")
        fixed_state = "normal" if is_fixed else "disabled"
        auto_state = "disabled" if is_fixed else "normal"
        for widget in getattr(self, '_fixed_widgets', []):
            try:
                widget.configure(state=fixed_state)
            except Exception:
                pass
        for widget in getattr(self, '_auto_widgets', []):
            try:
                widget.configure(state=auto_state)
            except Exception:
                pass

    def _apply_fixed_values_btn(self):
        """Apply the current fixed Iu/Iv/Iw/Vu/Vv/Vw values to the server immediately."""
        try:
            iu = max(0.0, min(3.3, float(self.fixed_iu_var.get())))
            iv = max(0.0, min(3.3, float(self.fixed_iv_var.get())))
            iw = max(0.0, min(3.3, float(self.fixed_iw_var.get())))
            vu = max(0.0, min(3.3, float(self.fixed_vu_var.get())))
            vv = max(0.0, min(3.3, float(self.fixed_vv_var.get())))
            vw = max(0.0, min(3.3, float(self.fixed_vw_var.get())))
        except Exception:
            messagebox.showerror("Invalid", "Iu/Iv/Iw/Vu/Vv/Vw の値は 0-3.3 の数値を入力してください")
            return

        def worker():
            try:
                return self.client._post("/run/waveform_mode", {
                    "mode": "fixed",
                    "iu": iu, "iv": iv, "iw": iw,
                    "vu": vu, "vv": vv, "vw": vw,
                })
            except Exception as e:
                raise

        def on_done(res):
            try:
                messagebox.showinfo(
                    "OK",
                    f"固定値適用:\n  Iu={iu:.3f}V  Iv={iv:.3f}V  Iw={iw:.3f}V\n"
                    f"  Vu={vu:.3f}V  Vv={vv:.3f}V  Vw={vw:.3f}V"
                )
            except Exception:
                pass

        self._run_in_bg(worker, on_done=on_done)

    def on_status(self, data: dict):
        """Receive polled status data (from MFDOIndicators) and update plots.

        Expected data shapes (flexible):
          data['dac'] may contain 'cur_freq' and phase currents/voltages.
          currents: 'i_a','i_b','i_c' or 'ia','ib','ic' or 'i' list
          voltages: 'v_a','v_b','v_c' or 'va','vb','vc' or 'v' list
        """
        try:
            self._log(f"on_status called capturing={getattr(self, '_capturing', False)} running={getattr(self, '_running', False)} samples={len(getattr(self, '_tbuf', []))}")
        except Exception:
            pass
        if not HAS_MATPLOTLIB:
            return
        try:
            dac = data.get('dac') or {}
        except Exception:
            dac = {}

        # timestamp relative to capture start (preferred) then run start, else absolute
        now = time.time()
        if getattr(self, '_capturing', False) and getattr(self, '_capture_start_time', None):
            t = now - self._capture_start_time
        elif getattr(self, '_start_time', None):
            t = now - self._start_time
        else:
            t = now

        # frequency
        freq = None
        try:
            freq = dac.get('cur_freq') if isinstance(dac, dict) else None
            if freq is None:
                # fallback to top-level fields
                freq = data.get('cur_freq') or data.get('freq')
            if freq is not None:
                freq = float(freq)
        except Exception:
            freq = None

        # currents (may be absent; populated below from 'i' or derived from voltages)
        iu = iv = iw = None
        try:
            if isinstance(dac, dict):
                # try several common representations for 3-phase currents
                if 'i' in dac and isinstance(dac.get('i'), (list, tuple)) and len(dac.get('i')) >= 3:
                    iu, iv, iw = dac.get('i')[0], dac.get('i')[1], dac.get('i')[2]
                    src = "i(list)"
                elif all(k in dac for k in ('i_u', 'i_v', 'i_w')):
                    iu, iv, iw = dac.get('i_u'), dac.get('i_v'), dac.get('i_w')
                    src = "i_u/i_v/i_w"
                elif all(k in dac for k in ('iu', 'iv', 'iw')):
                    iu, iv, iw = dac.get('iu'), dac.get('iv'), dac.get('iw')
                    src = "iu/iv/iw"
                elif any(k in dac for k in ('i_a', 'ia')):
                    iu = dac.get('i_a') or dac.get('ia')
                    iv = dac.get('i_b') or dac.get('ib')
                    iw = dac.get('i_c') or dac.get('ic')
                    src = "i_a/ia"
                else:
                    iu = iv = iw = None
                    src = None
            else:
                iu = iv = iw = None
                src = None
        except Exception:
            iu = iv = iw = None
            src = None

        # voltages
        vu = vv = vw = None
        try:
            if isinstance(dac, dict):
                # try several common representations for 3-phase voltages
                if 'v' in dac and isinstance(dac.get('v'), (list, tuple)) and len(dac.get('v')) >= 3:
                    vu, vv, vw = dac.get('v')[0], dac.get('v')[1], dac.get('v')[2]
                    vsrc = "v(list)"
                elif 'vouts' in dac and isinstance(dac.get('vouts'), (list, tuple)) and len(dac.get('vouts')) >= 3:
                    vu, vv, vw = dac.get('vouts')[0], dac.get('vouts')[1], dac.get('vouts')[2]
                    vsrc = "vouts"
                elif all(k in dac for k in ('v_u', 'v_v', 'v_w')):
                    vu, vv, vw = dac.get('v_u'), dac.get('v_v'), dac.get('v_w')
                    vsrc = "v_u/v_v/v_w"
                elif all(k in dac for k in ('vu', 'vv', 'vw')):
                    vu, vv, vw = dac.get('vu'), dac.get('vv'), dac.get('vw')
                    vsrc = "vu/vv/vw"
                elif any(k in dac for k in ('v_a', 'va')):
                    vu = dac.get('v_a') or dac.get('va')
                    vv = dac.get('v_b') or dac.get('vb')
                    vw = dac.get('v_c') or dac.get('vc')
                    vsrc = "v_a/va"
                else:
                    vu = vv = vw = None
                    vsrc = None
            else:
                vu = vv = vw = None
                vsrc = None
        except Exception:
            vu = vv = vw = None
            vsrc = None

        # if currents/voltages not found inside 'dac', check top-level fields as fallback
        try:
            if iu is None and ('iu' in data or 'i_u' in data):
                iu = data.get('iu') or data.get('i_u')
            if iv is None and ('iv' in data or 'i_v' in data):
                iv = data.get('iv') or data.get('i_v')
            if iw is None and ('iw' in data or 'i_w' in data):
                iw = data.get('iw') or data.get('i_w')
            if vu is None and ('vu' in data or 'v_u' in data):
                vu = data.get('vu') or data.get('v_u')
            if vv is None and ('vv' in data or 'v_v' in data):
                vv = data.get('vv') or data.get('v_v')
            if vw is None and ('vw' in data or 'v_w' in data):
                vw = data.get('vw') or data.get('v_w')
        except Exception:
            pass

        try:
            # debug: log which sources were used
            self._log(f"on_status sources: i_src={src} v_src={vsrc} iu={iu is not None} vu={vu is not None}")
        except Exception:
            pass

        # If currents are not provided but voltages are available,
        # provide a simple derived estimate (V / R) to allow plotting during demos.
        # Use a conservative default impedance so the derived currents are small.
        try:
            if (iu is None or iv is None or iw is None) and (vu is not None or vv is not None or vw is not None):
                Z_DEFAULT = getattr(self, '_derived_impedance', 10.0)
                try:
                    if iu is None and vu is not None:
                        iu = float(vu) / float(Z_DEFAULT)
                    if iv is None and vv is not None:
                        iv = float(vv) / float(Z_DEFAULT)
                    if iw is None and vw is not None:
                        iw = float(vw) / float(Z_DEFAULT)
                except Exception:
                    pass
        except Exception:
            pass

        # append samples (use None-safe numeric coercion)
        def tofloat(x):
            try:
                return float(x)
            except Exception:
                return None
        # Only record samples when live-plotting is explicitly enabled.
        # This prevents RUN alone from causing recording/drawing.
        if not getattr(self, '_live_plot_enabled', False):
            return

        if len(self._tbuf) and t <= self._tbuf[-1]:
            # ensure strictly increasing time base
            t = self._tbuf[-1] + 0.001

        self._tbuf.append(t)
        self._y_freq.append(tofloat(freq) if freq is not None else (self._y_freq[-1] if self._y_freq else None))
        self._y_iu.append(tofloat(iu))
        self._y_iv.append(tofloat(iv))
        self._y_iw.append(tofloat(iw))
        self._y_vu.append(tofloat(vu))
        self._y_vv.append(tofloat(vv))
        self._y_vw.append(tofloat(vw))

        # enforce capacity
        cap = getattr(self, '_t_capacity', 400)
        if len(self._tbuf) > cap:
            drop = len(self._tbuf) - cap
            self._tbuf = self._tbuf[drop:]
            self._y_freq = self._y_freq[drop:]
            self._y_iu = self._y_iu[drop:]
            self._y_iv = self._y_iv[drop:]
            self._y_iw = self._y_iw[drop:]
            self._y_vu = self._y_vu[drop:]
            self._y_vv = self._y_vv[drop:]
            self._y_vw = self._y_vw[drop:]

        # debug log occasionally to help diagnose GUI update issues
        try:
            self._append_counter = getattr(self, '_append_counter', 0) + 1
            if self._append_counter % 20 == 0:
                try:
                    self._log(f"on_status appended samples={len(self._tbuf)} t={t:.3f}")
                except Exception:
                    pass
        except Exception:
            pass

        # update lines and redraw (skip redraw while capturing)
        try:
            if not getattr(self, '_capturing', False):
                # mark that a redraw is required; actual redraw handled by periodic updater
                self._need_redraw = True
        except Exception:
            pass

    def _capture_start_btn(self):
        """Start waveform capture: stop polling, clear buffers and request server capture (1ms resolution)."""
        try:
            self._log("_capture_start_btn pressed")
        except Exception:
            pass
        
        # Stop polling during capture to reduce network load
        self._stop_polling = True
        try:
            self._log("Polling stopped for capture")
        except Exception:
            pass
        
        try:
            # clear existing buffers
            self._tbuf = []
            self._y_freq = []
            self._y_iu = []
            self._y_iv = []
            self._y_iw = []
            self._y_vu = []
            self._y_vv = []
            self._y_vw = []
            # Do not trigger plot redraw during capture (we'll update after capture finishes)
            self._need_redraw = False
        except Exception:
            pass
        # mark capture start time to use as consistent time base
        self._capture_start_time = time.time()
        self._capturing = True
        self._capture_handle = None
        # ensure live plotting is disabled during capture (we'll plot after finish)
        try:
            self._live_plot_enabled = False
        except Exception:
            pass
        
        # Start server capture for high-resolution data (1ms intervals)
        def worker():
            try:
                if getattr(self, 'client', None):
                    try:
                        res = self.client.capture_start(max_duration_s=60.0)
                        # Server returns: {"ok": True, "data": {"capture_id": "...", ...}}
                        if isinstance(res, dict) and res.get('ok') and res.get('data'):
                            self._capture_handle = res['data'].get('capture_id')
                            self._log(f"Server capture started: {self._capture_handle}")
                        else:
                            self._log(f"Server capture_start response: {res}")
                    except Exception as e:
                        self._log(f"Server capture_start failed: {e}")
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _capture_finish_btn(self):
        """Finish waveform capture: stop server capture, plot data, save CSV, resume polling."""
        # Stop capturing and running locally
        self._capturing = False
        self._running = False
        try:
            self._capture_start_time = None
        except Exception:
            pass

        # Try to get high-resolution data from server capture (1ms interval)
        server_data = None
        try:
            if getattr(self, 'client', None):
                try:
                    # Stop server capture and get data
                    res = self.client.capture_stop(
                        capture_id=getattr(self, '_capture_handle', None) or '',
                        return_data=True,
                        save_csv=False
                    )
                    # dump raw response for debugging (helps determine if data arrived)
                    try:
                        import tempfile, json, os
                        dbg = {
                            'time': time.time(),
                            'capture_id': getattr(self, '_capture_handle', None),
                            'response': res
                        }
                        tmpdir = tempfile.gettempdir()
                        dbg_path = os.path.join(tmpdir, 'sc_capture_stop_debug.json')
                        with open(dbg_path, 'w', encoding='utf-8') as _fd:
                            json.dump(dbg, _fd, ensure_ascii=False, indent=2)
                        try:
                            self._log(f"Wrote capture_stop debug to {dbg_path}")
                        except Exception:
                            pass
                    except Exception:
                        pass

                    if isinstance(res, dict) and res.get('ok') and res.get('data'):
                        samples = res['data'].get('samples', [])
                        if samples and len(samples) > 10:  # Only use if we have meaningful data
                            server_data = samples
                            self._log(f"Got {len(samples)} samples from server (1ms resolution)")
                        else:
                            # log that response contained no/insufficient samples
                            self._log(f"capture_stop returned but no sufficient samples (count={len(samples) if isinstance(samples, list) else 'NA'})")
                except Exception as e:
                    self._log(f"Server capture_stop failed: {e}")
        except Exception:
            pass

        # Populate plot buffers with server data and trigger redraw
        if server_data:
            try:
                self._tbuf = []
                self._y_freq = []
                self._y_iu = []
                self._y_iv = []
                self._y_iw = []
                self._y_vu = []
                self._y_vv = []
                self._y_vw = []
                for row in server_data:
                    try:
                        # support both tuple/list rows and dict rows returned by the HIL
                        if isinstance(row, dict):
                            t = float(row.get('time_s', row.get('t', 0.0)))
                            freq = float(row.get('freq_hz', row.get('freq', 0.0)))
                            iu = float(row.get('iu', row.get('i_u', row.get('i', [None, None, None])[0] if isinstance(row.get('i'), (list, tuple)) else 0.0)))
                            iv = float(row.get('iv', row.get('i_v', row.get('i', [None, None, None])[1] if isinstance(row.get('i'), (list, tuple)) else 0.0)))
                            iw = float(row.get('iw', row.get('i_w', row.get('i', [None, None, None])[2] if isinstance(row.get('i'), (list, tuple)) else 0.0)))
                            # voltage PWM fields sometimes named vu_pwm/vv_pwm/vw_pwm or vu/vv/vw
                            vu = float(row.get('vu_pwm', row.get('vu', row.get('v', [None, None, None])[0] if isinstance(row.get('v'), (list, tuple)) else 0.0)))
                            vv = float(row.get('vv_pwm', row.get('vv', row.get('v', [None, None, None])[1] if isinstance(row.get('v'), (list, tuple)) else 0.0)))
                            vw = float(row.get('vw_pwm', row.get('vw', row.get('v', [None, None, None])[2] if isinstance(row.get('v'), (list, tuple)) else 0.0)))
                        else:
                            first8 = list(row)[:8]
                            # pad if necessary
                            while len(first8) < 8:
                                first8.append(0.0)
                            t = float(first8[0])
                            freq = float(first8[1])
                            iu = float(first8[2])
                            iv = float(first8[3])
                            iw = float(first8[4])
                            vu = float(first8[5])
                            vv = float(first8[6])
                            vw = float(first8[7])
                        self._tbuf.append(t)
                        self._y_freq.append(freq)
                        self._y_iu.append(iu)
                        self._y_iv.append(iv)
                        self._y_iw.append(iw)
                        self._y_vu.append(vu)
                        self._y_vv.append(vv)
                        self._y_vw.append(vw)
                    except Exception:
                        # skip malformed rows but continue
                        continue
                self._need_redraw = True
                # enable a one-shot live plotting session so the captured data
                # is drawn once, then disable live plotting to avoid appending
                # subsequent status updates to the captured buffers.
                try:
                    self._live_plot_enabled = True
                    self._one_shot_plot = True
                except Exception:
                    pass
                self._log(f"Plot buffers populated with {len(self._tbuf)} samples")
            except Exception as e:
                self._log(f"Failed to populate plot buffers: {e}")

        # Ask user where to save CSV
        try:
            path = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV files', '*.csv'), ('All files', '*.*')])
            if not path:
                # Even if user cancels, resume polling
                self._start_polling()
                self._log("Polling resumed")
                return
        except Exception:
            self._start_polling()
            return

        # Write CSV - prefer server data (high resolution) over GUI data (low resolution)
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write('time_s,freq,iu,iv,iw,vu,vv,vw\n')
                
                if server_data:
                    # Use high-resolution server data (1ms intervals)
                    saved = 0
                    for row in server_data:
                        try:
                            # support dict rows (from HIL) and sequence rows
                            if isinstance(row, dict):
                                t = row.get('time_s', row.get('t', ''))
                                freq = row.get('freq_hz', row.get('freq', ''))
                                iu = row.get('iu', row.get('i_u', ''))
                                iv = row.get('iv', row.get('i_v', ''))
                                iw = row.get('iw', row.get('i_w', ''))
                                vu = row.get('vu_pwm', row.get('vu', ''))
                                vv = row.get('vv_pwm', row.get('vv', ''))
                                vw = row.get('vw_pwm', row.get('vw', ''))
                                vals = [t, freq, iu, iv, iw, vu, vv, vw]
                            else:
                                # treat as sequence-like
                                if not row or not hasattr(row, '__getitem__'):
                                    continue
                                first8 = list(row)[:8]
                                while len(first8) < 8:
                                    first8.append('')
                                vals = first8
                            out_vals = []
                            for v in vals:
                                if isinstance(v, (int, float)):
                                    out_vals.append(f"{v:.6f}")
                                else:
                                    try:
                                        out_vals.append(f"{float(v):.6f}")
                                    except Exception:
                                        out_vals.append(str(v))
                            f.write(','.join(out_vals) + '\n')
                            saved += 1
                        except Exception as e:
                            try:
                                self._log(f"Skipping invalid server row during CSV save: {e}")
                            except Exception:
                                pass
                    self._log(f"CSV saved with {saved} high-resolution samples (requested {len(server_data)})")
                    if saved == 0:
                        try:
                            messagebox.showwarning('No data', 'No valid server samples were available to save')
                        except Exception:
                            pass
                else:
                    # Fallback to GUI data (lower resolution)
                    n = min(len(self._tbuf), len(self._y_freq)) if hasattr(self, '_tbuf') and hasattr(self, '_y_freq') else 0
                    for i in range(n):
                        t = self._tbuf[i]
                        freq = self._y_freq[i] if i < len(self._y_freq) else ''
                        iu = self._y_iu[i] if i < len(self._y_iu) else ''
                        iv = self._y_iv[i] if i < len(self._y_iv) else ''
                        iw = self._y_iw[i] if i < len(self._y_iw) else ''
                        vu = self._y_vu[i] if i < len(self._y_vu) else ''
                        vv = self._y_vv[i] if i < len(self._y_vv) else ''
                        vw = self._y_vw[i] if i < len(self._y_vw) else ''
                        def fmt(v):
                            try:
                                return f"{float(v):.6f}"
                            except Exception:
                                return ''
                        f.write(','.join([fmt(t), fmt(freq), fmt(iu), fmt(iv), fmt(iw), fmt(vu), fmt(vv), fmt(vw)]) + '\n')
                    self._log(f"CSV saved with {n} GUI samples (fallback)")
            
            try:
                messagebox.showinfo('Saved', f'CSV saved to {path}')
            except Exception:
                pass
        except Exception as e:
            try:
                messagebox.showerror('Error', f'Failed to save CSV: {e}')
            except Exception:
                pass
        
        # Resume polling after capture is complete
        try:
            self._start_polling()
            self._log("Polling resumed")
        except Exception:
            pass

    def _log(self, text: str):
        ts = time.strftime("[%Y-%m-%d %H:%M:%S]")
        self.log_text.insert("end", f"{ts} {text}\n")
        self.log_text.see("end")

    def _start(self):
        if self._running:
            self._log("Already running")
            return
        try:
            hf = float(self.highest_freq_var.get())
            raw_cmd = float(self.command_freq_var.get())
            # use separate accel_time for ramp-up and decel_time for ramp-down
            dt = float(self.accel_time_var.get())
        except Exception:
            messagebox.showerror("Invalid", "Frequency/time parameters must be numbers")
            return
        hf = max(0.0, min(590.0, hf))
        mag = max(0.0, min(590.0, abs(raw_cmd)))
        voltage_class = (self.voltage_class.get() or "200V").strip()
        if voltage_class not in ("200V", "400V"):
            voltage_class = "200V"
        if getattr(self, 'direction_var', None) and self.direction_var.get() == "REV":
            cmd = -mag
        else:
            cmd = mag
        dt = max(0.0, dt)

        # Parse waveform mode and validate fixed values before marking as running
        _wf_mode = getattr(self, '_waveform_mode_var', None)
        _wf_mode_val = _wf_mode.get() if _wf_mode else "auto"
        _fixed_vals: dict = {}
        if _wf_mode_val == "fixed":
            try:
                _fixed_vals = {
                    "iu": max(0.0, min(3.3, float(self.fixed_iu_var.get()))),
                    "iv": max(0.0, min(3.3, float(self.fixed_iv_var.get()))),
                    "iw": max(0.0, min(3.3, float(self.fixed_iw_var.get()))),
                    "vu": max(0.0, min(3.3, float(self.fixed_vu_var.get()))),
                    "vv": max(0.0, min(3.3, float(self.fixed_vv_var.get()))),
                    "vw": max(0.0, min(3.3, float(self.fixed_vw_var.get()))),
                }
            except Exception:
                messagebox.showerror("Invalid", "Iu/Iv/Iw/Vu/Vv/Vw の値は 0-3.3 の数値を入力してください")
                return

        self._running = True
        self._paused = False
        self._start_time = time.time()
        self.status_label.config(text="running")
        self._log(f"Run requested dir={getattr(self, 'direction_var', tk.StringVar(value='FWD')).get()} cmd={cmd} mode={_wf_mode_val}")

        try:
            # Start run with accel params and voltage class
            def _do_run():
                try:
                    # Set waveform mode on server before starting run
                    _wf_payload: dict = {"mode": _wf_mode_val}
                    if _wf_mode_val == "fixed" and _fixed_vals:
                        _wf_payload.update(_fixed_vals)
                    try:
                        self.client._post("/run/waveform_mode", _wf_payload)
                    except Exception:
                        pass  # Non-fatal: do not block run if mode endpoint unavailable
                    # Start run with target frequency, acceleration parameters and voltage class
                    return self.client._post("/run/start", {
                        "target_freq": abs(cmd),
                        "highest_freq": hf,
                        "accel_time": dt,
                        "voltage_class": voltage_class,
                    })
                except Exception as e:
                    return {"error": str(e)}

            def _on_run_done(res):
                try:
                    if isinstance(res, dict) and res.get("ok"):
                        self._run_id = res.get("data", {}).get("run_state", "running")
                        self._log(f"Run started: {res}")
                    elif isinstance(res, dict) and res.get("error"):
                        self._log(f"Run start error: {res.get('error')}")
                    else:
                        self._log(f"Run started (server response): {res}")
                except Exception:
                    pass

            try:
                self._run_in_bg(_do_run, on_done=_on_run_done)
            except Exception:
                # best-effort fallback
                try:
                    res = self.client._post("/run/start", {"target_freq": abs(cmd), "voltage_class": voltage_class})
                    self._log(f"Run started: {res}")
                except Exception as e:
                    self._log(f"Run start failed: {e}")
        except Exception as e:
            self._log(f"Start failed: {e}")

        if hf <= 0.0:
            t_target = 0.0
        else:
            t_target = dt * (abs(cmd) / hf)
        try:
            start_val = float(self.output_freq_var.get())
        except Exception:
            start_val = 0.0
        self._ramp_start_value = start_val
        self._ramp_target = cmd
        self._ramp_ttarget = t_target
        self._ramp_start = time.time()
        # Note: do NOT reset capture buffers here — capture is independent of RUN/STOP
        self._simulate_step()

    def _stop(self):
        # Always allow STOP to send command to server, even if local _running is False
        was_running = self._running
        try:
            cur = float(self.output_freq_var.get())
        except Exception:
            cur = (self._y_freq[-1] if hasattr(self, "_y_freq") and self._y_freq else 0.0)
        try:
            hf = float(self.highest_freq_var.get())
        except Exception:
            hf = 60.0
        try:
            dt = float(self.decel_time_var.get())
        except Exception:
            dt = 10.0
        hf = max(0.0, hf)
        dt = max(0.0, dt)
        if hf <= 0.0:
            t_target = 0.0
        else:
            t_target = dt * (abs(cur) / hf)
        self._ramp_start_value = cur
        self._ramp_target = 0.0
        self._ramp_ttarget = t_target
        self._ramp_start = time.time()
        self.status_label.config(text="stopping")
        self._log("Stop requested")
        try:
            # Always send stop request to server (no need for run_id)
            def _do_stop():
                try:
                    return self.client._post("/run/stop", {})
                except Exception as e:
                    return {"error": str(e)}

            def _on_stop_done(res):
                if isinstance(res, dict) and res.get("ok"):
                    self._log(f"Stop confirmed: {res}")
                elif isinstance(res, dict) and res.get("error"):
                    self._log(f"Stop error: {res.get('error')}")

            try:
                self._run_in_bg(_do_stop, on_done=_on_stop_done)
            except Exception:
                try:
                    self.client._post("/run/stop", {})
                except Exception:
                    pass
        except Exception:
            pass

    def _simulate_step(self):
        if not self._running:
            return
        # ramp_elapsed: time since the current ramp (start/stop) began — used for fraction calculation
        ramp_elapsed = time.time() - (self._ramp_start or time.time())
        if self._ramp_ttarget <= 0.0:
            frac = 1.0
        else:
            frac = min(1.0, ramp_elapsed / self._ramp_ttarget)
        start = float(getattr(self, "_ramp_start_value", 0.0))
        out = start + (self._ramp_target - start) * frac
        
        # Update output frequency display label only
        # Note: Plot buffer updates are handled by on_status from server polling
        self.output_freq_var.set(f"{out:.2f}")
        self._log(f"output_freq ramp_elapsed={ramp_elapsed:.2f} -> {out:.2f}")
        
        if frac < 1.0:
            self.after(200, self._simulate_step)
        else:
            if abs(self._ramp_target) < 1e-6:
                self._running = False
                self.status_label.config(text="stopped")
                self._log("Stopped")
                return
            else:
                self.after(500, self._simulate_step)

    def _export_csv(self):
        if not hasattr(self, "_tbuf") or not self._tbuf:
            messagebox.showinfo("No data", "No samples to export")
            return
        outdir = os.path.join("reports", "system")
        os.makedirs(outdir, exist_ok=True)
        path = os.path.join(outdir, f"profile-{int(time.time())}-data.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("time,value\n")
            for x, y in zip(self._tbuf, self._y_freq):
                try:
                    f.write(f"{x:.6f},{y:.6f}\n")
                except Exception:
                    f.write(f"{x:.6f},\n")
        messagebox.showinfo("Saved", f"CSV saved to {path}")
        self._log(f"Exported CSV to {path}")

    def _plot_updater(self):
        """Periodic updater runs on main thread to perform actual plot redraws when needed."""
        try:
            try:
                self._log(f"_plot_updater called need_redraw={getattr(self, '_need_redraw', False)} samples={len(getattr(self, '_tbuf', []))}")
            except Exception:
                pass
            if getattr(self, '_need_redraw', False) and HAS_MATPLOTLIB:
                try:
                    # update lines — pad shorter buffers with NaN so set_data length matches
                    n = len(self._tbuf)
                    def _pad(buf):
                        if not isinstance(buf, list):
                            return [float('nan')] * n
                        if len(buf) < n:
                            return buf + [float('nan')] * (n - len(buf))
                        return buf

                    self._freq_line.set_data(self._tbuf, _pad(self._y_freq))
                    self._iu_line.set_data(self._tbuf, _pad(self._y_iu))
                    self._iv_line.set_data(self._tbuf, _pad(self._y_iv))
                    self._iw_line.set_data(self._tbuf, _pad(self._y_iw))
                    self._vu_line.set_data(self._tbuf, _pad(self._y_vu))
                    self._vv_line.set_data(self._tbuf, _pad(self._y_vv))
                    self._vw_line.set_data(self._tbuf, _pad(self._y_vw))
                    for ax in (self.ax_freq, self.ax_i, self.ax_v):
                        ax.relim(); ax.autoscale_view()
                    self.canvas.draw_idle()
                    try:
                        self._log(f"plot_redraw samples={len(self._tbuf)}")
                    except Exception:
                        pass
                except Exception:
                    try:
                        import traceback
                        self._log("_plot_updater inner exception:\n" + traceback.format_exc())
                    except Exception:
                        pass
                finally:
                    self._need_redraw = False
                    try:
                        if getattr(self, '_one_shot_plot', False):
                            # after one-shot redraw, disable live plotting
                            try:
                                self._live_plot_enabled = False
                            except Exception:
                                pass
                            try:
                                self._one_shot_plot = False
                            except Exception:
                                pass
                            try:
                                self._log("One-shot plot complete: live plotting disabled")
                            except Exception:
                                pass
                    except Exception:
                        pass
        except Exception:
            pass
        try:
            self.after(200, self._plot_updater)
        except Exception:
            pass

    def _run_script(self):
        txt = self.script_text.get("1.0", "end").strip()
        if not txt:
            return
        self._log("Script executed (simulated):\n" + txt.replace("\n", "\\n"))


class MFTabApp(tk.Tk):
    def __init__(self, host: str = "127.0.0.1", port: int = 8000):
        super().__init__()
        self.title("MF Tab")
        self.geometry("820x420")

        base_url = f"http://{host}:{port}/api/v1"
        ws_url = f"ws://{host}:{port}/ws/v1"

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True)

        # Place POWER tab first and select it by default
        power_tab = ttk.Frame(nb)
        nb.add(power_tab, text="POWER")
        self._power_frame = PowerFrame(power_tab, base_url=base_url)
        self._power_frame.pack(fill="both", expand=True)

        mem_tab = ttk.Frame(nb)
        nb.add(mem_tab, text="MEMOBUS通信")
        mem_frame = MemobusFrame(mem_tab, base_url=base_url)
        mem_frame.pack(fill="both", expand=True)

        run_tab = ttk.Frame(nb)
        nb.add(run_tab, text="Run")
        self._run_frame = TestFrame(run_tab, base_url=base_url)
        self._run_frame.pack(fill="both", expand=True)

        # Script tab: simple editor to load/display script/markdown files
        script_tab = ttk.Frame(nb)
        nb.add(script_tab, text="Script")
        # MEMOBUS 設定（Scriptタブ上にも配置）
        script_mem_ctrl = ttk.Frame(script_tab)
        script_mem_ctrl.pack(fill="x", pady=(4,0))

        def _get_mem_value(attr, default=None):
            try:
                return getattr(mem_frame, attr)
            except Exception:
                return default

        # Baud
        ttk.Label(script_mem_ctrl, text="ボーレート:").grid(row=0, column=0, sticky="w")
        try:
            baud_values = mem_frame.BAUDS
        except Exception:
            baud_values = MemobusFrame.BAUDS
        script_baud_var = tk.StringVar(value=(getattr(mem_frame, 'baud_cb', None).get() if getattr(mem_frame, 'baud_cb', None) else baud_values[4]))
        script_baud_cb = ttk.Combobox(script_mem_ctrl, values=baud_values, textvariable=script_baud_var, width=6)
        script_baud_cb.grid(row=0, column=1, sticky="w", padx=4)

        # Slave
        ttk.Label(script_mem_ctrl, text="スレーブ:").grid(row=0, column=2, sticky="w", padx=(12,0))
        script_slave_var = tk.StringVar(value=(getattr(mem_frame, '_slave_var', tk.StringVar(value='F')).get() if getattr(mem_frame, '_slave_var', None) else 'F'))
        script_slave_entry = ttk.Entry(script_mem_ctrl, textvariable=script_slave_var, width=6)
        script_slave_entry.grid(row=0, column=3, sticky="w", padx=(4,0))

        # Data length (label)
        ttk.Label(script_mem_ctrl, text="データ長:").grid(row=0, column=4, sticky="w", padx=(12,0))
        ttk.Label(script_mem_ctrl, text="8 bit").grid(row=0, column=5, sticky="w")

        # Parity
        ttk.Label(script_mem_ctrl, text="パリティ:").grid(row=0, column=6, sticky="w", padx=(12,0))
        script_parity_var = tk.StringVar(value=(getattr(mem_frame, 'parity_cb', None).get() if getattr(mem_frame, 'parity_cb', None) else 'None'))
        script_parity_cb = ttk.Combobox(script_mem_ctrl, values=["None", "Even", "Odd"], textvariable=script_parity_var, width=6)
        script_parity_cb.grid(row=0, column=7, sticky="w")

        # Stop bits
        ttk.Label(script_mem_ctrl, text="ストップビット:").grid(row=0, column=8, sticky="w", padx=(12,0))
        ttk.Label(script_mem_ctrl, text="1").grid(row=0, column=9, sticky="w")

        # Display format
        ttk.Label(script_mem_ctrl, text="表示:").grid(row=0, column=10, sticky="w", padx=(12,0))
        script_display_var = tk.StringVar(value=(getattr(mem_frame, '_display_format_var', tk.StringVar(value='Dec')).get() if getattr(mem_frame, '_display_format_var', None) else 'Dec'))
        script_display_cb = ttk.Combobox(script_mem_ctrl, values=["Dec", "Hex", "Bin"], textvariable=script_display_var, width=6)
        script_display_cb.grid(row=0, column=11, sticky="w")

        # Selected port summary + connect/disconnect + refresh
        script_selected_ports_var = tk.StringVar(value="")
        ttk.Label(script_mem_ctrl, textvariable=script_selected_ports_var).grid(row=1, column=0, columnspan=8, sticky="w", padx=(4,0), pady=(6,0))

        def _refresh_script_ports():
            try:
                if getattr(mem_frame, '_populate_com_tabs', None):
                    mem_frame._populate_com_tabs()
                # build a comma-separated list of detected devices
                names = []
                try:
                    for k, v in getattr(mem_frame, '_com_tab_device_map', {}).items():
                        if v:
                            names.append(v)
                except Exception:
                    pass
                script_selected_ports_var.set('Ports: ' + (', '.join(names) if names else '-'))
            except Exception:
                script_selected_ports_var.set('Ports: -')

        def _apply_script_settings():
            try:
                if getattr(mem_frame, 'baud_cb', None):
                    try:
                        mem_frame.baud_cb.set(script_baud_var.get())
                    except Exception:
                        pass
                if getattr(mem_frame, '_slave_var', None):
                    try:
                        mem_frame._slave_var.set(script_slave_var.get())
                    except Exception:
                        pass
                if getattr(mem_frame, 'parity_cb', None):
                    try:
                        mem_frame.parity_cb.set(script_parity_var.get())
                    except Exception:
                        pass
                if getattr(mem_frame, '_display_format_var', None):
                    try:
                        mem_frame._display_format_var.set(script_display_var.get())
                    except Exception:
                        pass
            except Exception:
                pass

        def _toggle_script_connect():
            try:
                if getattr(mem_frame, '_connected', False):
                    if getattr(mem_frame, '_do_disconnect', None):
                        mem_frame._do_disconnect()
                else:
                    if getattr(mem_frame, '_do_connect', None):
                        mem_frame._do_connect()
            except Exception:
                pass
            finally:
                # update status text
                try:
                    script_conn_status_var.set(getattr(mem_frame, '_conn_status_var', tk.StringVar(value='Disconnected')).get())
                except Exception:
                    script_conn_status_var.set('Disconnected')

        ttk.Button(script_mem_ctrl, text="適用", width=8, command=_apply_script_settings).grid(row=1, column=9, padx=6, pady=(6,0))
        script_conn_status_var = tk.StringVar(value=(getattr(mem_frame, '_conn_status_var', tk.StringVar(value='Disconnected')).get() if getattr(mem_frame, '_conn_status_var', None) else 'Disconnected'))
        ttk.Button(script_mem_ctrl, text="接続/切断", width=10, command=_toggle_script_connect).grid(row=1, column=10, padx=(6,2), pady=(6,0))
        ttk.Button(script_mem_ctrl, text="更新", width=8, command=_refresh_script_ports).grid(row=1, column=11, padx=(6,2), pady=(6,0))

        # initialize ports display
        try:
            _refresh_script_ports()
        except Exception:
            pass

        # function/template buttons placed above the editor
        script_funcs = ttk.Frame(script_tab)
        script_funcs.pack(fill="x", pady=(4,0))
        script_text = tk.Text(script_tab)
        script_text.pack(fill="both", expand=True)
        script_btns = ttk.Frame(script_tab)
        script_btns.pack(fill="x")

        def _default_script_report_dir() -> str:
            try:
                base_dir = _Path(__file__).resolve().parents[2]
                return str(base_dir.joinpath("reports", "fct"))
            except Exception:
                return str(_Path(os.path.join(os.getcwd(), "reports", "fct")))

        _script_settings_path = _Path.home().joinpath(".smartchecker_script_settings.json")

        def _load_script_settings() -> dict:
            try:
                if _script_settings_path.exists():
                    txt = _script_settings_path.read_text(encoding="utf-8")
                    d = json.loads(txt)
                    if isinstance(d, dict):
                        return d
            except Exception:
                pass
            return {}

        def _save_script_settings(d: dict):
            try:
                _script_settings_path.parent.mkdir(parents=True, exist_ok=True)
                _script_settings_path.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass

        _loaded_script_settings = _load_script_settings()
        _initial_report_dir = str(_loaded_script_settings.get("script_report_dir") or _default_script_report_dir())
        script_report_dir_var = tk.StringVar(value=_initial_report_dir)

        def _persist_script_report_dir(path_text: str = None):
            try:
                p = path_text if path_text is not None else script_report_dir_var.get()
                p = (p or "").strip()
                if not p:
                    p = _default_script_report_dir()
                d = _load_script_settings()
                d["script_report_dir"] = p
                _save_script_settings(d)
            except Exception:
                pass

        def _browse_script_report_dir():
            try:
                init_dir = (script_report_dir_var.get() or "").strip() or _default_script_report_dir()
                picked = filedialog.askdirectory(initialdir=init_dir, title="Scriptレポート保存先を選択")
                if picked:
                    script_report_dir_var.set(picked)
                    _persist_script_report_dir(picked)
            except Exception:
                pass

        def _use_default_script_report_dir():
            p = _default_script_report_dir()
            script_report_dir_var.set(p)
            _persist_script_report_dir(p)

        def _insert_command_template(tpl: str):
            try:
                # insert at current cursor position; if cursor is mid-line, ensure template starts on a new line
                idx = script_text.index('insert')
                # if not at buffer start, check previous char
                try:
                    prev_idx = f"{idx} -1c"
                    prev_char = script_text.get(prev_idx)
                except Exception:
                    prev_char = ''
                # If previous char is not newline and we're not at line start, prepend a newline
                if prev_char and prev_char != '\n':
                    script_text.insert(idx, '\n')
                    # move insertion point after the newline
                    idx = script_text.index(f"{idx} +1c")
                script_text.insert(idx, tpl)
                script_text.see(idx)
            except Exception:
                pass

        # command-specific template buttons (insert on click)
        btn_cfg = [
            ("REGRD(2byte)", "# REGRD(2byte) -> RAR(address, avg, min, max)\nRAR(0x102, 1, 0, 8)\n"),
            ("REGRD(4byte)", "# REGRD(4byte) -> MAR(address, avg, min, max)\nMAR(0x102, 1, 0, 8)\n"),
            ("REGWT(2byte)", "# REGWT(2byte) -> RAW(address, value)\nRAW(0x200, 0x1F)\n"),
            ("REGWT(4byte)", "# REGWT(4byte) -> MAW(address, value)\nMAW(0x200, 0x1F)\n"),
            ("AORD", "# AORD (analog read) -> placeholder, use host-specific API\n# AORD(ao_index, avg, min, max)\n"),
            ("AIWT", "# AIWT (analog write) -> placeholder, use host-specific API\n# AIWT(ao_index, value)\n"),
            ("MFDIRD", "# MFDIRD -> IOI(port, expected)\nIOI(3, 1)\n"),
            ("MFDIWT", "# MFDIWT -> IOO(port, value)\nIOO(2, 1)\n"),
            ("MFDO_READ", "# MFDO_READ -> MFDO(X, Y)\n# X=1 -> P1-PC, X=2 -> P2-PC\n# Y=0 -> expect OFF, Y=1 -> expect ON\nMFDO(1, 1)\n"),
            ("Power", "# Power -> CPS(state)\nCPS(1)\n"),
            ("Wait", "# Wait -> CWT(milliseconds)\nCWT(500)\n"),
        ]
        # Ensure each button is wide enough to show its full label
        try:
            max_lbl_len = max(len(lbl) for (lbl, _) in btn_cfg)
        except Exception:
            max_lbl_len = 6
        for (lbl, tpl) in btn_cfg:
            try:
                ttk.Button(script_funcs, text=lbl, width=max_lbl_len, command=lambda t=tpl: _insert_command_template(t)).pack(side="left", padx=2)
            except Exception:
                pass

        # Show POWER tab on startup
        try:
            nb.select(power_tab)
        except Exception:
            pass

        # "Load RequiremetDoc" button and loader removed per user request.
        ttk.Button(script_btns, text="Clear", command=lambda: script_text.delete("1.0", "end")).pack(side="left", padx=4)
        ttk.Button(script_btns, text="Download & Run", command=lambda: _download_and_run(script_text)).pack(side="left", padx=6)
        # Note: generic "Insert Template" button removed per user request.

        script_report_ctrl = ttk.Frame(script_tab)
        script_report_ctrl.pack(fill="x", pady=(4,0))
        ttk.Label(script_report_ctrl, text="レポート保存先:").pack(side="left")
        script_report_entry = ttk.Entry(script_report_ctrl, textvariable=script_report_dir_var)
        script_report_entry.pack(side="left", fill="x", expand=True, padx=(6,4))
        script_report_entry.bind("<FocusOut>", lambda e: _persist_script_report_dir())
        ttk.Button(script_report_ctrl, text="参照", width=8, command=_browse_script_report_dir).pack(side="left", padx=(2,2))
        ttk.Button(script_report_ctrl, text="既定", width=8, command=_use_default_script_report_dir).pack(side="left", padx=(2,0))

        status_bar = ttk.Frame(script_tab)
        status_bar.pack(fill="x")
        self._script_status = ttk.Label(status_bar, text="idle")
        self._script_status.pack(side="left")

        def _append_log(text: str):
            try:
                self.log_text.insert("end", text + "\n")
                self.log_text.see("end")
            except Exception:
                pass

        def _save_report(md_lines: list):
            try:
                selected = (script_report_dir_var.get() or "").strip()
                if not selected:
                    selected = _default_script_report_dir()
                outdir = _Path(selected)
            except Exception:
                # Fallback to current working directory
                outdir = _Path(os.path.join(os.getcwd(), "reports", "fct"))
            try:
                outdir.mkdir(parents=True, exist_ok=True)
                _persist_script_report_dir(str(outdir))
                path = outdir.joinpath(f"fct_results-{int(time.time())}.md")
                path.write_text("\n".join(md_lines), encoding="utf-8")
                return str(path)
            except Exception as e:
                # propagate exception to caller which will log/display it
                raise

        def _show_report(path: str):
            try:
                txt = Path(path).read_text(encoding="utf-8")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to open report: {e}")
                return
            w = tk.Toplevel(self)
            w.title(f"FCT Report — {os.path.basename(path)}")
            t = tk.Text(w)
            t.pack(fill="both", expand=True)
            t.insert("1.0", txt)

        def _parse_command(line: str):
            line = line.strip()
            if not line or line.startswith("#"):
                return None
            import re
            # Match COMMAND(args) or COMMAND(args)SUFFIX (e.g., MFDO(1, 1)0)
            m = re.match(r"^(\w+)\s*\((.*)\)\s*\d*\s*$", line)
            if not m:
                return ("RAWLINE", line)
            name = m.group(1).upper()
            args = [a.strip() for a in m.group(2).split(",")] if m.group(2).strip() else []
            return (name, args)

        def _parse_int_allow_hex_local(s: str) -> int:
            """Parse integer allowing hex formats: '0x1F', '1Fh' or bare hex digits.

            Mirrors behavior of MemobusFrame._parse_int_allow_hex but local to this scope.
            """
            if s is None:
                raise ValueError('empty')
            t = str(s).strip()
            if not t:
                raise ValueError('empty')
            import re
            # 0x prefix
            if t.lower().startswith('0x'):
                return int(t, 16)
            # trailing h/H (e.g., '1Fh')
            if t.lower().endswith('h'):
                return int(t[:-1], 16)
            # If the string contains hex letters A-F, treat as hex
            if re.fullmatch(r"[0-9A-Fa-f]+", t) and re.search(r"[A-Fa-f]", t):
                return int(t, 16)
            # otherwise let Python infer (supports 0-prefixed, decimal)
            return int(t, 0)

        def _parse_int_BIN(s: str) -> int:
            """Parse binary integer. Accepts '0b101', '101', or '101b'."""
            if s is None:
                raise ValueError('empty')
            t = str(s).strip()
            if not t:
                raise ValueError('empty')
            # allow optional 0b prefix or trailing 'b'
            if t.lower().startswith('0b'):
                t2 = t[2:]
            elif t.lower().endswith('b'):
                t2 = t[:-1]
            else:
                t2 = t
            if not re.fullmatch(r"[01]+", t2):
                raise ValueError(f"invalid binary integer: {s}")
            return int(t2, 2)

        def _parse_int_DEC(s: str) -> int:
            """Parse decimal integer. Strict decimal (no hex/bin inference)."""
            if s is None:
                raise ValueError('empty')
            t = str(s).strip()
            if not t:
                raise ValueError('empty')
            # disallow hex suffixes/prefixes here
            if t.lower().startswith('0x') or t.lower().endswith('h') or re.search(r"[A-Fa-f]", t):
                raise ValueError(f"not a decimal integer: {s}")
            return int(t, 10)

        def _parse_int_HEX(s: str) -> int:
            """Parse hexadecimal integer. Accepts '0x1F', '1Fh', or bare hex digits."""
            if s is None:
                raise ValueError('empty')
            t = str(s).strip()
            if not t:
                raise ValueError('empty')
            if t.lower().startswith('0x'):
                return int(t, 16)
            if t.lower().endswith('h'):
                return int(t[:-1], 16)
            if re.fullmatch(r"[0-9A-Fa-f]+", t):
                return int(t, 16)
            raise ValueError(f"invalid hex integer: {s}")

        def _parse_data_value_auto(s: str) -> int:
            """Auto-detect format and parse using BIN/DEC/HEX parsers.

            Detection rules:
            - startswith '0b' or trailing 'b' or only 0/1 -> BIN
            - startswith '0x' or trailing 'h' or contains A-F -> HEX
            - otherwise DEC
            """
            if s is None:
                raise ValueError('empty')
            t = str(s).strip()
            if not t:
                raise ValueError('empty')
            low = t.lower()
            if low.startswith('0b') or low.endswith('b') or re.fullmatch(r"[01]+", t):
                return _parse_int_BIN(t)
            if low.startswith('0x') or low.endswith('h') or re.search(r"[A-Fa-f]", t):
                return _parse_int_HEX(t)
            return _parse_int_DEC(t)

        def _download_and_run(text_widget: tk.Text):
            script = text_widget.get("1.0", "end").strip()
            if not script:
                messagebox.showinfo("No script", "スクリプトが空です。")
                return
            # Validate script for required arguments before running
            def _validate_script(s: str):
                # Minimum required args for known commands
                min_args = {
                    'RAR': 1, 'MAR': 1,
                    'RAW': 2, 'MAW': 2,
                    'IOI': 2, 'IOO': 2,
                    'CPS': 1, 'CWT': 1
                }
                lines = s.splitlines()
                for i, line in enumerate(lines, start=1):
                    cmd = _parse_command(line)
                    if cmd is None:
                        continue
                    name, args = cmd
                    if name in min_args:
                        req = min_args[name]
                        if len(args) < req:
                            # build user-friendly arg index message
                            if req == 1:
                                msg = f"{name} の第1引数が指定されていません。{name}の第1引数を設定してください。"
                            else:
                                msg = f"{name} の第{req}引数が指定されていません。{name}の第{req}引数に値を設定してください。"
                            return (False, f"Line {i}: {line}", msg)
                return (True, None, None)

            ok, loc, emsg = _validate_script(script)
            if not ok:
                try:
                    messagebox.showerror("スクリプトエラー", emsg)
                except Exception:
                    pass
                return

            thr = threading.Thread(target=_run_script_on_rpi, args=(script, _append_log, _save_report, _show_report), daemon=True)
            thr.start()

        def _run_script_on_rpi(script: str, append_log, save_report, show_report):
            try:
                self.after(0, lambda: self._script_status.config(text="starting"))
            except Exception:
                pass
            md_lines = ["# FCT Run Report", f"Start: {time.strftime('%Y-%m-%d %H:%M:%S')}", ""]
            overall_pass = True
            # Prefer local PC-side MEMOBUS (same path as Memobus tab) when available.
            # Use MemobusFrame instance `mem_frame` (closure) if it's connected; otherwise fall back to server-side execution.
            use_memobus_local = False
            try:
                use_memobus_local = (mem_frame is not None and getattr(mem_frame, '_connected', False))
            except Exception:
                use_memobus_local = False

            client = SmartCheckerClient(base_url=base_url, ws_url=ws_url)

            # Local cache of DI byte to preserve state across IOO calls within a script run
            def _read_di_state():
                try:
                    di_resp = client.get_di()
                    if isinstance(di_resp, dict) and 'data' in di_resp and isinstance(di_resp['data'], dict) and 'di_byte' in di_resp['data']:
                        return int(di_resp['data']['di_byte'])
                    if isinstance(di_resp, dict) and 'di_byte' in di_resp:
                        return int(di_resp.get('di_byte') or 0)
                    # fallback: if response is numeric
                    if isinstance(di_resp, int):
                        return int(di_resp)
                except Exception:
                    pass
                return 0

            local_di_state = _read_di_state() & 0x0F

            def _sync_mem_read(addr, unit_id=None, quantity=1, function_code=0x03, fmt='uint16'):
                # perform mem_frame._call_read and wait for its on_done via event
                if not use_memobus_local:
                    return None
                ev = threading.Event()
                res_container = {}

                def _on_done(res):
                    res_container['res'] = res
                    ev.set()

                try:
                    mem_frame._call_read(addr, _on_done)
                except Exception:
                    return None
                # wait for GUI thread to invoke callback
                ev.wait(timeout=2.0)
                return res_container.get('res')

            def _sync_mem_write(addr, value_or_list):
                if not use_memobus_local:
                    return None
                ev = threading.Event()
                res_container = {}

                def _on_done(res):
                    res_container['res'] = res
                    ev.set()

                try:
                    mem_frame._call_write(addr, value_or_list, _on_done)
                except Exception:
                    return None
                ev.wait(timeout=2.0)
                return res_container.get('res')

            lines = script.splitlines()
            # Pre-parse lines and compute total as number of atomic operations
            parsed = []
            total = 0
            for raw in lines:
                cmd = _parse_command(raw)
                parsed.append((raw, cmd))
                if cmd is None:
                    continue
                name, args = cmd
                if name in ("RAR", "MAR"):
                    try:
                        avg = int(args[1]) if len(args) > 1 and args[1] else 1
                    except Exception:
                        avg = 1
                    total += max(1, avg)
                else:
                    total += 1

            step_no = 0
            # show initial total
            try:
                self.after(0, lambda t=total: self._script_status.config(text=f"Running 0/{t}: starting"))
            except Exception:
                pass

            for raw, cmd in parsed:
                if cmd is None:
                    continue
                name, args = cmd
                # For non-RAR/MAR commands, count each as one atomic step here
                if name not in ("RAR", "MAR"):
                    step_no += 1
                    try:
                        self.after(0, lambda c=step_no, t=total, n=name: self._script_status.config(text=f"Running {c}/{t}: {n}"))
                    except Exception:
                        pass
                    append_log(f"[{step_no}/{total}] {raw}")
                    md_lines.append(f"## Step {step_no}: {raw}")
                try:
                    if name in ("RAR", "MAR"):
                        addr = _parse_int_allow_hex_local(args[0])
                        try:
                            avg = int(args[1]) if len(args) > 1 and args[1] else 1
                        except Exception:
                            avg = 1
                        vals = []
                        # Use same data format as MemobusFrame: include unit_id and function_code
                        unit_id = None
                        try:
                            # if UI has a _get_slave_addr, prefer it
                            unit_id = getattr(self, '_get_slave_addr', lambda: None)()
                        except Exception:
                            unit_id = None
                        for _ in range(max(1, avg)):
                            # each iteration is an atomic step: update counters and UI
                            step_no += 1
                            try:
                                self.after(0, lambda c=step_no, t=total, n=name: self._script_status.config(text=f"Running {c}/{t}: {n}"))
                            except Exception:
                                pass
                            append_log(f"[{step_no}/{total}] {raw}")
                            md_lines.append(f"## Step {step_no}: {raw}")
                            try:
                                if use_memobus_local:
                                    try:
                                        u = unit_id if unit_id is not None else mem_frame._get_slave_addr()
                                    except Exception:
                                        u = unit_id
                                    r = _sync_mem_read(addr, unit_id=u, quantity=1, function_code=0x03, fmt='uint16')
                                else:
                                    if unit_id is not None:
                                        r = client.modbus_read(address=addr, quantity=1, unit_id=unit_id, function_code=0x03, fmt='uint16')
                                    else:
                                        r = client.modbus_read(address=addr, quantity=1, function_code=0x03, fmt='uint16')
                            except Exception as e:
                                # record error detail and continue to next iteration
                                vals.append({"error": str(e)})
                                continue
                            # normalize possible response shapes
                            v = None
                            try:
                                if isinstance(r, dict):
                                    # prefer nested data.values
                                    if 'data' in r and isinstance(r['data'], dict) and 'values' in r['data']:
                                        v = r['data']['values']
                                    elif 'values' in r:
                                        v = r['values']
                                    elif 'value' in r:
                                        v = r['value']
                                    else:
                                        v = r
                                else:
                                    v = r
                            except Exception:
                                v = r
                            vals.append(v)

                        # pick last value and coerce to scalar if needed
                        raw_val = None
                        try:
                            last = vals[-1]
                            if isinstance(last, (list, tuple)) and last:
                                raw_val = last[0]
                            elif isinstance(last, dict) and 'values' in last and isinstance(last['values'], (list, tuple)) and last['values']:
                                raw_val = last['values'][0]
                            elif isinstance(last, dict) and 'value' in last:
                                raw_val = last['value']
                            else:
                                raw_val = last
                        except Exception:
                            raw_val = None

                        mn = None
                        mx = None
                        if len(args) >= 4:
                            try:
                                mn = float(args[2])
                                mx = float(args[3])
                            except Exception:
                                mn = None
                                mx = None

                        ok = True
                        # if last result contained an error, mark NG
                        if isinstance(last, dict) and last.get('error'):
                            ok = False
                        # if we have numeric raw_val and bounds, check
                        try:
                            if raw_val is not None and (mn is not None or mx is not None):
                                num = float(raw_val)
                                if mn is not None and num < mn:
                                    ok = False
                                if mx is not None and num > mx:
                                    ok = False
                        except Exception:
                            pass

                        # collect per-iteration returned scalars for report
                        returned_vals = []
                        for it in vals:
                            try:
                                if isinstance(it, (list, tuple)) and it:
                                    returned_vals.append(it[0])
                                elif isinstance(it, dict) and 'values' in it and isinstance(it['values'], (list, tuple)) and it['values']:
                                    returned_vals.append(it['values'][0])
                                elif isinstance(it, dict) and 'value' in it:
                                    returned_vals.append(it['value'])
                                else:
                                    returned_vals.append(it)
                            except Exception:
                                returned_vals.append(str(it))

                        md_lines.append(f"実行回数: {len(returned_vals)} 取得値: {returned_vals}")
                        md_lines.append(f"{'OK' if ok else 'NG'} return={raw_val if raw_val is not None else '-'} 上限値:{mx if mx is not None else '-'} 下限値:{mn if mn is not None else '-'}")
                        overall_pass = overall_pass and ok
                    elif name in ("RAW", "MAW"):
                        addr = _parse_int_allow_hex_local(args[0])
                        data = 0
                        if len(args) > 1 and args[1]:
                            try:
                                data = _parse_data_value_auto(args[1])
                            except Exception:
                                # fallback to plain int if detection failed
                                data = int(args[1])
                        if use_memobus_local:
                            # prefer single-value write via local memobus
                            r = _sync_mem_write(addr, data)
                        else:
                            r = client.modbus_write(addr, value=data)
                        md_lines.append(f"OK return={r} 上限値:- 下限値:-")
                    elif name == "IOI":
                        # IOI(port, expected_bit)
                        # Read IO Expander state via RasPi status API and check the specified bit (port-1)
                        try:
                            port = int(args[0])
                        except Exception:
                            port = 1
                        check = None
                        if len(args) > 1:
                            try:
                                check = int(args[1])
                            except Exception:
                                check = None

                        # Read IO Expander state from RasPi API /status endpoint
                        reg_val = None
                        try:
                            import requests as _req
                            status_url = base_url.rstrip('/') + "/status"
                            resp = _req.get(status_url, timeout=5)
                            resp.raise_for_status()
                            status_data = resp.json()
                            # Extract di_byte from response (structure: {"di_byte": N})
                            if isinstance(status_data, dict) and 'di_byte' in status_data:
                                reg_val = int(status_data['di_byte'])
                        except Exception:
                            reg_val = None

                        bit_idx = max(0, port - 1)
                        bit_val = None
                        try:
                            if reg_val is not None:
                                bit_val = (int(reg_val) >> bit_idx) & 1
                        except Exception:
                            bit_val = None

                        ok = True
                        if check is not None:
                            try:
                                ok = (bit_val == check)
                            except Exception:
                                ok = False

                        md_lines.append(f"{'OK' if ok else 'NG'} bit{bit_idx}={bit_val if bit_val is not None else '-'} reg={reg_val if reg_val is not None else '-'}")
                        overall_pass = overall_pass and ok
                    elif name == "IOO":
                        # IOO(port, value) -> control MFDI CH1..CH4 via RasPi DI API
                        try:
                            port = int(args[0])
                        except Exception:
                            port = 1
                        try:
                            value = int(args[1]) if len(args) > 1 else None
                        except Exception:
                            value = None

                        if value is None:
                            md_lines.append(f"NG Missing IOO value for port {port}")
                            overall_pass = False
                        else:
                            # normalize port range to 1-4
                            if port < 1:
                                port = 1
                            if port > 4:
                                port = 4
                            mask = 1 << (port - 1)

                            # use local cache to preserve previous state across sequential IOO calls
                            di_state = local_di_state & 0x0F
                            if value:
                                new = di_state | mask
                            else:
                                new = di_state & (~mask & 0x0F)

                            try:
                                # Use /di/apply endpoint (same as MF tab DI buttons)
                                import requests as _req
                                apply_url = base_url.rstrip('/') + "/di/apply"
                                resp = _req.post(apply_url, json={"di_byte": int(new)}, timeout=5)
                                resp.raise_for_status()
                                md_lines.append(f"OK IOO CH{port}={'ON' if value else 'OFF'} di_byte=0x{new:02X}")
                                # update cache
                                local_di_state = new & 0x0F
                            except Exception as e:
                                md_lines.append(f"NG IOO failed: {e}")
                                overall_pass = False
                    elif name == "MFDO":
                        # MFDO(X, Y): read MFDO indicator X and compare to Y
                        try:
                            X = int(args[0])
                        except Exception:
                            X = None
                        try:
                            Y = int(args[1])
                        except Exception:
                            Y = None

                        if X is None or Y is None:
                            md_lines.append("NG MFDO missing args")
                            overall_pass = False
                        else:
                            # map X to bit index: X=1 -> P1-PC -> bit 1; X=2 -> P2-PC -> bit 0
                            if X == 1:
                                bit_idx = 1
                            elif X == 2:
                                bit_idx = 0
                            else:
                                md_lines.append(f"NG MFDO invalid X={X}")
                                overall_pass = False
                                bit_idx = None

                            if bit_idx is not None:
                                try:
                                    # Read do_byte (switch input state from IO Expander #3 at 0x22)
                                    # Per IOExpender.md: Switches are active HIGH - ON:1 / OFF:0
                                    import requests as _req
                                    status_url = base_url.rstrip('/') + "/status"
                                    resp = _req.get(status_url, timeout=5)
                                    resp.raise_for_status()
                                    data = resp.json()
                                    # Prefer mfdo_raw (IO expander reg 0x01 high byte) if present
                                    mfdo_raw = data.get('mfdo_raw')

                                    bit_val = None
                                    try:
                                        if mfdo_raw is not None:
                                            v = int(mfdo_raw) & 0xFF
                                            # mfdo_raw is active-LOW: bit==0 means ON
                                            raw = (v >> bit_idx) & 1
                                            bit_val = 1 if raw == 0 else 0
                                        else:
                                            # Fallback to legacy do_byte if mfdo_raw not provided
                                            do_byte = data.get('do_byte')
                                            if do_byte is not None:
                                                v = int(do_byte) & 0xFF
                                                raw = (v >> bit_idx) & 1
                                                bit_val = 1 if raw == 0 else 0
                                    except Exception:
                                        bit_val = None

                                    ok = False
                                    if bit_val is not None and Y is not None:
                                        ok = (bit_val == int(Y))
                                    md_lines.append(f"{'OK' if ok else 'NG'} MFDO X={X} expected={Y} actual={bit_val if bit_val is not None else '-'}")
                                    overall_pass = overall_pass and ok
                                except Exception as e:
                                    md_lines.append(f"NG MFDO failed: {e}")
                                    overall_pass = False
                    elif name == "CPS":
                        # CPS(0|1) -> control RPi power GPIO via Power tab
                        try:
                            status = int(args[0])
                        except Exception:
                            status = 0
                        try:
                            # prefer to run the existing UI handler which updates UI when done
                            if hasattr(self, '_power_frame') and self._power_frame is not None:
                                # call the PowerFrame._do_set which runs the network call in background and updates UI
                                try:
                                    self._power_frame._do_set(bool(status))
                                    md_lines.append(f"OK CPS requested state={int(bool(status))}")
                                except Exception as e:
                                    md_lines.append(f"NG CPS request failed: {e}")
                                    overall_pass = False
                            else:
                                # fallback: call RPi API directly
                                host = self._power_frame._pi_host_var.get().strip() if getattr(self, '_power_frame', None) else '127.0.0.1'
                                port = self._power_frame._pi_port_var.get().strip() if getattr(self, '_power_frame', None) else '8000'
                                url = f"http://{host}:{port}/api/v1/power"
                                try:
                                    resp = requests.post(url, json={"on": bool(status)}, timeout=5)
                                    resp.raise_for_status()
                                    md_lines.append(f"OK CPS requested state={int(bool(status))}")
                                except Exception as e:
                                    md_lines.append(f"NG CPS request failed: {e}")
                                    overall_pass = False
                        except Exception as e:
                            md_lines.append(f"NG CPS failed: {e}")
                            overall_pass = False
                    elif name == "CWT":
                        tms = int(args[0])
                        md_lines.append(f"OK return:0 上限値:- 下限値:-")
                        time.sleep(tms / 1000.0)
                    else:
                        md_lines.append(f"NG return:- 上限値:- 下限値:-")
                        overall_pass = False
                except Exception as e:
                    append_log(f"Step failed: {e}")
                    md_lines.append(f"Exception: {e}")
                    overall_pass = False

            md_lines.insert(2, f"Overall: {'PASS' if overall_pass else 'NG'}")
            md_lines.append("")
            md_lines.append(f"End: {time.strftime('%Y-%m-%d %H:%M:%S')}")
            path = save_report(md_lines)
            append_log(f"FCT finished — report saved to {path}")
            show_report(path)
            try:
                self.after(0, lambda: self._script_status.config(text="done" if overall_pass else "NG"))
            except Exception:
                pass

        mf_tab = ttk.Frame(nb)
        nb.add(mf_tab, text="MF")
        paned = ttk.Panedwindow(mf_tab, orient=tk.HORIZONTAL)
        paned.pack(fill="both", expand=True)
        self._mfdicontrols = MFDIControls(paned, base_url=base_url)
        right = MFDOIndicators(paned, base_url=base_url, ws_url=ws_url)
        # register run tab (if present) to receive status updates for plotting
        try:
            if getattr(self, '_run_frame', None) is not None and hasattr(self._run_frame, 'on_status'):
                right.add_status_listener(self._run_frame.on_status)
        except Exception:
            pass
        paned.add(self._mfdicontrols, weight=1)
        paned.add(right, weight=0)

        self._right = right
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self):
        # 1) Ensure MFDI (DI) is set OFF on the RasPi
        try:
            if hasattr(self, '_mfdicontrols') and self._mfdicontrols is not None:
                try:
                    # synchronous call to apply di_byte=0
                    self._mfdicontrols._pi_apply(0)
                except Exception:
                    pass
        except Exception:
            pass

        # 2) Ensure RUN tab stops any running profile
        try:
            if hasattr(self, '_run_frame') and self._run_frame is not None:
                try:
                    self._run_frame._stop()
                except Exception:
                    pass
        except Exception:
            pass

        # 3) Ensure POWER pin is turned OFF on the Raspberry Pi before closing the GUI
        try:
            if hasattr(self, '_power_frame') and self._power_frame is not None:
                try:
                    # Call synchronous setter to wait for completion (may block briefly)
                    self._power_frame._set_power(False)
                except Exception:
                    pass
        except Exception:
            pass

        # 4) Stop background updates (MFDO indicators etc.)
        try:
            self._right.stop()
        except Exception:
            pass

        self.destroy()


if __name__ == "__main__":
    # When running this file directly (python gui/pc/mf_tab_tk.py),
    # the script's directory becomes the first entry in sys.path and
    # top-level packages like `host_client` may not be importable.
    # To make direct execution convenient for developers, ensure the
    # project root is on sys.path.
    import sys
    import argparse
    from pathlib import Path
    # Ensure we add the repository root (one level above the top-level packages)
    project_root = Path(__file__).resolve().parent.parent.parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    parser = argparse.ArgumentParser(description="MF Tab GUI")
    parser.add_argument("--host", default="127.0.0.1", help="RPI server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="RPI server port (default: 8000)")
    args = parser.parse_args()

    app = MFTabApp(host=args.host, port=args.port)
    app.mainloop()
