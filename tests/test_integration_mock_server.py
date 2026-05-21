import threading
import time
import asyncio
import requests
import json
import pytest

from host_client.mock_server import create_app
from host_client.client import SmartCheckerClient


def _start_mock_server_in_thread(port=9000):
    """Start aiohttp mock server in a background thread. Returns runner info dict."""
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
    # wait briefly for server to start
    time.sleep(0.25)
    return t


@pytest.fixture(scope='module')
def mock_server():
    t = _start_mock_server_in_thread(port=9000)
    yield
    # daemon thread will exit with process; leave as-is


def test_modbus_read_via_http(mock_server):
    client = SmartCheckerClient(base_url='http://127.0.0.1:9000/api/v1')
    res = client.modbus_read(address=0x20, quantity=1)
    assert isinstance(res, dict)
    data = res.get('data')
    assert data and 'values' in data
    assert data['values'][0] == 0x0065


def test_io_ao_and_ws_broadcast(mock_server):
    # set ao1 via HTTP
    url = 'http://127.0.0.1:9000/api/v1/io/ao'
    r = requests.post(url, json={"channel": "ao1", "value": 4.2}, timeout=2.0)
    assert r.status_code == 200
    j = r.json()
    assert j.get('ok') is True

    # Connect to websocket and wait for a status.update message
    import aiohttp

    async def _get_ws_message():
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect('http://127.0.0.1:9000/ws/v1') as ws:
                # wait up to 4 seconds for message (server broadcasts every 1s)
                msg = await ws.receive(timeout=4.0)
                if msg.type == aiohttp.WSMsgType.TEXT:
                    return json.loads(msg.data)
                return None

    loop = asyncio.new_event_loop()
    try:
        payload = loop.run_until_complete(_get_ws_message())
    finally:
        loop.close()

    assert payload is not None
    assert payload.get('type') == 'status.update'
    # AO value should be present and equal (or close to) 4.2
    assert 'ao1' in payload
    assert abs(float(payload.get('ao1')) - 4.2) < 1e-6
