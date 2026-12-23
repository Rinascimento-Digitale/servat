"""Runtime configuration for the Servat hub daemon."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


@dataclass
class ServatConfig:
    device_id: str = field(default_factory=lambda: f"servat-{secrets.token_hex(3)}")
    device_name: str = "Servat Fridge"
    host: str = "0.0.0.0"
    port: int = 8088
    data_dir: Path = field(default_factory=lambda: Path("./data"))
    cameras: List[str] = field(default_factory=lambda: ["/dev/video0"])
    demo_mode: bool = False
    api_token: str = ""
    # Door detection & burst settings
    poll_interval_sec: float = 0.5
    burst_interval_sec: float = 1.0
    max_burst_frames: int = 12
    luma_open_threshold: float = 45.0
    luma_close_threshold: float = 25.0
    max_stored_events: int = 100
    # Optional OpenAI-compatible VLM (Ollama, llama.cpp, OpenAI, etc.)
    vlm_endpoint: str = ""
    vlm_api_key: str = ""
    vlm_model: str = ""
    vlm_timeout_sec: float = 30.0
    # mDNS advertisement
    enable_mdns: bool = True

    @classmethod
    def from_env(cls) -> "ServatConfig":
        cams_raw = os.getenv("SERVAT_CAMERAS", "/dev/video0")
        cams = [c.strip() for c in cams_raw.split(",") if c.strip()]
        return cls(
            device_id=os.getenv("SERVAT_DEVICE_ID") or f"servat-{secrets.token_hex(3)}",
            device_name=os.getenv("SERVAT_DEVICE_NAME", "Servat Fridge"),
            host=os.getenv("SERVAT_HOST", "0.0.0.0"),
            port=int(os.getenv("SERVAT_PORT", "8088")),
            data_dir=Path(os.getenv("SERVAT_DATA_DIR", "./data")),
            cameras=cams or ["/dev/video0"],
            demo_mode=os.getenv("SERVAT_DEMO", "").lower() in ("1", "true", "yes"),
            api_token=os.getenv("SERVAT_API_TOKEN", ""),
            poll_interval_sec=float(os.getenv("SERVAT_POLL_INTERVAL", "0.5")),
            burst_interval_sec=float(os.getenv("SERVAT_BURST_INTERVAL", "1.0")),
            max_burst_frames=int(os.getenv("SERVAT_MAX_BURST_FRAMES", "12")),
            luma_open_threshold=float(os.getenv("SERVAT_LUMA_OPEN", "45.0")),
            luma_close_threshold=float(os.getenv("SERVAT_LUMA_CLOSE", "25.0")),
            max_stored_events=int(os.getenv("SERVAT_MAX_EVENTS", "100")),
            vlm_endpoint=os.getenv("SERVAT_VLM_ENDPOINT", ""),
            vlm_api_key=os.getenv("SERVAT_VLM_API_KEY", ""),
            vlm_model=os.getenv("SERVAT_VLM_MODEL", ""),
            vlm_timeout_sec=float(os.getenv("SERVAT_VLM_TIMEOUT", "30.0")),
            enable_mdns=os.getenv("SERVAT_MDNS", "1").lower() not in ("0", "false", "no"),
        )
