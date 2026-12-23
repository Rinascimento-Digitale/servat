# Servat Compliance & Privacy Checklist (EU)

This document tracks the regulatory, safety, and privacy requirements for turning the Servat prototype into a CE-marked consumer retrofit kit in the European Union.

## 1. Radio Equipment Directive (RED 2014/53/EU & EN 18031-1)

- **Wi-Fi Only (Zero Bluetooth/BLE):** Bluetooth/BLE is disabled in firmware (`btStop()` on ESP32-S3) and omitted from product claims. This avoids the Bluetooth SIG qualification fee and narrows RF testing scope to 2.4 GHz Wi-Fi only.
- **Pre-certified Radio Module:** Using an Espressif pre-certified `ESP32-S3-WROOM-1-N16R8` module simplifies RED RF testing (EN 300 328), while EMC (EN 55032 / EN 55035) must still be verified on the assembled kit including the flat USB ribbon cable.
- **EN 18031-1 Cybersecurity:**
  - Unique per-device provisioning WPA2 key (QR label) and optional API token (no default shared passwords).
  - ESP32-S3 Secure Boot v2 + Flash Encryption + signed OTA updates on consumer CE units, with an unlocked Maker / Dev Kit edition for self-builders.
  - Local-only operation by default; no mandatory outbound telemetry.

## 2. Cyber Resilience Act (CRA — Regulation (EU) 2024/2847)

- Consumer-shipped units must maintain a documented vulnerability disclosure policy, SBOM, and security update window.
- A separate **Maker / Dev Kit** edition remains unlocked for self-builders running custom Linux images or Home Assistant add-ons.

## 3. Food-Contact & Thermal Safety

- The internal camera pod is mounted on the upper structural frame **away from direct food contact**, using food-safe / inert ABS or PETG housing and cold-rated acrylic adhesive (3M VHB).
- Power inside the refrigerator is strictly **SELV 5V DC** (current-limited via USB port protection, < 500 mA per camera pod).
- Flat ribbon cable thickness is kept **<= 0.5 mm** so the refrigerator's magnetic door gasket seals cleanly without inducing frost buildup or compressor overwork.

## 4. Privacy by Design (GDPR-Friendly)

- **100% Local Default:** Images stay on the external hub's local storage and are served only over the user's LAN (and Home Assistant).
- **Opt-In Vision AI:** External/cloud VLM endpoints are disabled by default. Users can run a fully local VLM (e.g. Ollama or `llama.cpp` on a home server) or keep Servat in pure snapshot mode.
- **Bounded Retention:** Old burst frames are automatically pruned by retention policy so storage does not grow unbounded.
