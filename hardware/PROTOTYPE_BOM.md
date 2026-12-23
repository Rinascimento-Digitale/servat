# Servat Prototype BOM (V1 — Split Mini-Linux + Flat USB UVC)

Target prototype cost: **~35–42 EUR** (off-the-shelf components, zero custom PCB required for V1).

> **Note on Raspberry Pi Zero 2 W:** Although its nominal MSRP is ~18 EUR, real European street prices frequently hit **35–50 EUR** due to chronic stock shortages. V1 therefore targets **Orange Pi Zero 2W (1 GB)** or **Luckfox Pico Ultra W** (which also includes 8 GB eMMC, eliminating the microSD card). The Pi Zero 2 W remains software-compatible as an optional drop-in if you already own one.

## Core Kit (1 Camera — Upper Fixed Frame)

| Ref | Component | Spec / Notes | Qty | Est. Cost (EUR) |
|-----|-----------|--------------|-----|-----------------|
| U1 | **External Hub SBC** | **Orange Pi Zero 2W (1 GB)** (~18–22 EUR, 65×30 mm footprint, Debian/Armbian) or **Luckfox Pico Ultra W** (~20 EUR, RV1106 + Wi-Fi + 8 GB eMMC). Disable Bluetooth in software. | 1 | 20.00 |
| M1 | **microSD Card** | 16–32 GB High-Endurance (only needed for Orange Pi; **not needed** on Luckfox Pico Ultra W with onboard eMMC) | 0–1 | 0–5.00 |
| P1 | **Power Supply** | 5V 2.5A USB power adapter + right-angle cable (uses existing wall outlet behind fridge) | 1 | 5.00 |
| C1 | **Flat USB 2.0 Ribbon Cable** | Ultra-thin FPC flat USB 2.0 cable (<= 0.5 mm thick, 1.0–1.5 m, 4-wire 5V/GND/D+/D-) to pass under the upper magnetic seal | 1 | 4.50 |
| CAM1 | **Internal Wide-Angle UVC Camera** | OV2710 / IMX291 / GC2053 USB 2.0 UVC mini camera module (32×32 mm or 38×38 mm) with 150°–160° M12 wide-angle lens, low-light sensitive | 1 | 11.00 |
| A1 | **Cold-Rated Mounting Tape** | 3M VHB 4950 / 5952 acrylic foam tape (rated down to -30 °C, applied at room temp / wiped with IPA) | 2 strips | 1.50 |
| E1 | **3D-Printed External Hub Case** | PETG/ABS (`hardware/enclosure/servat_hub_case.stl`) + optional bottom neodymium magnets | 1 | 1.00 |
| E2 | **3D-Printed Internal Camera Pod** | Food-adjacent PETG (`hardware/enclosure/servat_cam_mount.stl`), 35° downward tilt + lens hood | 1 | 0.80 |

## Optional Expansion (2nd Camera & Hardware Door Trigger)

| Ref | Component | Spec / Notes | Qty | Est. Cost (EUR) |
|-----|-----------|--------------|-----|-----------------|
| H1 | **Nano 2-Port USB 2.0 Hub** | Tiny bare-PCB USB hub inside the upper pod to branch a second camera without a second gasket cable | 1 | 3.00 |
| CAM2 | **Secondary Mid-Shelf UVC Camera** | Same wide-angle USB UVC module mounted on the mid-height side wall for tall refrigerators | 1 | 11.00 |
| S1 | **Door Hall / Reed Sensor** | Optional magnetic reed switch wired to SBC GPIO (backup if internal fridge bulb is broken or slow) | 1 | 1.00 |
| L1 | **Anti-Fog Protective Window** | Thin polycarbonate/glass window with hydrophobic/anti-fog coating in front of M12 lens | 1 | 1.00 |

## Production Cost-Down Roadmap (V2 Custom PCB)

For series production as a consumer kit, replacing the Linux SBC with an **ESP32-S3-N16R8** (acting as a **USB Host UVC** controller via Espressif `usb_stream` + 8 MB PSRAM burst buffer) or a bare **Rockchip RV1106** SoM drops the external hub BOM below **10 EUR** while keeping the exact same flat-USB-to-UVC-camera split architecture.

## Assembly Notes

1. **Disable Bluetooth on the SBC** (`dtoverlay=disable-bt` in `/boot/firmware/config.txt` on Raspberry Pi OS) to match the Wi-Fi-only compliance profile and reduce idle power.
2. **Route the flat cable once** over the top-front edge of the refrigerator cabinet (fixed frame, NOT on the hinge side and NOT onto the moving door). Verify the magnetic gasket closes flush with the paper-strip pull test.
3. **Degrease the inner upper frame with isopropyl alcohol** and let it dry before applying 3M VHB tape; press firmly for 30 seconds.
4. **Apply silicone conformal coating** (leaving the lens thread and USB connector masked) on the internal UVC PCB to protect against humidity and condensation.
