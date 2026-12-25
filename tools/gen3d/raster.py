"""Professional-ish z-buffered software renderer (numpy).

Upgrades over the flat version:
  * studio cyclorama: gradient sky + seamless floor
  * contact shadows projected onto the floor along the key light
  * key + fill lighting, Blinn-Phong specular, cool rim light
  * emissive materials + bloom
  * 2x supersampling, vignette + contrast grade
  * world-space labels rendered through the 5x7 bitmap font
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .font import draw_text, text_width
from .mesh import Mesh


@dataclass
class Placed:
    name: str
    mesh: Mesh
    color: tuple[float, float, float]
    translate: tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotate_y: float = 0.0  # radians
    emissive: float = 0.0  # 0 = lit, >0 = self-lit (light strips)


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


def _raster_tri(img, zbuf, sx0, sy0, za, sx1, sy1, zb, sx2, sy2, zc,
                color, *, zbias=None):
    """Rasterize one triangle (flat color) with a z-buffer test."""
    height, width = zbuf.shape
    # make winding consistent so both orientations rasterize
    d = ((sy1 - sy2) * (sx0 - sx2) + (sx2 - sx1) * (sy0 - sy2))
    if d < 0:
        sx1, sy1, zb, sx2, sy2, zc = sx2, sy2, zc, sx1, sy1, zb
        d = -d
    if abs(d) < 1e-9:
        return
    minx = max(int(np.floor(min(sx0, sx1, sx2))), 0)
    maxx = min(int(np.ceil(max(sx0, sx1, sx2))), width - 1)
    miny = max(int(np.floor(min(sy0, sy1, sy2))), 0)
    maxy = min(int(np.ceil(max(sy0, sy1, sy2))), height - 1)
    if minx > maxx or miny > maxy:
        return
    xs = np.arange(minx, maxx + 1)
    ys = np.arange(miny, maxy + 1)
    gx, gy = np.meshgrid(xs, ys)
    w0 = ((sy1 - sy2) * (gx - sx2) + (sx2 - sx1) * (gy - sy2)) / d
    w1 = ((sy2 - sy0) * (gx - sx2) + (sx0 - sx2) * (gy - sy2)) / d
    w2 = 1.0 - w0 - w1
    inside = (w0 >= -0.001) & (w1 >= -0.001) & (w2 >= -0.001)
    if not inside.any():
        return
    z = w0 * za + w1 * zb + w2 * zc
    patch_z = zbuf[miny:maxy + 1, minx:maxx + 1]
    if zbias is None:
        upd = inside & (z < patch_z)
        if not upd.any():
            return
        patch_z[upd] = z[upd]
        img[miny:maxy + 1, minx:maxx + 1][upd] = color
    else:
        # shadow blend: only where a surface already exists slightly behind
        upd = inside & (z <= patch_z + zbias * np.maximum(np.abs(z), 1.0))
        if not upd.any():
            return
        return (miny, maxy, minx, maxx, upd, z)


def _shade_face(fn, center, cam, color, light, *, emissive=0.0):
    """Key + fill + spec + rim, world space, per face."""
    V = cam - center
    V /= (np.linalg.norm(V) + 1e-9)
    if float(fn @ V) < 0.0:     # two-sided: flip away-facing normals
        fn = -fn
    L = -light  # toward the light source
    L /= (np.linalg.norm(L) + 1e-9)
    fill = np.array([0.55, -0.25, 0.75])
    fill /= np.linalg.norm(fill)

    ndl = max(float(fn @ L), 0.0)
    ndf = max(float(fn @ fill), 0.0)
    if fn[1] < -0.01:  # downward faces get less light
        ndl *= 0.55

    half = L + V
    half /= (np.linalg.norm(half) + 1e-9)
    spec = max(float(fn @ half), 0.0) ** 28 * 0.55

    rim = (1.0 - max(float(fn @ V), 0.0)) ** 3 * 0.16

    if emissive > 0.0:
        base = np.asarray(color)
        return np.clip(base * (0.9 + 1.6 * emissive) + spec, 0, 1.6)

    shade = 0.36 + 0.60 * ndl + 0.24 * ndf
    out = np.asarray(color) * shade
    out += np.array([1.0, 1.0, 0.98]) * spec
    out += np.array([0.45, 0.60, 0.95]) * rim
    return np.clip(out, 0, 1.4)


def render(placed: list[Placed], width: int = 2560, height: int = 1440,
           *, bg_top=(0.115, 0.125, 0.150),
           bg_bottom=(0.205, 0.220, 0.250),
           light_dir=(-0.45, -1.0, -0.32),
           camera=None, target=(0.0, 1.0, 0.0), fov_deg: float = 34.0,
           floor_y: float = 0.0, shadows: bool = True, ss: int = 2,
           labels: list | None = None,
           label_scale: int = 2) -> np.ndarray:
    """Render placed meshes → (H, W, 3) uint8 with studio floor + shadows."""
    ss = max(1, int(ss))
    W, H = width * ss, height * ss
    if camera is None:
        camera = (7.5, 6.0, 11.0)
    cam = np.asarray(camera, dtype=np.float64)
    view = _look_at(camera, target)
    proj_scale = 1.0 / np.tan(np.radians(fov_deg) / 2)
    f = proj_scale

    light = np.asarray(light_dir, dtype=np.float64)
    light /= np.linalg.norm(light)

    # ── background gradient (studio cyc) ─────────────────────────────
    rows = np.linspace(0.0, 1.0, H, dtype=np.float64)[:, None, None]
    img = (np.asarray(bg_top) * (1.0 - rows)
           + np.asarray(bg_bottom) * rows)
    img = np.broadcast_to(img, (H, W, 3)).copy()
    zbuf = np.full((H, W), np.inf)

    def proj_pt(vp):
        z = -vp[2]
        if z <= 0.05:
            return None
        x = (vp[0] * f * (height / width)) / z
        y = (vp[1] * f) / z
        sx = (x * 0.5 + 0.5) * (W - 1)
        sy = (1.0 - (y * 0.5 + 0.5)) * (H - 1)
        return sx, sy, z

    # ── floor plane (two big tris, seamless with the cyc) ────────────
    S = 120.0
    floor_col = np.array(bg_bottom) * 1.12
    for tri in (((-S, floor_y, -S), (S, floor_y, -S), (S, floor_y, S)),
                ((-S, floor_y, -S), (S, floor_y, S), (-S, floor_y, S))):
        pts = [proj_pt(view @ np.array([*p, 1.0])) for p in tri]
        if any(p is None for p in pts):
            continue
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = pts
        _raster_tri(img, zbuf, x0, y0, z0, x1, y1, z1, x2, y2, z2,
                    floor_col)

    # ── geometry prep (world + view space) ───────────────────────────
    prepared = []
    for p in placed:
        m = _model_matrix(p)
        verts = np.concatenate(
            [np.asarray(p.mesh.positions, dtype=np.float64),
             np.ones((len(p.mesh.positions), 1))], axis=1)
        world = (m @ verts.T).T[:, :3]
        view_pos = (view @ m @ verts.T).T[:, :3]
        idx = np.asarray(p.mesh.indices)
        prepared.append((p, world, view_pos, idx))

    # ── contact shadows (project onto the floor) ─────────────────────
    if shadows:
        sh = np.zeros((H, W), dtype=np.float64)
        for p, world, view_pos, idx in prepared:
            v0w, v1w, v2w = world[idx[:, 0]], world[idx[:, 1]], world[idx[:, 2]]
            # project each vertex along the light onto floor_y
            ly = light[1]
            if abs(ly) < 1e-6:
                continue
            def drop(v):
                t = (floor_y - v[..., 1]) / ly
                return v + t[..., None] * light
            p0, p1, p2 = drop(v0w), drop(v1w), drop(v2w)
            for t in range(len(idx)):
                q0, q1, q2 = p0[t], p1[t], p2[t]
                a0 = view @ np.array([*q0, 1.0])
                a1 = view @ np.array([*q1, 1.0])
                a2 = view @ np.array([*q2, 1.0])
                pr = [proj_pt(a0), proj_pt(a1), proj_pt(a2)]
                if any(x is None for x in pr):
                    continue
                (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = pr
                res = _raster_tri(img, zbuf, x0, y0, z0, x1, y1, z1,
                                  x2, y2, z2, None, zbias=0.03)
                if res is None:
                    continue
                miny, maxy, minx, maxx, upd, z = res
                sh[miny:maxy + 1, minx:maxx + 1][upd] = np.maximum(
                    sh[miny:maxy + 1, minx:maxx + 1][upd], 0.50)
        if sh.any():
            img *= (1.0 - 0.30 * sh)[..., None]

    # ── objects ──────────────────────────────────────────────────────
    for p, world, view_pos, idx in prepared:
        v0 = view_pos[idx[:, 0]]
        v1 = view_pos[idx[:, 1]]
        v2 = view_pos[idx[:, 2]]
        with np.errstate(divide="ignore", invalid="ignore"):
            def proj(v):
                z = -v[:, 2]
                z = np.where(z <= 0.01, np.nan, z)
                x = (v[:, 0] * f * (height / width)) / z
                y = (v[:, 1] * f) / z
                sx = (x * 0.5 + 0.5) * (W - 1)
                sy = (1.0 - (y * 0.5 + 0.5)) * (H - 1)
                return sx, sy, z
            sx0, sy0, z0 = proj(v0)
            sx1, sy1, z1 = proj(v1)
            sx2, sy2, z2 = proj(v2)

        w0 = world[idx[:, 0]]
        w1 = world[idx[:, 1]]
        w2 = world[idx[:, 2]]
        fn = np.cross(w1 - w0, w2 - w0)
        ln = np.linalg.norm(fn, axis=1, keepdims=True)
        fn = np.divide(fn, ln, out=np.zeros_like(fn), where=ln > 1e-12)
        center = (w0 + w1 + w2) / 3.0

        colors = np.array([
            _shade_face(fn[t], center[t], cam, p.color, light,
                        emissive=p.emissive)
            for t in range(len(idx))])

        for t in range(len(idx)):
            if not np.isfinite(z0[t] + z1[t] + z2[t]):
                continue
            _raster_tri(img, zbuf,
                        sx0[t], sy0[t], z0[t],
                        sx1[t], sy1[t], z1[t],
                        sx2[t], sy2[t], z2[t],
                        colors[t])

    # ── downsample (SSAA) ────────────────────────────────────────────
    if ss > 1:
        img = img.reshape(height, ss, width, ss, 3).mean(axis=(1, 3))

    # ── bloom on emissive/bright pixels ──────────────────────────────
    bright = np.clip(img - 0.78, 0.0, 1.0)
    if bright.any():
        blur = np.zeros_like(bright)
        for dy in (-2, -1, 0, 1, 2):
            for dx in (-2, -1, 0, 1, 2):
                blur += np.roll(np.roll(bright, dy, axis=0), dx, axis=1)
        blur /= 25.0
        img = img + blur * 0.55

    # ── vignette + grade ─────────────────────────────────────────────
    yy = np.linspace(-1, 1, height)[:, None]
    xx = np.linspace(-1, 1, width)[None, :]
    r2 = (xx * 1.15) ** 2 * 0.42 + yy ** 2 * 0.42
    img *= (1.0 - 0.20 * np.clip(r2, 0, 1))[..., None]
    img = (img - 0.5) * 1.05 + 0.5          # contrast
    img += np.array([-0.006, 0.0, 0.012])   # cool shadows / warm key
    img = np.clip(img, 0.0, 1.0)
    out = (img * 255.0).astype(np.uint8)

    # ── world-space labels (crisp, at final res) ─────────────────────
    if labels:
        for world_pt, text in labels:
            vp = view @ np.array([*world_pt, 1.0])
            pr = proj_pt(vp)
            if pr is None:
                continue
            sx, sy, _ = pr
            draw_text(out, int(sx / ss), int(sy / ss) + 8, text,
                      scale=label_scale, align="center",
                      color=(232, 236, 244))
    return out


def overlay_text(img: np.ndarray, x: int, y: int, text: str, **kw) -> None:
    """Screen-space text helper for titles/HUD."""
    draw_text(img, x, y, text, **kw)
