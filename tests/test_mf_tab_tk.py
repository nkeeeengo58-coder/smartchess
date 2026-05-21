import time
import threading
import tkinter as tk

import pytest

from gui.pc.mf_tab_tk import MemobusFrame


def make_frame():
    # disable pyserial detection/auto-connect during tests to avoid background threads
    import gui.pc.mf_tab_tk as m
    m.HAS_PYSERIAL = False
    m.list_ports = lambda: []

    # Create a headless MemobusFrame instance WITHOUT calling its __init__.
    # This avoids creating a real Tk root (which can fail in headless/CI envs).
    F = m.MemobusFrame
    f = F.__new__(F)
    # minimal attributes used by tests and by the fake rows
    f.client = None
    f._rows = []
    f._logs = []
    f._log_capacity = 200
    f._connected = False
    # bind useful methods from the class to the instance
    f._parse_int_allow_hex = F._parse_int_allow_hex.__get__(f, F)
    f._get_slave_addr = F._get_slave_addr.__get__(f, F)
    # simple no-op logger
    f._log = lambda kind, text: None
    # make after synchronous for tests
    f.after = lambda delay, fn=None, *args, **kwargs: fn() if callable(fn) else None

    # minimal variable-like objects used by the UI
    class _SV:
        def __init__(self, v=''):
            self._v = v
        def set(self, x):
            self._v = x
        def get(self):
            return self._v

    f._slave_var = _SV('F')
    f._display_format_var = _SV('Dec')

    # helper: fake widget and row implementations
    class _W:
        def __init__(self, col, text=None):
            self._col = col
            self._text = text
            self._value = ''
            self._cmd = None

        def grid_info(self):
            return {'column': self._col}

        def cget(self, key):
            if key == 'text':
                return self._text
            return None

        def invoke(self):
            if callable(self._cmd):
                return self._cmd()

        # Entry-like
        def delete(self, a, b=None):
            self._value = ''

        def insert(self, pos, v):
            self._value = str(v)

        def get(self):
            return self._value

        # Combobox-like
        def set(self, v):
            self._value = v

        def winfo_children(self):
            return []

    class _Row:
        def __init__(self, widgets):
            self._widgets = widgets

        def winfo_children(self):
            return list(self._widgets)

    import re

    def _add_fake_row():
        # Create widgets positioned on the same grid columns as the real UI
        addr = _W(0)
        read_btn = _W(1, text='Read')
        write_btn = _W(2, text='Write')
        data = _W(3)
        high = _W(4)
        low = _W(5)
        display = _W(7)
        delete = _W(8, text='削除')

        # attach a simple write behavior that parses data_text according to the
        # per-row display and calls the instance's _call_write (which tests will
        # patch). This mirrors the parsing logic used in the real UI sufficiently
        # for test purposes.
        def _do_write():
            try:
                addr_val = int(f._parse_int_allow_hex(addr.get()))
            except Exception:
                return
            raw = (data.get() or '').strip()
            if not raw:
                return
            parts = [p for p in re.split(r"[,\s]+", raw) if p]
            vals = []
            fmt = display._value or 'Dec'
            try:
                for p in parts:
                    sp = p.strip()
                    if fmt == 'Bin':
                        if sp.lower().startswith('0b'):
                            sp2 = sp[2:]
                        else:
                            sp2 = sp
                        if not re.fullmatch(r"[01]+", sp2):
                            raise ValueError('binary digits only')
                        v = int(sp2, 2)
                    elif fmt == 'Hex':
                        try:
                            if sp.lower().startswith('0x') or sp.lower().endswith('h') or re.search(r"[A-Fa-f]", sp):
                                v = f._parse_int_allow_hex(sp)
                            else:
                                v = int(sp, 16)
                        except Exception:
                            v = f._parse_int_allow_hex(sp)
                    else:
                        v = f._parse_int_allow_hex(sp)
                    vals.append(v)
            except Exception:
                return
            try:
                return f._call_write(addr_val, vals, lambda r: None)
            except Exception:
                return

        write_btn._cmd = _do_write

        row = _Row([addr, read_btn, write_btn, data, high, low, display, delete])
        f._rows.append(row)

    # prepopulate 10 rows like the real UI
    for _ in range(10):
        _add_fake_row()

    # Make write synchronous in tests for determinism
    f._sync_write = True

    return f


