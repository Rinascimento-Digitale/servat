"""Integration tests for the Home Assistant ServatApiClient against a live ServatHub."""

from __future__ import annotations

import asyncio
import importlib.util
import sys
import threading
from pathlib import Path

import pytest

# Load ha-integration api.py directly without requiring homeassistant installed in CI
_API_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "servat"
    / "api.py"
)
_SPEC = importlib.util.spec_from_file_location("servat_ha_api", _API_PATH)
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)
ServatApiClient = _MOD.ServatApiClient
ServatApiError = _MOD.ServatApiError

# Add device package to path so we can spin up a real in-process ServatHub
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "device"))
from servat_device.camera import DemoCamera  # noqa: E402
from servat_device.config import ServatConfig  # noqa: E402
from servat_device.server import ServatHub  # noqa: E402


def test_ha_api_client_against_demo_hub(tmp_path: Path) -> None:
    pytest.importorskip("aiohttp")

    cfg = ServatConfig(
        device_id="servat-ha01",
        device_name="Test Fridge",
        host="127.0.0.1",
        port=0,
        data_dir=tmp_path,
        demo_mode=True,
        api_token="ha-secret",
        enable_mdns=False,
    )
    hub = ServatHub(cfg, camera=DemoCamera("cam0"))
    httpd = hub.make_server()
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    async def _run() -> None:
        client = ServatApiClient("127.0.0.1", port, api_token="ha-secret")
        try:
            info = await client.get_info()
            assert info["device_id"] == "servat-ha01"

            cap = await client.trigger_capture()
            assert cap["event_id"] == 1

            state = await client.get_state()
            assert state["door_open"] is False

            snap = await client.get_snapshot()
            assert snap.startswith(b"\xff\xd8")

            inv = await client.get_inventory()
            assert inv["items"] == []
        finally:
            await client.close()

        bad_client = ServatApiClient("127.0.0.1", port, api_token="wrong")
        try:
            with pytest.raises(ServatApiError):
                await bad_client.get_state()
        finally:
            await bad_client.close()

    try:
        asyncio.run(_run())
    finally:
        httpd.shutdown()
        httpd.server_close()
