"""Unit and integration tests for the Servat hub daemon."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import List

import pytest

from servat_device.camera import DemoCamera, Frame
from servat_device.config import ServatConfig
from servat_device.door_monitor import DoorMonitor
from servat_device.inventory import InventoryItem, InventoryStore, VisionAnalysis, VisionAnalyzer
from servat_device.server import ServatHub


class StubAnalyzer(VisionAnalyzer):
    def __init__(self) -> None:
        self.calls: int = 0

    def analyze(
        self, keyframes_jpeg: List[bytes], current_inventory: List[InventoryItem]
    ) -> VisionAnalysis:
        self.calls += 1
        return VisionAnalysis(
            items=[
                InventoryItem(name="milk", quantity=1, category="dairy"),
                InventoryItem(name="eggs", quantity=6, category="protein"),
            ],
            added=["milk"],
            removed=[],
            summary="Detected milk and eggs",
        )


def test_door_monitor_burst_and_close() -> None:
    mon = DoorMonitor(
        luma_open_threshold=45.0,
        luma_close_threshold=25.0,
        burst_interval_sec=1.0,
        max_burst_frames=4,
    )
    # Closed initially
    assert mon.process_frame(Frame("cam0", b"\xff\xd8\xff\xd9", 10.0, 100.0)) is None
    assert not mon.is_open

    # Door opens (light rises)
    assert mon.process_frame(Frame("cam0", b"\xff\xd8open1", 120.0, 101.0)) is None
    assert mon.is_open
    # Within burst interval -> not appended
    assert mon.process_frame(Frame("cam0", b"\xff\xd8open1b", 125.0, 101.4)) is None
    # Past burst interval -> appended
    assert mon.process_frame(Frame("cam0", b"\xff\xd8open2", 130.0, 102.2)) is None

    # Hysteresis band (between 25 and 45) stays open
    assert mon.process_frame(Frame("cam0", b"\xff\xd8mid", 35.0, 102.5)) is None
    assert mon.is_open

    # Door closes -> returns DoorSessionResult
    res = mon.process_frame(Frame("cam0", b"\xff\xd8dark", 8.0, 103.5))
    assert res is not None
    assert not mon.is_open
    assert len(res.burst_frames) == 2
    assert res.final_snapshot is not None
    assert res.final_snapshot.jpeg_bytes == b"\xff\xd8mid"


def test_inventory_store_and_pruning(tmp_path: Path) -> None:
    store = InventoryStore(tmp_path, max_events=2)
    for i in range(4):
        snap = store.save_snapshot(b"\xff\xd8\xff\xd9", timestamp=1000.0 + i)
        store.record_event(
            opened_at=1000.0 + i,
            closed_at=1001.0 + i,
            frame_count=2,
            snapshot_file=snap,
            analysis=VisionAnalysis(
                items=[InventoryItem(name=f"item-{i}", quantity=1)],
                added=[f"item-{i}"],
                summary=f"event {i}",
            ),
        )
    events = store.list_events(limit=10)
    assert len(events) == 2
    assert events[0]["summary"] == "event 3"
    items = store.list_items()
    assert len(items) == 1
    assert items[0].name == "item-3"


def test_http_api_demo_end_to_end(tmp_path: Path) -> None:
    cfg = ServatConfig(
        device_id="servat-test01",
        device_name="Kitchen Fridge",
        host="127.0.0.1",
        port=0,
        data_dir=tmp_path,
        demo_mode=True,
        api_token="secret-token",
        enable_mdns=False,
    )
    analyzer = StubAnalyzer()
    hub = ServatHub(cfg, camera=DemoCamera("cam0"), analyzer=analyzer)
    httpd = hub.make_server()
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    base = f"http://127.0.0.1:{port}"
    auth = {"Authorization": "Bearer secret-token", "Content-Type": "application/json"}

    try:
        # Unauthenticated request rejected
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"{base}/api/v1/state")
        assert exc_info.value.code == 401

        # Info endpoint
        req = urllib.request.Request(f"{base}/api/v1/info", headers=auth)
        with urllib.request.urlopen(req) as resp:
            info = json.loads(resp.read().decode())
        assert info["device_id"] == "servat-test01"

        # Simulate door open -> close via demo endpoint
        req = urllib.request.Request(
            f"{base}/api/v1/demo/door",
            data=json.dumps({"open": True}).encode(),
            headers=auth,
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            assert json.loads(resp.read().decode())["door_open"] is True

        req = urllib.request.Request(
            f"{base}/api/v1/demo/door",
            data=json.dumps({"open": False}).encode(),
            headers=auth,
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            close_resp = json.loads(resp.read().decode())
        assert close_resp["door_open"] is False
        assert close_resp["event_id"] == 1
        assert analyzer.calls == 1

        # Inventory updated by StubAnalyzer
        req = urllib.request.Request(f"{base}/api/v1/inventory", headers=auth)
        with urllib.request.urlopen(req) as resp:
            inv = json.loads(resp.read().decode())
        names = [i["name"] for i in inv["items"]]
        assert names == ["eggs", "milk"]

        # Snapshot returns valid JPEG header
        req = urllib.request.Request(f"{base}/api/v1/snapshot.jpg", headers=auth)
        with urllib.request.urlopen(req) as resp:
            jpg = resp.read()
        assert jpg.startswith(b"\xff\xd8")
    finally:
        httpd.shutdown()
        httpd.server_close()
