# Servat

**Open-hardware retrofit camera kit to turn any refrigerator into a local-first smart fridge.**

Servat brings internal vision and entry/exit inventory tracking to existing refrigerators without drilling, batteries inside the cold compartment, microSD cards, or proprietary cloud lock-in.

Inspired by modern flagship refrigerators, Servat uses a **split fixed-frame architecture**:
- **External Hub (outside, on top of the fridge):** **ESP32-S3-N16R8** (16 MB Flash + 8 MB Octal PSRAM, native USB Host UVC, Wi-Fi-only with BLE disabled) powered via USB-C from the existing wall outlet — < 8 EUR hub BOM, instant boot, unobstructed Wi-Fi, and zero heat inside the fridge.
- **Ultra-thin Flat USB Ribbon (<= 0.5 mm):** routes once under the top magnetic door seal without breaking the thermal seal or flexing on the moving door.
- **Internal Camera Pod (mounted on the fixed upper frame):** wide-angle (150°–160°) Full-Speed MJPEG USB UVC camera tilted 35° downward across the shelves, hardware light/Hall door trigger, optional 2nd mid-shelf camera alternated via an `FSUSB30` USB mux, and anti-fog enclosure.

## How It Works

1. **Door-Open Burst (in 8 MB PSRAM) + Closing Snapshot:** detects door openings via hardware LDR/Hall trigger, captures a bounded 1 fps MJPEG burst while items are placed or removed (solving "second-row occlusion"), and commits the cleanest pre-close snapshot.
2. **Local-First Home Assistant Integration:** exposes a local HTTP/JSON + JPEG API with mDNS auto-discovery (`_servat._tcp.local.`), zero MQTT broker required.
3. **Pluggable Vision Inventory (Optional):** works out of the box as a pure local snapshot viewer, or forwards keyframes to any OpenAI-compatible Vision-Language Model (local Ollama / `llama.cpp` or cloud API) to track added/removed items.

## Repository Layout

- [`hardware/`](hardware/) — Prototype BOM (~22–28 EUR), mechanical & optical placement spec, and 3D-printable enclosure/mount STLs (`CERN-OHL-S-2.0`).
- [`firmware/`](firmware/) — Primary **ESP32-S3** C++17 firmware (PlatformIO): `servat_core` (`DoorBurstController` + PSRAM `FrameRing`), Wi-Fi-only Captive Portal provisioning, local HTTP API + mDNS `_servat._tcp.local.`, and `native` Unity unit tests.
- [`device/`](device/) — Optional Python daemon & hardware-free `demo` simulator (same HTTP API, SQLite inventory, V4L2/UVC multi-camera, OpenAI-compatible VLM client) for Linux SBCs or local testing.
- [`ha-integration/`](ha-integration/) — Local Home Assistant custom integration (`camera`, `binary_sensor`, `sensor`, `button`) with Zeroconf discovery.
- [`docs/`](docs/) — Split-hardware architecture, thermal/condensation notes, and EU RED / CRA / privacy compliance checklist.

## Quickstart

### 1. Run Firmware Native Unit Tests (no hardware required)
```bash
cd firmware
pio test -e native
```

### 2. Build ESP32-S3 Firmware
```bash
cd firmware
pio run -e esp32s3
```

### 3. Run Python Demo Simulator & Integration Tests
```bash
pytest -v
# Or start the interactive demo hub:
cd device && python3 -m servat_device --demo --port 8088
```

## License

- Software (`firmware/`, `device/`, `ha-integration/`): **Apache-2.0**
- Hardware (`hardware/`): **CERN-OHL-S v2** (Strongly Reciprocal Open Hardware License)
