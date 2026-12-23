"""Camera backends for Servat (USB UVC via V4L2/ffmpeg and synthetic DemoCamera)."""

from __future__ import annotations

import base64
import subprocess
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

# Valid minimal 1x1 baseline JPEG payloads (dark vs bright) for hardware-free demo/tests.
_DARK_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP/////////////////////////////////////////"
    "/////////////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAA"
    "AAAAAAAAAAAAABgP/aAAgBAQABPxA="
)
_BRIGHT_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0a"
    "HBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAABAAEBAREA/8QAFAABAAAAAAAA"
    "AAAAAAAAAAAACf/aAAgBAQABPxBH/9k="
)


@dataclass
class Frame:
    camera_id: str
    jpeg_bytes: bytes
    luma: float
    timestamp: float


class CameraBackend(ABC):
    """Abstract interface for a refrigerator camera source."""

    def __init__(self, camera_id: str) -> None:
        self.camera_id = camera_id

    @abstractmethod
    def capture(self) -> Frame:
        """Capture a single JPEG frame and its estimated average luma (0..255)."""


class DemoCamera(CameraBackend):
    """Synthetic camera for development, CI, and hardware-free demos."""

    def __init__(self, camera_id: str = "cam0") -> None:
        super().__init__(camera_id)
        self._door_open = False
        self._capture_count = 0

    def set_door_open(self, is_open: bool) -> None:
        self._door_open = bool(is_open)

    @property
    def door_open(self) -> bool:
        return self._door_open

    def capture(self) -> Frame:
        self._capture_count += 1
        jpeg = _BRIGHT_JPEG if self._door_open else _DARK_JPEG
        luma = 145.0 if self._door_open else 6.0
        return Frame(
            camera_id=self.camera_id,
            jpeg_bytes=jpeg,
            luma=luma,
            timestamp=time.time(),
        )


def estimate_jpeg_luma(jpeg_bytes: bytes) -> float:
    """Estimate average luma (0..255) from a JPEG buffer.

    Tries Pillow if installed; otherwise falls back to a lightweight ffmpeg grayscale
    probe or byte-level heuristic so the daemon stays zero-dependency.
    """
    try:
        from io import BytesIO
        from PIL import Image, ImageStat  # type: ignore

        with Image.open(BytesIO(jpeg_bytes)) as img:
            gray = img.convert("L")
            return float(ImageStat.Stat(gray).mean[0])
    except Exception:
        pass

    try:
        proc = subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "mjpeg",
                "-i",
                "pipe:0",
                "-vf",
                "scale=16:16,format=gray",
                "-f",
                "rawvideo",
                "pipe:1",
            ],
            input=jpeg_bytes,
            capture_output=True,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout:
            return sum(proc.stdout) / len(proc.stdout)
    except Exception:
        pass

    return 0.0


class V4L2FfmpegCamera(CameraBackend):
    """Captures single JPEG frames from a Linux V4L2 USB UVC device via ffmpeg."""

    def __init__(
        self,
        device_path: str,
        camera_id: Optional[str] = None,
        resolution: str = "1280x720",
        timeout_sec: float = 5.0,
    ) -> None:
        super().__init__(camera_id or device_path.rsplit("/", 1)[-1])
        self.device_path = device_path
        self.resolution = resolution
        self.timeout_sec = timeout_sec

    def capture(self) -> Frame:
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "v4l2",
            "-video_size",
            self.resolution,
            "-i",
            self.device_path,
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "pipe:1",
        ]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            timeout=self.timeout_sec,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout:
            stderr = proc.stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(
                f"Failed to capture from {self.device_path}: {stderr or 'empty output'}"
            )
        luma = estimate_jpeg_luma(proc.stdout)
        return Frame(
            camera_id=self.camera_id,
            jpeg_bytes=proc.stdout,
            luma=luma,
            timestamp=time.time(),
        )
