"""Local HTTP/JSON API, embedded mobile Web UI, background door loop, and mDNS."""

from __future__ import annotations

import hmac
import json
import logging
import socket
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional

from . import __version__
from .camera import CameraBackend, DemoCamera, V4L2FfmpegCamera
from .config import ServatConfig
from .door_monitor import DoorMonitor
from .inventory import (
    InventoryItem,
    InventoryStore,
    NoopAnalyzer,
    OpenAICompatibleVLMAnalyzer,
    VisionAnalyzer,
)

LOGGER = logging.getLogger("servat")

_DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Servat — Smart Fridge Hub</title>
  <style>
    :root { --bg:#0c1824; --card:#132536; --fg:#eef4f8; --muted:#9fb3c4; --acc:#6cc7e8; }
    * { box-sizing:border-box; }
    body { margin:0; font-family:system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--fg); padding:16px; }
    .wrap { max-width:720px; margin:0 auto; display:grid; gap:14px; }
    .card { background:var(--card); border-radius:12px; padding:16px; }
    h1,h2 { margin:0 0 8px; }
    .row { display:flex; gap:10px; flex-wrap:wrap; align-items:center; justify-content:space-between; }
    .pill { padding:4px 10px; border-radius:999px; font-size:12px; background:#1e3a52; color:var(--acc); }
    button { background:var(--acc); color:#062030; border:0; border-radius:8px; padding:10px 14px; font-weight:600; cursor:pointer; }
    img { width:100%; border-radius:8px; background:#081018; min-height:180px; object-fit:contain; }
    ul { list-style:none; padding:0; margin:0; display:grid; gap:6px; }
    li { display:flex; justify-content:space-between; padding:8px 10px; background:#0f1e2c; border-radius:8px; }
    .muted { color:var(--muted); font-size:13px; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card row">
      <div>
        <h1 id="title">Servat</h1>
        <div class="muted" id="meta">Loading...</div>
      </div>
      <div class="row">
        <span class="pill" id="door-pill">Door: --</span>
        <button onclick="captureNow()">Capture Now</button>
      </div>
    </div>
    <div class="card">
      <h2>Latest Fridge Snapshot</h2>
      <img id="snap" src="/api/v1/snapshot.jpg" alt="Latest fridge snapshot" />
    </div>
    <div class="card">
      <h2>Inventory (<span id="inv-count">0</span>)</h2>
      <ul id="inv-list"></ul>
    </div>
  </div>
  <script>
    async function refresh() {
      const st = await (await fetch('/api/v1/state')).json();
      document.getElementById('title').textContent = st.device_name || 'Servat';
      document.getElementById('meta').textContent = `${st.device_id} · v${st.version} · VLM: ${st.vlm_enabled ? 'on' : 'off'}`;
      document.getElementById('door-pill').textContent = 'Door: ' + (st.door_open ? 'OPEN' : 'closed');
      document.getElementById('snap').src = '/api/v1/snapshot.jpg?t=' + Date.now();
      const inv = await (await fetch('/api/v1/inventory')).json();
      document.getElementById('inv-count').textContent = inv.items.length;
      const ul = document.getElementById('inv-list');
      ul.innerHTML = inv.items.length
        ? inv.items.map(i => `<li><span>${i.name}</span><span class="muted">x${i.quantity}</span></li>`).join('')
        : '<li class="muted">No items tracked yet.</li>';
    }
    async function captureNow() {
      await fetch('/api/v1/capture', { method: 'POST' });
      await refresh();
    }
    refresh();
    setInterval(refresh, 5000);
  </script>
</body>
</html>
"""


class ServatHub:
    """Coordinates cameras, door monitoring, SQLite inventory, and HTTP/mDNS server."""

    def __init__(
        self,
        config: ServatConfig,
        camera: Optional[CameraBackend] = None,
        analyzer: Optional[VisionAnalyzer] = None,
    ) -> None:
        self.config = config
        self.store = InventoryStore(config.data_dir, max_events=config.max_stored_events)
        if camera is not None:
            self.camera = camera
        elif config.demo_mode:
            self.camera = DemoCamera("cam0")
        else:
            self.camera = V4L2FfmpegCamera(config.cameras[0], camera_id="cam0")

        if analyzer is not None:
            self.analyzer = analyzer
        elif config.vlm_endpoint and config.vlm_model:
            self.analyzer = OpenAICompatibleVLMAnalyzer(
                endpoint=config.vlm_endpoint,
                model=config.vlm_model,
                api_key=config.vlm_api_key,
                timeout_sec=config.vlm_timeout_sec,
            )
        else:
            self.analyzer = NoopAnalyzer()

        self.monitor = DoorMonitor(
            luma_open_threshold=config.luma_open_threshold,
            luma_close_threshold=config.luma_close_threshold,
            burst_interval_sec=config.burst_interval_sec,
            max_burst_frames=config.max_burst_frames,
        )
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._poll_thread: Optional[threading.Thread] = None
        self._last_capture_at: Optional[float] = None
        self._last_luma: float = 0.0
        self._httpd: Optional[ThreadingHTTPServer] = None
        self._zc: Any = None
        self._zc_info: Any = None

    @property
    def vlm_enabled(self) -> bool:
        return not isinstance(self.analyzer, NoopAnalyzer)

    def poll_once(self, external_door_open: Optional[bool] = None) -> Optional[int]:
        """Capture one frame, advance door monitor, and persist completed sessions."""
        with self._lock:
            frame = self.camera.capture()
            self._last_luma = frame.luma
            result = self.monitor.process_frame(frame, external_door_open=external_door_open)
            if result is None:
                return None

            snap = result.final_snapshot or frame
            snap_file = self.store.save_snapshot(snap.jpeg_bytes, timestamp=snap.timestamp)
            self._last_capture_at = snap.timestamp
            keyframes = [f.jpeg_bytes for f in result.burst_frames] or [snap.jpeg_bytes]
            try:
                analysis = self.analyzer.analyze(keyframes, self.store.list_items())
            except Exception as exc:
                LOGGER.warning("Vision analyzer failed: %s", exc)
                analysis = None
            return self.store.record_event(
                opened_at=result.opened_at,
                closed_at=result.closed_at,
                frame_count=len(keyframes),
                snapshot_file=snap_file,
                analysis=analysis,
            )

    def capture_manual(self) -> Dict[str, Any]:
        """Force an immediate snapshot and optional vision inventory refresh."""
        with self._lock:
            frame = self.camera.capture()
            self._last_luma = frame.luma
            snap_file = self.store.save_snapshot(frame.jpeg_bytes, timestamp=frame.timestamp)
            self._last_capture_at = frame.timestamp
            try:
                analysis = self.analyzer.analyze([frame.jpeg_bytes], self.store.list_items())
            except Exception as exc:
                LOGGER.warning("Vision analyzer failed: %s", exc)
                analysis = None
            event_id = self.store.record_event(
                opened_at=frame.timestamp,
                closed_at=frame.timestamp,
                frame_count=1,
                snapshot_file=snap_file,
                analysis=analysis,
            )
            return {"event_id": event_id, "snapshot_file": snap_file, "timestamp": frame.timestamp}

    def get_info(self) -> Dict[str, Any]:
        return {
            "device_id": self.config.device_id,
            "device_name": self.config.device_name,
            "model": "Servat Hub V1",
            "version": __version__,
            "demo_mode": self.config.demo_mode,
            "cameras": [self.camera.camera_id],
        }

    def get_state(self) -> Dict[str, Any]:
        items = self.store.list_items()
        events = self.store.list_events(limit=1)
        return {
            "device_id": self.config.device_id,
            "device_name": self.config.device_name,
            "version": __version__,
            "door_open": self.monitor.is_open,
            "last_luma": round(self._last_luma, 1),
            "last_capture_at": self._last_capture_at,
            "inventory_count": len(items),
            "vlm_enabled": self.vlm_enabled,
            "last_event": events[0] if events else None,
        }

    def _poll_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.poll_once()
            except Exception as exc:
                LOGGER.warning("Camera poll error: %s", exc)
            self._stop_event.wait(self.config.poll_interval_sec)

    def _start_mdns(self, port: int) -> None:
        if not self.config.enable_mdns:
            return
        try:
            from zeroconf import ServiceInfo, Zeroconf  # type: ignore

            hostname = socket.gethostname()
            ip = socket.gethostbyname(hostname)
            self._zc = Zeroconf()
            self._zc_info = ServiceInfo(
                "_servat._tcp.local.",
                f"{self.config.device_id}._servat._tcp.local.",
                addresses=[socket.inet_aton(ip)],
                port=port,
                properties={
                    "id": self.config.device_id,
                    "name": self.config.device_name,
                    "version": __version__,
                },
            )
            self._zc.register_service(self._zc_info)
            LOGGER.info("Registered mDNS service _servat._tcp.local. on %s:%d", ip, port)
        except Exception as exc:
            LOGGER.debug("mDNS advertisement skipped: %s", exc)

    def _stop_mdns(self) -> None:
        if self._zc is not None:
            try:
                if self._zc_info is not None:
                    self._zc.unregister_service(self._zc_info)
                self._zc.close()
            except Exception:
                pass
            self._zc = None
            self._zc_info = None

    def make_server(self) -> ThreadingHTTPServer:
        hub = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                LOGGER.debug("%s - %s", self.address_string(), fmt % args)

            def _check_auth(self) -> bool:
                expected = hub.config.api_token
                if not expected:
                    return True
                header = self.headers.get("Authorization", "")
                if not header.startswith("Bearer "):
                    self._send_json({"error": "unauthorized"}, HTTPStatus.UNAUTHORIZED)
                    return False
                token = header[7:].strip()
                if not hmac.compare_digest(token, expected):
                    self._send_json({"error": "unauthorized"}, HTTPStatus.UNAUTHORIZED)
                    return False
                return True

            def _send_json(self, data: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
                body = json.dumps(data).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _read_json(self) -> Dict[str, Any]:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0:
                    return {}
                raw = self.rfile.read(min(length, 1024 * 1024))
                return json.loads(raw.decode("utf-8"))

            def do_GET(self) -> None:
                path = self.path.split("?", 1)[0]
                if path == "/":
                    body = _DASHBOARD_HTML.encode("utf-8")
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

                if not self._check_auth():
                    return

                if path == "/api/v1/info":
                    self._send_json(hub.get_info())
                elif path == "/api/v1/state":
                    self._send_json(hub.get_state())
                elif path == "/api/v1/inventory":
                    self._send_json({"items": [i.to_dict() for i in hub.store.list_items()]})
                elif path == "/api/v1/events":
                    self._send_json({"events": hub.store.list_events()})
                elif path == "/api/v1/snapshot.jpg":
                    data = hub.store.get_latest_snapshot()
                    if data is None:
                        data = hub.camera.capture().jpeg_bytes
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                else:
                    self._send_json({"error": "not_found"}, HTTPStatus.NOT_FOUND)

            def do_POST(self) -> None:
                if not self._check_auth():
                    return
                path = self.path.split("?", 1)[0]
                if path == "/api/v1/capture":
                    self._send_json(hub.capture_manual())
                elif path == "/api/v1/inventory":
                    payload = self._read_json()
                    items = [
                        InventoryItem(
                            name=str(it["name"]),
                            quantity=int(it.get("quantity", 1)),
                            category=str(it.get("category", "other")),
                        )
                        for it in payload.get("items", [])
                        if it.get("name")
                    ]
                    hub.store.replace_items(items)
                    self._send_json({"items": [i.to_dict() for i in hub.store.list_items()]})
                elif path == "/api/v1/demo/door" and isinstance(hub.camera, DemoCamera):
                    payload = self._read_json()
                    hub.camera.set_door_open(bool(payload.get("open", False)))
                    event_id = hub.poll_once()
                    self._send_json({"door_open": hub.monitor.is_open, "event_id": event_id})
                else:
                    self._send_json({"error": "not_found"}, HTTPStatus.NOT_FOUND)

        self._httpd = ThreadingHTTPServer((self.config.host, self.config.port), Handler)
        return self._httpd

    def start(self, start_poll_loop: bool = True) -> None:
        server = self.make_server()
        actual_port = server.server_address[1]
        self._start_mdns(actual_port)
        if start_poll_loop:
            self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
            self._poll_thread.start()
        LOGGER.info("Servat hub listening on http://%s:%d", self.config.host, actual_port)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()

    def stop(self) -> None:
        self._stop_event.set()
        self._stop_mdns()
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
