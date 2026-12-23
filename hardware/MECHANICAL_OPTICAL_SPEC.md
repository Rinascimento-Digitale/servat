# Mechanical, Thermal & Optical Design Specification

## 1. Camera Placement (Fixed Frame vs. Moving Door)

Modern smart refrigerators use two main placements:
- **Door-mounted (e.g., Bosch Home Connect):** straight-on view of shelves, but requires flexing cables across the hinge and fighting door bins for clearance.
- **Upper fixed-frame (e.g., Samsung Bespoke AI Vision Inside):** mounted on the top ceiling/lintel of the fixed refrigerator cabinet, angled downward.

Servat adopts the **upper fixed-frame** placement because:
- The flat USB cable never bends after installation.
- Door bins never obstruct the lens while the door is open.
- It captures both the **insertion/removal motion** as items cross the threshold and a **wide top-down shelf overview** just before the door closes.

### Recommended Geometry (Primary Camera `CAM1`)
- **Position:** Centered on the upper interior ceiling/front lip, 20–40 mm behind the gasket plane.
- **Tilt Angle:** **35° downward** from horizontal (built directly into `servat_cam_mount.stl`).
- **Lens Field of View:** **150°–160° diagonal** (M12 1.7–2.1 mm focal length on 1/2.8" or 1/3" sensor).
- **Focus:** Fixed hyperfocal focus tuned for **25 cm – 90 cm** (shelf depth range).

### Optional Secondary Camera (`CAM2`)
For tall European fridge-freezers (> 120 cm fridge cavity height), add `CAM2` on the left or right **fixed side wall** at mid-height (~50% of cavity height), angled 20° inward, connected to the nano USB hub inside `CAM1` so only **one** flat ribbon crosses the door seal.

## 2. Gasket Routing & Thermal Seal

- **Maximum ribbon thickness:** `<= 0.5 mm` (standard 4-conductor FPC USB 2.0 ribbon).
- **Routing zone:** Top horizontal edge, near the latch side or center, away from the hinge pinch point.
- **Verification:** Close the door on a strip of standard 80 g/m² printer paper right next to the ribbon; the paper should resist pulling out smoothly, confirming no air gap or frost risk.

## 3. Condensation & Cold Reliability

- **No high-power electronics inside:** CPU, Wi-Fi radio, and voltage regulator stay outside in the top hub (`servat_hub_case.stl`). Only the low-power UVC camera (~120–180 mA active, suspended when idle) sits inside at 2–6 °C.
- **Sealed housing:** `servat_cam_mount.stl` encloses the camera PCB with a rear strain-relief slot sealed with a small dab of neutral-cure silicone.
- **Anti-fog lens:** Avoid touching the M12 front element; pair with a thin anti-fog coated window or apply a thin optical anti-fog film during assembly.

## 4. 3D-Printed Enclosures

Run `python3 hardware/enclosure/generate_cases.py` to regenerate both printable STL files:
- `hardware/enclosure/servat_hub_case.stl` — External hub enclosure (74 × 38 × 18 mm) for Raspberry Pi Zero 2 W with USB-C power slot, flat-ribbon exit slot, and ventilation fins.
- `hardware/enclosure/servat_cam_mount.stl` — Internal 35°-tilted camera pod (46 × 42 × 28 mm) with flat top surface for 3M VHB tape and M12 lens cutout.

Recommended print settings: **PETG**, 0.20 mm layer height, 3 perimeters, 20% gyroid infill, no supports required.
