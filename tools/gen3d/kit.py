"""HEXFORGE — the actual product content: 7 modular pieces + 6 props."""

from __future__ import annotations

import numpy as np

from .mesh import Mesh, box, cylinder, greebled_panel


def _rot_z(mesh: Mesh, deg: float) -> Mesh:
    a = np.radians(deg)
    c, s = float(np.cos(a)), float(np.sin(a))
    out = Mesh()
    out.positions = [(x * c - y * s, x * s + y * c, z) for x, y, z in mesh.positions]
    out.normals = [(nx * c - ny * s, nx * s + ny * c, nz) for nx, ny, nz in mesh.normals]
    out.uvs = list(mesh.uvs)
    out.indices = list(mesh.indices)
    return out


def _rot_x(mesh: Mesh, deg: float) -> Mesh:
    a = np.radians(deg)
    c, s = float(np.cos(a)), float(np.sin(a))
    out = Mesh()
    out.positions = [(x, y * c - z * s, y * s + z * c) for x, y, z in mesh.positions]
    out.normals = [(nx, ny * c - nz * s, ny * s + nz * c) for nx, ny, nz in mesh.normals]
    out.uvs = list(mesh.uvs)
    out.indices = list(mesh.indices)
    return out


def _rot_y(mesh: Mesh, deg: float) -> Mesh:
    a = np.radians(deg)
    c, s = float(np.cos(a)), float(np.sin(a))
    out = Mesh()
    out.positions = [(x * c + z * s, y, -x * s + z * c) for x, y, z in mesh.positions]
    out.normals = [(nx * c + nz * s, ny, -nx * s + nz * c) for nx, ny, nz in mesh.normals]
    out.uvs = list(mesh.uvs)
    out.indices = list(mesh.indices)
    return out


def _wall_frame(open_w: float, open_h: float, open_y: float,
                wall_w: float = 2.0, wall_h: float = 2.4, t: float = 0.15) -> Mesh:
    """Wall with a rectangular opening (window/door) built from 4 boxes."""
    side_w = (wall_w - open_w) / 2
    bottom_h = (open_y - open_h / 2) + wall_h / 2
    top_h = wall_h / 2 - (open_y + open_h / 2)
    parts = [
        box(side_w, wall_h, t).transformed(translate=(-(open_w + side_w) / 2, 0, 0)),
        box(side_w, wall_h, t).transformed(translate=((open_w + side_w) / 2, 0, 0)),
    ]
    if bottom_h > 0.01:
        parts.append(box(open_w, bottom_h, t)
                     .transformed(translate=(0, -wall_h / 2 + bottom_h / 2, 0)))
    if top_h > 0.01:
        parts.append(box(open_w, top_h, t)
                     .transformed(translate=(0, wall_h / 2 - top_h / 2, 0)))
    acc = parts[0]
    for p in parts[1:]:
        acc = acc.merged_with(p)
    return acc


def build_kit() -> list[tuple[str, Mesh]]:
    """13 game-ready, grid-snapped models (2 m module)."""
    pieces: list[tuple[str, Mesh]] = [
        ("wall_straight", greebled_panel(2.0, 2.4, 0.15, strips=5, seed=11)),
        ("wall_window", _wall_frame(1.0, 0.9, 1.5)),
        ("wall_door", _wall_frame(1.0, 2.0, 1.0)),
        # L-corner: panel along X + panel along Z meeting at (-1, 0)
        ("wall_corner",
         greebled_panel(2.0, 2.4, 0.15, strips=3, seed=12).merged_with(
             _rot_y(greebled_panel(2.0, 2.4, 0.15, strips=3, seed=13), 90)
             .transformed(translate=(-0.925, 0, 0)))),
        ("floor_tile", box(2.0, 0.12, 2.0)),
        ("ceiling_tile", box(2.0, 0.10, 2.0)),
        ("pillar",
         box(0.35, 2.4, 0.35)
         .merged_with(box(0.5, 0.12, 0.5).transformed(translate=(0, -1.14, 0)))
         .merged_with(box(0.5, 0.12, 0.5).transformed(translate=(0, 1.14, 0)))),
    ]
    props: list[tuple[str, Mesh]] = [
        ("crate",
         box(0.9, 0.9, 0.9)
         .merged_with(box(0.96, 0.10, 0.96).transformed(translate=(0, 0.40, 0)))
         .merged_with(box(0.96, 0.10, 0.96).transformed(translate=(0, -0.40, 0)))),
        ("barrel", cylinder(0.35, 0.95, 20)),
        ("pipe_straight", _rot_z(cylinder(0.12, 2.2, 14), 90)),
        ("console",
         box(0.9, 0.7, 0.5).merged_with(
             _rot_x(box(0.8, 0.5, 0.06), -25)
             .transformed(translate=(0, 0.55, -0.12)))),
        ("light_strip", box(1.6, 0.10, 0.14)),
        ("airlock_door",
         box(1.5, 2.3, 0.28).merged_with(
             _rot_x(cylinder(0.32, 0.34, 20), 90)
             .transformed(translate=(0, 0.55, 0)))),
    ]
    return pieces + props
