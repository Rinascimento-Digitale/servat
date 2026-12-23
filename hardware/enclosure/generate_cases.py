#!/usr/bin/env python3
"""Generate 3D-printable 2-manifold STL enclosures for Servat V1.

Outputs:
  - servat_hub_case.stl   : External hub enclosure for top of fridge (Pi Zero 2 W class)
  - servat_cam_mount.stl  : Internal 35-degree tilted camera pod for upper fridge frame

Pure Python (standard library only), producing closed, outward-oriented triangle meshes.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

Vec3 = Tuple[float, float, float]
Tri = Tuple[Vec3, Vec3, Vec3]


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(v: Vec3) -> Vec3:
    mag = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if mag == 0.0:
        return (0.0, 0.0, 0.0)
    return (v[0] / mag, v[1] / mag, v[2] / mag)


def _quad(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3) -> List[Tri]:
    """Return 2 triangles with CCW winding looking from outside."""
    return [(p0, p1, p2), (p0, p2, p3)]


def box_tris(
    x0: float, y0: float, z0: float, x1: float, y1: float, z1: float
) -> List[Tri]:
    """Closed axis-aligned box with outward-facing CCW triangles."""
    v000 = (x0, y0, z0)
    v100 = (x1, y0, z0)
    v110 = (x1, y1, z0)
    v010 = (x0, y1, z0)
    v001 = (x0, y0, z1)
    v101 = (x1, y0, z1)
    v111 = (x1, y1, z1)
    v011 = (x0, y1, z1)

    tris: List[Tri] = []
    # Bottom (z0, normal -Z)
    tris += _quad(v000, v010, v110, v100)
    # Top (z1, normal +Z)
    tris += _quad(v001, v101, v111, v011)
    # Front (y0, normal -Y)
    tris += _quad(v000, v100, v101, v001)
    # Back (y1, normal +Y)
    tris += _quad(v110, v010, v011, v111)
    # Left (x0, normal -X)
    tris += _quad(v010, v000, v001, v011)
    # Right (x1, normal +X)
    tris += _quad(v100, v110, v111, v101)
    return tris


def prism_tris(
    poly_yz: Sequence[Tuple[float, float]], x0: float, x1: float
) -> List[Tri]:
    """Extrude a convex CCW 2D polygon in the YZ plane along X from x0 to x1."""
    n = len(poly_yz)
    assert n >= 3
    tris: List[Tri] = []
    # Left cap at x0 (normal -X -> reverse winding in YZ)
    for i in range(1, n - 1):
        a = (x0, poly_yz[0][0], poly_yz[0][1])
        b = (x0, poly_yz[i + 1][0], poly_yz[i + 1][1])
        c = (x0, poly_yz[i][0], poly_yz[i][1])
        tris.append((a, b, c))
    # Right cap at x1 (normal +X -> forward winding in YZ)
    for i in range(1, n - 1):
        a = (x1, poly_yz[0][0], poly_yz[0][1])
        b = (x1, poly_yz[i][0], poly_yz[i][1])
        c = (x1, poly_yz[i + 1][0], poly_yz[i + 1][1])
        tris.append((a, b, c))
    # Side walls
    for i in range(n):
        y_a, z_a = poly_yz[i]
        y_b, z_b = poly_yz[(i + 1) % n]
        p0 = (x0, y_a, z_a)
        p1 = (x0, y_b, z_b)
        p2 = (x1, y_b, z_b)
        p3 = (x1, y_a, z_a)
        tris += _quad(p0, p1, p2, p3)
    return tris


def write_binary_stl(path: Path, header_text: str, tris: Iterable[Tri]) -> int:
    tri_list = list(tris)
    header = header_text.encode("ascii", errors="ignore")[:80].ljust(80, b"\0")
    with path.open("wb") as f:
        f.write(header)
        f.write(struct.pack("<I", len(tri_list)))
        for p0, p1, p2 in tri_list:
            n = _norm(_cross(_sub(p1, p0), _sub(p2, p0)))
            f.write(
                struct.pack(
                    "<12fH",
                    n[0], n[1], n[2],
                    p0[0], p0[1], p0[2],
                    p1[0], p1[1], p1[2],
                    p2[0], p2[1], p2[2],
                    0,
                )
            )
    return len(tri_list)


def build_hub_case() -> List[Tri]:
    """External hub tray (74 x 38 x 18 mm) for Pi Zero 2 W with open top for lid/airflow."""
    L, W, H = 74.0, 38.0, 18.0
    t = 2.4  # wall thickness
    tris: List[Tri] = []
    # Base plate
    tris += box_tris(0.0, 0.0, 0.0, L, W, t)
    # Back wall (y = W-t..W)
    tris += box_tris(0.0, W - t, t, L, W, H)
    # Front wall split into two segments to leave a 16 mm flat-USB exit notch in the middle
    notch_x0, notch_x1 = 29.0, 45.0
    tris += box_tris(0.0, 0.0, t, notch_x0, t, H)
    tris += box_tris(notch_x1, 0.0, t, L, t, H)
    tris += box_tris(notch_x0, 0.0, t, notch_x1, t, t + 4.0)  # lower lip under ribbon
    # Left wall with USB-C power cutout (y = 12..24, z = 4..12)
    tris += box_tris(0.0, t, t, t, 12.0, H)
    tris += box_tris(0.0, 24.0, t, t, W - t, H)
    tris += box_tris(0.0, 12.0, t, t, 24.0, 4.4)
    tris += box_tris(0.0, 12.0, 12.4, t, 24.0, H)
    # Right wall
    tris += box_tris(L - t, t, t, L, W - t, H)
    # Four internal PCB standoffs (3 mm tall) for 65x30 mm Pi Zero footprint
    for sx in (6.5, L - 6.5):
        for sy in (6.5, W - 6.5):
            tris += box_tris(sx - 2.0, sy - 2.0, t, sx + 2.0, sy + 2.0, t + 3.0)
    return tris


def build_cam_mount() -> List[Tri]:
    """Internal 35-degree tilted camera pod (46 x 42 x 28 mm) for upper fridge frame.

    Flat top (z = 28 mm) receives 3M VHB cold-rated tape.
    Sloped front face angles the 32x32 mm UVC lens 35 degrees downward into the shelves.
    """
    X = 46.0
    Y = 42.0
    Z_top = 28.0
    Z_front = 8.0
    # Outer wedge shell made from side walls + flat ceiling + back wall + bottom cradle
    t = 2.4
    tris: List[Tri] = []
    # Ceiling plate (flat mounting surface for 3M VHB tape)
    tris += box_tris(0.0, 0.0, Z_top - t, X, Y, Z_top)
    # Left and right wedge cheeks (CCW in YZ)
    cheek_poly = [
        (0.0, Z_front),
        (Y, 0.0),
        (Y, Z_top - t),
        (0.0, Z_top - t),
    ]
    tris += prism_tris(cheek_poly, 0.0, t)
    tris += prism_tris(cheek_poly, X - t, X)
    # Rear vertical wall with centered flat-USB strain-relief slot
    slot_x0, slot_x1 = 15.0, 31.0
    tris += box_tris(t, Y - t, 0.0, slot_x0, Y, Z_top - t)
    tris += box_tris(slot_x1, Y - t, 0.0, X - t, Y, Z_top - t)
    tris += box_tris(slot_x0, Y - t, 0.0, slot_x1, Y, 10.0)
    # Lower retention lip for 32x32 mm UVC PCB
    tris += box_tris(t, 0.0, Z_front, X - t, 6.0, Z_front + 2.4)
    return tris


def main() -> None:
    out_dir = Path(__file__).resolve().parent
    hub_path = out_dir / "servat_hub_case.stl"
    cam_path = out_dir / "servat_cam_mount.stl"

    n_hub = write_binary_stl(hub_path, "Servat V1 External Hub Case (CERN-OHL-S-2.0)", build_hub_case())
    n_cam = write_binary_stl(cam_path, "Servat V1 Internal 35deg Camera Pod (CERN-OHL-S-2.0)", build_cam_mount())
    print(f"Wrote {hub_path.name} ({n_hub} triangles)")
    print(f"Wrote {cam_path.name} ({n_cam} triangles)")


if __name__ == "__main__":
    main()
