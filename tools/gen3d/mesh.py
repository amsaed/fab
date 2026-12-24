"""Low-poly mesh primitives and transforms (game-ready, grid-snapped)."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Mesh:
    """Indexed triangle mesh: positions (V,3), normals (V,3), uvs (V,2), indices (F,3)."""

    positions: list[tuple[float, float, float]] = field(default_factory=list)
    normals: list[tuple[float, float, float]] = field(default_factory=list)
    uvs: list[tuple[float, float]] = field(default_factory=list)
    indices: list[tuple[int, int, int]] = field(default_factory=list)

    def add_vertex(self, p, n, uv) -> int:
        self.positions.append((float(p[0]), float(p[1]), float(p[2])))
        self.normals.append((float(n[0]), float(n[1]), float(n[2])))
        self.uvs.append((float(uv[0]), float(uv[1])))
        return len(self.positions) - 1

    def add_tri(self, a: int, b: int, c: int) -> None:
        self.indices.append((a, b, c))

    def merged_with(self, other: "Mesh") -> "Mesh":
        out = Mesh()
        out.positions = self.positions + other.positions
        out.normals = self.normals + other.normals
        out.uvs = self.uvs + other.uvs
        off = len(self.positions)
        out.indices = (self.indices
                       + [(a + off, b + off, c + off) for a, b, c in other.indices])
        return out

    def transformed(self, scale=(1, 1, 1), translate=(0, 0, 0)) -> "Mesh":
        sx, sy, sz = scale
        tx, ty, tz = translate
        out = Mesh()
        out.positions = [(x * sx + tx, y * sy + ty, z * sz + tz)
                         for x, y, z in self.positions]
        inv = (1.0 / sx if sx else 1.0, 1.0 / sy if sy else 1.0, 1.0 / sz if sz else 1.0)
        out.normals = [(nx * inv[0], ny * inv[1], nz * inv[2]) for nx, ny, nz in self.normals]
        for nx, ny, nz in out.normals:
            ln = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0
            # normalize in place below
        out.normals = [(nx / ((nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0),
                        ny / ((nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0),
                        nz / ((nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0))
                       for nx, ny, nz in out.normals]
        out.uvs = list(self.uvs)
        out.indices = list(self.indices)
        return out

    @property
    def tris(self) -> int:
        return len(self.indices)


def box(width: float, height: float, depth: float, *, uvscale: float = 1.0) -> Mesh:
    """Axis-aligned box centered on origin, Y up. Chamfer-free plain box."""
    hx, hy, hz = width / 2, height / 2, depth / 2
    m = Mesh()
    # 6 faces, each with its own 4 vertices (correct normals + planar UVs)
    faces = [
        # (normal, 4 corners CCW seen from outside, uv axes)
        ((0, 0, 1),  [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        ((0, 0, -1), [(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)]),
        ((1, 0, 0),  [(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)]),
        ((-1, 0, 0), [(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)]),
        ((0, 1, 0),  [(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)]),
        ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
    ]
    for n, corners in faces:
        base = len(m.positions)
        uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
        for c, uv in zip(corners, uvs):
            m.add_vertex(c, n, (uv[0] * uvscale, uv[1] * uvscale))
        m.add_tri(base, base + 1, base + 2)
        m.add_tri(base, base + 2, base + 3)
    return m


def cylinder(radius: float, height: float, segments: int = 16, *,
             caps: bool = True) -> Mesh:
    m = Mesh()
    hy = height / 2
    for i in range(segments):
        a0 = 2 * np.pi * i / segments
        a1 = 2 * np.pi * (i + 1) / segments
        x0, z0 = radius * np.cos(a0), radius * np.sin(a0)
        x1, z1 = radius * np.cos(a1), radius * np.sin(a1)
        n0 = (np.cos(a0), 0.0, np.sin(a0))
        n1 = (np.cos(a1), 0.0, np.sin(a1))
        u0, u1 = i / segments, (i + 1) / segments
        # side quad
        b = len(m.positions)
        m.add_vertex((x0, -hy, z0), n0, (u0, 0))
        m.add_vertex((x1, -hy, z1), n1, (u1, 0))
        m.add_vertex((x1, hy, z1), n1, (u1, 1))
        m.add_vertex((x0, hy, z0), n0, (u0, 1))
        m.add_tri(b, b + 1, b + 2)
        m.add_tri(b, b + 2, b + 3)
        if caps:
            # top fan
            t = len(m.positions)
            m.add_vertex((0, hy, 0), (0, 1, 0), (0.5, 0.5))
            m.add_vertex((x0, hy, z0), (0, 1, 0), (0.5 + 0.5 * np.cos(a0), 0.5 + 0.5 * np.sin(a0)))
            m.add_vertex((x1, hy, z1), (0, 1, 0), (0.5 + 0.5 * np.cos(a1), 0.5 + 0.5 * np.sin(a1)))
            m.add_tri(t, t + 2, t + 1)
            # bottom fan
            btm = len(m.positions)
            m.add_vertex((0, -hy, 0), (0, -1, 0), (0.5, 0.5))
            m.add_vertex((x0, -hy, z0), (0, -1, 0), (0.5 + 0.5 * np.cos(a0), 0.5 + 0.5 * np.sin(a0)))
            m.add_vertex((x1, -hy, z1), (0, -1, 0), (0.5 + 0.5 * np.cos(a1), 0.5 + 0.5 * np.sin(a1)))
            m.add_tri(btm, btm + 1, btm + 2)
    return m


def greebled_panel(width: float, height: float, depth: float,
                   strips: int = 3, seed: int = 0) -> Mesh:
    """A wall panel: base box + raised tech strips (merged), UVs 0..1."""
    rng = np.random.default_rng(seed)
    base = box(width, height, depth, uvscale=1.0)
    acc = base
    for i in range(strips):
        sw = width * float(rng.uniform(0.25, 0.6))
        sh = height * float(rng.uniform(0.05, 0.12))
        sx = float(rng.uniform(-width * 0.3, width * 0.3))
        sy = float(rng.uniform(-height * 0.35, height * 0.35))
        strip = box(sw, sh, depth * 0.35, uvscale=0.5)
        acc = acc.merged_with(
            strip.transformed(translate=(sx, sy, depth / 2 + depth * 0.175)))
    return acc
