# Servat Prototype BOM (V1 — Split ESP32-S3 USB-UVC Host)

Target prototype cost: **~22–28 EUR** (total kit, zero batteries, zero microSD card).
Target series-production hub BOM: **< 8 EUR**.

## Core Kit (1 Camera — Upper Fixed Frame)

| Ref | Component | Spec / Notes | Qty | Est. Cost (EUR) |
|-----|-----------|--------------|-----|-----------------|
| U1 | **External Hub MCU** | **ESP32-S3-N16R8** DevKit (16 MB Flash + 8 MB Octal PSRAM, native USB OTG Full-Speed Host on GPIO19/20, Wi-Fi 2.4 GHz, BLE disabled via `btStop()`) | 1 | 6.50 |
| P1 | **Power Supply** | 5V 2A USB-C wall adapter + cable (uses existing wall outlet behind fridge) | 1 | 4.50 |
| C1 | **Flat USB 2.0 Ribbon Cable** | Ultra-thin FPC flat USB cable (<= 0.5 mm thick, 1.0–1.5 m, 4-wire 5V/GND/D+/D-) routed once under the upper magnetic seal | 1 | 4.50 |
| CAM1 | **Internal Wide-Angle UVC Camera** | **Full-Speed MJPEG** compatible USB UVC mini camera module (32×32 mm, e.g. OV2640 / OV2710 UVC FS) with 150°–160° M12 wide-angle lens | 1 | 9.50 |
| S1 | **Door Light / Hall Sensor** | Photodiode/LDR (GPIO4 ADC) or Hall/reed switch (GPIO5) to trigger burst without decoding frames in idle | 1 | 0.50 |
| A1 | **Cold-Rated Mounting Tape** | 3M VHB 4950 / 5952 acrylic foam tape (rated down to -30 °C) | 2 strips | 1.50 |
| E1 | **3D-Printed External Hub Case** | PETG/ABS (`hardware/enclosure/servat_hub_case.stl`) + optional bottom neodymium magnets | 1 | 1.00 |
| E2 | **3D-Printed Internal Camera Pod** | Food-adjacent PETG (`hardware/enclosure/servat_cam_mount.stl`), 35° downward tilt | 1 | 0.80 |

## Optional Expansion (2nd Camera for Tall Refrigerators)

| Ref | Component | Spec / Notes | Qty | Est. Cost (EUR) |
|-----|-----------|--------------|-----|-----------------|
| M1 | **USB Analog Switch (Mux)** | `FSUSB30` / `TS3USB221` (controlled by `GPIO10`) to alternate between `CAM1` and `CAM2` on ESP32-S3's single Full-Speed USB host port | 1 | 0.40 |
| CAM2 | **Secondary Mid-Shelf UVC Camera** | Same Full-Speed MJPEG wide-angle USB UVC module mounted on the mid-height fixed side wall | 1 | 9.50 |
| L1 | **Anti-Fog Protective Window** | Thin polycarbonate/glass window with hydrophobic/anti-fog coating in front of M12 lens | 1 | 1.00 |

## Alternative Hub Option (Linux SBC)

If you already own a Linux SBC (e.g. Orange Pi Zero 2W, Luckfox Pico Ultra W, or Raspberry Pi Zero 2 W) or want High-Speed dual-USB cameras simultaneously, run the Python daemon in [`device/`](../device/) — it exposes the exact same HTTP/JSON API and Home Assistant integration.

## Assembly Notes

1. **Camera compatibility check:** ESP32-S3 USB OTG runs at **Full-Speed (12 Mbps)**, which comfortably handles 1–5 fps MJPEG at 720p (60–80 KB/frame; > 80 burst frames fit in 8 MB PSRAM). Verify your UVC camera supports Full-Speed MJPEG descriptors rather than High-Speed-only isochronous transfers.
2. **Route the flat cable once** over the top-front edge of the refrigerator cabinet (fixed frame, NOT on the moving door). Verify the magnetic gasket closes flush with the paper-strip pull test.
3. **Degrease the inner upper frame with isopropyl alcohol** and let it dry before applying 3M VHB tape; press firmly for 30 seconds.
4. **Apply silicone conformal coating** (masking lens and USB connector) on the internal UVC PCB against condensation.
