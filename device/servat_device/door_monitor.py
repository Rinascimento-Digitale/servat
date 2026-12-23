"""Door-open burst and closing-snapshot state machine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from .camera import Frame


@dataclass
class DoorSessionResult:
    """Completed door open/close session with burst keyframes and final shelf snapshot."""

    opened_at: float
    closed_at: float
    burst_frames: List[Frame] = field(default_factory=list)
    final_snapshot: Optional[Frame] = None


class DoorMonitor:
    """Tracks fridge door state via frame luma hysteresis (or explicit sensor input).

    While the door is open, records a bounded burst of keyframes (entry/exit vision).
    When the door closes, emits a DoorSessionResult containing the burst and the
    cleanest pre-close full-shelf snapshot.
    """

    def __init__(
        self,
        luma_open_threshold: float = 45.0,
        luma_close_threshold: float = 25.0,
        burst_interval_sec: float = 1.0,
        max_burst_frames: int = 12,
    ) -> None:
        if luma_close_threshold >= luma_open_threshold:
            raise ValueError("luma_close_threshold must be < luma_open_threshold")
        self.luma_open_threshold = luma_open_threshold
        self.luma_close_threshold = luma_close_threshold
        self.burst_interval_sec = burst_interval_sec
        self.max_burst_frames = max_burst_frames

        self.is_open: bool = False
        self._opened_at: float = 0.0
        self._last_burst_ts: float = 0.0
        self._burst: List[Frame] = []
        self._last_bright_frame: Optional[Frame] = None

    def process_frame(
        self, frame: Frame, external_door_open: Optional[bool] = None
    ) -> Optional[DoorSessionResult]:
        """Feed a new frame; returns DoorSessionResult when a door-close completes."""
        now = frame.timestamp

        if external_door_open is not None:
            detected_open = external_door_open
        else:
            if not self.is_open:
                detected_open = frame.luma >= self.luma_open_threshold
            else:
                detected_open = frame.luma > self.luma_close_threshold

        if not self.is_open and detected_open:
            # Transition: closed -> open
            self.is_open = True
            self._opened_at = now
            self._burst = [frame]
            self._last_burst_ts = now
            self._last_bright_frame = frame
            return None

        if self.is_open and detected_open:
            # Door remains open: record bounded entry/exit burst keyframes
            self._last_bright_frame = frame
            if (
                len(self._burst) < self.max_burst_frames
                and (now - self._last_burst_ts) >= self.burst_interval_sec
            ):
                self._burst.append(frame)
                self._last_burst_ts = now
            return None

        if self.is_open and not detected_open:
            # Transition: open -> closed
            self.is_open = False
            final_snap = self._last_bright_frame or (self._burst[-1] if self._burst else frame)
            result = DoorSessionResult(
                opened_at=self._opened_at,
                closed_at=now,
                burst_frames=list(self._burst),
                final_snapshot=final_snap,
            )
            self._burst.clear()
            self._last_bright_frame = None
            return result

        return None
