# Servat Architecture

## Design Philosophy

Commercial standalone battery-powered fridge cameras repeatedly fail for four physical reasons:
1. **Faraday cage:** metal refrigerator cabinets attenuate Wi-Fi severely when the door is closed.
2. **Cold batteries:** standard Li-Ion cells lose capacity rapidly at 2–6 °C.
3. **Door cable fatigue:** mounting wired cameras on the moving door stresses cables across thousands of open/close cycles.
4. **Static occlusion:** a single closed-door snapshot only shows the front row of items.

Servat solves all four with a **split fixed-frame architecture**:

```
   ┌────────────────────────────────────────────────────────────┐
   │  OUTSIDE (Top of Fridge) — Servat External Hub             │
   │  • Mini-Linux SBC (Orange Pi Zero 2W / Luckfox Pico Ultra W)│
   │  • USB-C 5V wall power (no batteries)                      │
   │  • Wi-Fi only (unobstructed RF, BLE disabled)              │
   │  • Local HTTP API + Web UI + mDNS (_servat._tcp.local.)    │
   └─────────────────────────────┬──────────────────────────────┘
                                 │
          Ultra-thin Flat USB 2.0 FPC Ribbon (< 0.5 mm)
          routed once under the upper magnetic door seal
                                 │
   ┌─────────────────────────────▼──────────────────────────────┐
   │  INSIDE (Fixed Upper Frame) — Servat Camera Pod            │
   │  • Wide-angle 150°–160° USB UVC camera tilted ~35° down    │
   │  • Ambient light door trigger (or optional Hall/reed)      │
   │  • Optional 2nd USB UVC camera on mid-side wall via hub    │
   │  • Sealed anti-fog housing, mounted with cold-rated VHB    │
   └────────────────────────────────────────────────────────────┘
                                 │
          ┌──────────────────────┴───────────────────────┐
          │ Local LAN (HTTP/JSON + JPEG, mDNS)           │ Optional VLM API
          ▼                                              ▼
   ┌──────────────────┐                      ┌───────────────────────────┐
   │  Home Assistant  │                      │ OpenAI-Compatible VLM     │
   │ (custom_comp.)   │                      │ (Local Ollama/llama.cpp   │
   └──────────────────┘                      │  or Cloud API)            │
                                             └───────────────────────────┘
```

## Capture Strategy (Entry/Exit Burst + Closing Snapshot)

1. **Idle (Door Closed):** the hub sleeps between lightweight brightness checks (or waits on a GPIO Hall/reed interrupt). Zero continuous recording.
2. **Door Opened:** as soon as internal fridge illumination rises above threshold (or the door switch opens), Servat enters an active session and captures keyframes at a configurable cadence (default: every 1.0 s, capped at e.g. 12 frames).
3. **Door Closed:** when light drops / switch closes, Servat selects the sharpest full-shelf snapshot (from just before full closure) and optionally submits the entry/exit keyframes + final snapshot to a Vision-Language Model to compute inventory diffs (`added`, `removed`, `items`).

## Software Components

- **`device/servat_device/camera.py`**: `CameraBackend` abstraction with `V4L2FfmpegCamera` (standard Linux UVC devices `/dev/video*`, multi-camera capable) and `DemoCamera` (synthetic JPEG frames for CI and hardware-free testing).
- **`device/servat_device/door_monitor.py`**: state machine (`closed` -> `open` -> `closed`) driven by frame luma deltas or external sensor triggers, producing structured `DoorEvent` sessions.
- **`device/servat_device/inventory.py`**: SQLite persistence (`events`, `inventory_items`) and pluggable `VisionAnalyzer` (`NoopAnalyzer` by default, `OpenAICompatibleVLMAnalyzer` for local or remote multimodal models).
- **`device/servat_device/server.py`**: local HTTP/JSON API + embedded mobile-first web dashboard + optional Zeroconf `_servat._tcp.local.` advertisement.
- **`ha-integration/custom_components/servat/`**: Home Assistant integration exposing `camera.servat_fridge`, `binary_sensor.servat_door`, `sensor.servat_inventory`, and `button.servat_capture`.
