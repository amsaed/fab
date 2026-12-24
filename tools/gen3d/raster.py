"""Tiny z-buffered software renderer (numpy) for overview/thumbnail renders."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .mesh import Mesh


@dataclass
class Placed:
    name: str
    mesh: Mesh
    color: tuple[float, float, float]
    translate: tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotate_y: float = 0.0  # radians


def _look_at(eye, target, up=(0.0, 1.0, 0.0)) -> np.ndarray:
    eye = np.asarray(eye, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    f = target - eye
    f /= np.linalg.norm(f)
    up = np.asarray(up, dtype=np.float64)
    s = np.cross(f, up)
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.eye(4)
    m[0, :3] = s
    m[1, :3] = u
    m[2, :3] = -f
    m[0, 3] = -np.dot(s, eye)
    m[1, 3] = -np.dot(u, eye)
    m[2, 3] = np.dot(f, eye)
    return m


def _model_matrix(p: Placed) -> np.ndarray:
    c, s = np.cos(p.rotate_y), np.sin(p.rotate_y)
    m = np.eye(4)
    m[0, 0], m[0, 2] = c, s
    m[2, 0], m[2, 2] = -s, c
    m[:3, 3] = p.translate
    return m


def render(placed: list[Placed], width: int = 2560, height: int = 1440,
           *, bg: tuple[int, int, int] = (26, 28, 34),
           light_dir: tuple[float, float, float] = (-0.5, -1.0, -0.35),
           camera=None, target=(0.0, 1.0, 0.0), fov_deg: float = 34.0) -> np.ndarray:
    """Render placed meshes → (H, W, 3) uint8 with z-buffer."""
    img = np.zeros((height, width, 3), dtype=np.float64)
    img[:, :] = np.array(bg) / 255.0
    zbuf = np.full((height, width), np.inf)

    if camera is None:
        camera = (7.5, 6.0, 11.0)
    view = _look_at(camera, target)
    proj_scale = 1.0 / np.tan(np.radians(fov_deg) / 2)

    light = np.asarray(light_dir, dtype=np.float64)
    light /= np.linalg.norm(light)

    for p in placed:
        mvp_view = view @ _model_matrix(p)
        verts = np.concatenate(
            [np.asarray(p.mesh.positions, dtype=np.float64),
             np.ones((len(p.mesh.positions), 1))], axis=1)
        view_pos = (mvp_view @ verts.T).T[:, :3]
        # backface-ish: use per-face winding in view space
        idx = np.asarray(p.mesh.indices)
        v0 = view_pos[idx[:, 0]]
        v1 = view_pos[idx[:, 1]]
        v2 = view_pos[idx[:, 2]]
        # perspective divide
        with np.errstate(divide="ignore", invalid="ignore"):
            f = proj_scale
            def proj(v):
                z = -v[:, 2]
                z = np.where(z <= 0.01, np.nan, z)
                # NDC: vertical fov is the reference → horizontal scales by H/W
                x = (v[:, 0] * f * (height / width)) / z
                y = (v[:, 1] * f) / z
                sx = (x * 0.5 + 0.5) * (width - 1)
                sy = (1.0 - (y * 0.5 + 0.5)) * (height - 1)
                return sx, sy, z
            sx0, sy0, z0 = proj(v0)
            sx1, sy1, z1 = proj(v1)
            sx2, sy2, z2 = proj(v2)

        # face normal (world-ish via model rotation only — flat shading)
        fn = np.cross(v1 - v0, v2 - v0)
        ln = np.linalg.norm(fn, axis=1, keepdims=True)
        fn = np.divide(fn, ln, out=np.zeros_like(fn), where=ln > 1e-12)

        area = ((sx1 - sx0) * (sy2 - sy0) - (sx2 - sx0) * (sy1 - sy0))
        # lambert (double-sided for safety)
        ndl = np.abs(fn @ light)
        shade = 0.28 + 0.72 * ndl
        colors = np.asarray(p.color)[None, :] * shade[:, None]

        for t in range(len(idx)):
            if not np.isfinite(z0[t] + z1[t] + z2[t]):
                continue
            x0, y0_, za = sx0[t], sy0[t], z0[t]
            x1, y1_, zb = sx1[t], sy1[t], z1[t]
            x2, y2_, zc = sx2[t], sy2[t], z2[t]
            minx = max(int(np.floor(min(x0, x1, x2))), 0)
            maxx = min(int(np.ceil(max(x0, x1, x2))), width - 1)
            miny = max(int(np.floor(min(y0_, y1_, y2_))), 0)
            maxy = min(int(np.ceil(max(y0_, y1_, y2_))), height - 1)
            if minx > maxx or miny > maxy:
                continue
            xs = np.arange(minx, maxx + 1)
            ys = np.arange(miny, maxy + 1)
            gx, gy = np.meshgrid(xs, ys)
            d = ((y1_ - y2_) * (x0 - x2) + (x2 - x1) * (y0_ - y2_))
            if abs(d) < 1e-9:
                continue
            w0 = ((y1_ - y2_) * (gx - x2) + (x2 - x1) * (gy - y2_)) / d
            w1 = ((y2_ - y0_) * (gx - x2) + (x0 - x2) * (gy - y2_)) / d
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -0.001) & (w1 >= -0.001) & (w2 >= -0.001)
            if not inside.any():
                continue
            z = w0 * za + w1 * zb + w2 * zc
            patch = zbuf[miny:maxy + 1, minx:maxx + 1]
            upd = inside & (z < patch)
            if not upd.any():
                continue
            patch[upd] = z[upd]
            img[miny:maxy + 1, minx:maxx + 1][upd] = colors[t]

    return (np.clip(img, 0, 1) * 255).astype(np.uint8)