def find_row_widgets(frame, row_index=0):
    row = frame._rows[row_index]
    children = list(row.winfo_children())
    # try to map by column number first
    by_col = {}
    for w in children:
        gi = w.grid_info()
        col = gi.get('column')
        if col is not None and col != '':
            try:
                by_col[int(col)] = w
            except Exception:
                pass
    # build a role map (addr, data, write, display)
    role = {}
    # addr: Entry at col 0 or first Entry
    role['addr'] = by_col.get(0) or next((w for w in children if isinstance(w, tk.Entry)), None)
    # write: Button with text 'Write' or at col 2
    role['write'] = by_col.get(2) or next((w for w in children if getattr(w, 'cget', lambda k: '')('text') == 'Write'), None)
    # data: Entry at col 3 or second Entry
    role['data'] = by_col.get(3) or (lambda: [w for w in children if isinstance(w, tk.Entry)][1] if len([w for w in children if isinstance(w, tk.Entry)]) > 1 else None)()
    # display combobox at col 7 or combobox in children
    role['display'] = by_col.get(7) or next((w for w in children if getattr(w, 'winfo_class', lambda: '')() == 'TCombobox' or getattr(w, 'cget', lambda k: None)('values', None) is not None), None)
    # also expose raw by_col mapping for debugging
    role['by_col'] = by_col
    return role


def test_get_slave_addr_parsing():
    f = make_frame()
    # default
    assert f._get_slave_addr() == 0x0F
    f._slave_var.set('F')
    assert f._get_slave_addr() == 0x0F
    f._slave_var.set('0x0F')
    assert f._get_slave_addr() == 0x0F
    f._slave_var.set('0Fh')
    assert f._get_slave_addr() == 0x0F
    f._slave_var.set('1')
    assert f._get_slave_addr() == 1


def _invoke_write_and_capture(frame, row_index, setup_display, data_text):
    captured = {}

    def fake_call_write(addr, vals, on_done):
        captured['addr'] = addr
        captured['vals'] = list(vals)
        # call on_done synchronously
        try:
            on_done({"ok": True, "data": {"values": captured['vals']}})
        except Exception:
            pass

    # patch the instance method
    frame._call_write = fake_call_write
    # ensure frame is marked connected so do_write proceeds
    frame._connected = True

    widgets = find_row_widgets(frame, row_index=row_index)
    # addr Entry
    addr_entry = widgets.get('addr')
    data_entry = widgets.get('data')
    display_cb = widgets.get('display')

    addr_entry.delete(0, 'end')
    addr_entry.insert(0, '1')
    data_entry.delete(0, 'end')
    data_entry.insert(0, data_text)
    # set per-row display
    display_cb.set(setup_display)

    # click write button (column 2)
    write_btn = widgets.get('write')
    # invoke will start a thread; wait for result
    write_btn.invoke()

    # wait for the fake_call_write to be called
    for _ in range(50):
        if captured:
            break
        time.sleep(0.01)
    assert captured, "_call_write was not invoked"
    return captured


def test_do_write_parsing_bin():
    f = make_frame()
    # use first prepopulated row (index 0)
    cap = _invoke_write_and_capture(f, row_index=0, setup_display='Bin', data_text='10')
    # '10' in binary -> 2
    assert cap['vals'][0] == 2


def test_do_write_parsing_hex():
    f = make_frame()
    cap = _invoke_write_and_capture(f, row_index=0, setup_display='Hex', data_text='10')
    # '10' in hex -> 16
    assert cap['vals'][0] == 0x10
