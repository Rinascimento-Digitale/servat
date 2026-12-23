# Servat

**Open-hardware retrofit camera kit to turn any refrigerator into a local-first smart fridge.**

Servat brings internal vision and entry/exit inventory tracking to existing refrigerators without drilling, batteries inside the cold compartment, or proprietary cloud lock-in.

Inspired by modern flagship refrigerators, Servat uses a **split architecture**:
- **External Hub (outside, on top of the fridge):** low-cost mini-Linux board (e.g. Orange Pi Zero 2W or Luckfox Pico Ultra W; V2 roadmap: ESP32-S3 USB-UVC Host) powered via USB-C from the existing wall outlet, with unobstructed Wi-Fi and zero heat inside the fridge.
- **Ultra-thin Flat USB Ribbon (< 0.5 mm):** routes cleanly under the top magnetic door seal without breaking the thermal seal or flexing on the moving door.
- **Internal Camera Pod (mounted on the fixed upper frame):** wide-angle (140°–160°) USB UVC camera tilted downward across the shelves, with optional second side-shelf camera over the same USB bus, ambient light door detection, and anti-fog enclosure.

## How It Works

1. **Door-Open Burst + Closing Snapshot:** detects door openings (via internal fridge light delta or optional Hall/reed sensor), captures a short keyframe burst while items are placed or removed (solving the "second-row occlusion" problem), and saves a clean snapshot as the door closes.
2. **Local-First Home Assistant Integration:** exposes a local HTTP/JSON + MJPEG/JPEG API with mDNS auto-discovery (`_servat._tcp.local.`), zero MQTT broker required.
3. **Pluggable Vision Inventory (Optional):** works out of the box as a pure photo/snapshot viewer, or connects to any OpenAI-compatible Vision-Language Model (local Ollama / `llama.cpp` or cloud API) to track added/removed items and maintain a live inventory.

## Repository Layout

- [`hardware/`](hardware/) — Prototype BOM, mechanical & optical placement guide, and 3D-printable enclosure/mount STLs (`CERN-OHL-S-2.0`).
- [`device/`](device/) — Lightweight Python daemon for the external hub (V4L2/UVC multi-camera capture, `demo` backend, door-event burst detector, SQLite inventory, OpenAI-compatible VLM client, local HTTP API + mobile web UI, systemd unit, and unit tests).
- [`ha-integration/`](ha-integration/) — Local Home Assistant custom integration (`camera`, `binary_sensor`, `sensor`, `button`) with Zeroconf discovery.
- [`docs/`](docs/) — Split-hardware architecture, thermal/condensation design notes, and EU CE / CRA / privacy compliance checklist.

## Quickstart

### 1. Run the Device Daemon in Demo Mode (no camera required)
```bash
cd device
python3 -m servat_device --demo --port 8088
# Open http://localhost:8088
```

### 2. Run Automated Tests
```bash
pytest device/tests ha-integration/tests
```

### 3. Build the Retrofit Prototype
See [`hardware/PROTOTYPE_BOM.md`](hardware/PROTOTYPE_BOM.md) and [`hardware/MECHANICAL_OPTICAL_SPEC.md`](hardware/MECHANICAL_OPTICAL_SPEC.md).

## License

- Software (`device/`, `ha-integration/`): **Apache-2.0**
- Hardware (`hardware/`): **CERN-OHL-S v2** (Strongly Reciprocal Open Hardware License)
