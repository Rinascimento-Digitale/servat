# Servat Prototype BOM (V1 — Split Mini-Linux + Flat USB UVC)

Target prototype cost: **~38–48 EUR** (off-the-shelf components, zero custom PCB required for V1).

## Core Kit (1 Camera — Upper Fixed Frame)

| Ref | Component | Spec / Notes | Qty | Est. Cost (EUR) |
|-----|-----------|--------------|-----|-----------------|
| U1 | **External Hub SBC** | Raspberry Pi Zero 2 W (or Radxa Zero 3W), Wi-Fi 2.4 GHz (`dtoverlay=disable-bt`) | 1 | 18.00 |
| M1 | **microSD Card** | 32 GB High-Endurance (A1/U1) for OS + bounded snapshot ring | 1 | 6.00 |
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

## Assembly Notes

1. **Disable Bluetooth on the SBC** (`dtoverlay=disable-bt` in `/boot/firmware/config.txt` on Raspberry Pi OS) to match the Wi-Fi-only compliance profile and reduce idle power.
2. **Route the flat cable once** over the top-front edge of the refrigerator cabinet (fixed frame, NOT on the hinge side and NOT onto the moving door). Verify the magnetic gasket closes flush with the paper-strip pull test.
3. **Degrease the inner upper frame with isopropyl alcohol** and let it dry before applying 3M VHB tape; press firmly for 30 seconds.
4. **Apply silicone conformal coating** (leaving the lens thread and USB connector masked) on the internal UVC PCB to protect against humidity and condensation.
