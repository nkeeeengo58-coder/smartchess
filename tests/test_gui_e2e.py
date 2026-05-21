import time
import threading
import pytest
import requests
import tkinter as tk

from host_client.mock_server import create_app


def _start_mock_server_in_thread(port=9001):
    """Start aiohttp mock server in a background thread."""
    import asyncio
    from aiohttp import web

    loop = asyncio.new_event_loop()

    def _run():
        asyncio.set_event_loop(loop)
        app = create_app()
        runner = web.AppRunner(app)
        loop.run_until_complete(runner.setup())
        site = web.TCPSite(runner, '127.0.0.1', port)
        loop.run_until_complete(site.start())
        try:
            loop.run_forever()
        finally:
            loop.run_until_complete(runner.cleanup())

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    time.sleep(0.25)
    return t


def test_gui_connect_and_read_http():
    # Start mock server
    _start_mock_server_in_thread(port=9001)

    # Import here to avoid importing Tkinter too early in non-e2e runs
    from gui.pc.mf_tab_tk import MemobusFrame

    root = tk.Tk()
    root.withdraw()
    f = MemobusFrame(root, base_url='http://127.0.0.1:9001/api/v1')

    # Trigger HTTP connect (no COM selected)
    f._do_connect()

    # wait for connection (timeout)
    deadline = time.time() + 5.0
    while time.time() < deadline:
        root.update()
        if getattr(f, '_connected', False):
            break
        time.sleep(0.05)
    assert getattr(f, '_connected', False), "Frame failed to connect via HTTP"

    # invoke first row Read button
    row = f._rows[0]
    # find Read button (column 1)
    read_btn = None
    for w in row.winfo_children():
        try:
            gi = w.grid_info()
            if int(gi.get('column', -1)) == 1:
                read_btn = w
                break
        except Exception:
            pass
    assert read_btn is not None

    # clear data entry then invoke read
    # find data entry (column 3)
    data_entry = None
    for w in row.winfo_children():
        try:
            gi = w.grid_info()
            if int(gi.get('column', -1)) == 3:
                data_entry = w
                break
        except Exception:
            pass
    assert data_entry is not None
    data_entry.delete(0, 'end')

    read_btn.invoke()

    # wait for data to be populated (mock_server returns 0x0065 for address 0x20, but we read default addr 0)
    deadline = time.time() + 5.0
    val = None
    while time.time() < deadline:
        root.update()
        try:
            val = data_entry.get()
            if val and val != '-':
                break
        except Exception:
            pass
        time.sleep(0.05)

    # Clean up
    try:
        root.destroy()
    except Exception:
        pass

    assert val is not None and val != '-', f"Read did not populate data field (value={val})"
