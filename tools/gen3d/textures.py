"""Procedural PBR texture generation (numpy → PNG bytes).

Produces Fab-compliant names: kit_basecolor, kit_normal, kit_roughness,
kit_metallic — power-of-two, tangent-space normal map, two themes.
"""

from __future__ import annotations

import numpy as np

from .pngio import encode_png


def _value_noise(h: int, w: int, freq: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    g = rng.random((freq + 1, freq + 1))
    ys = np.linspace(0, freq, h, endpoint=False)
    xs = np.linspace(0, freq, w, endpoint=False)
    y0 = np.floor(ys).astype(int)
    x0 = np.floor(xs).astype(int)
    fy = (ys - y0)[:, None]
    fx = (xs - x0)[None, :]
    g00 = g[np.ix_(y0, x0)]
    g01 = g[np.ix_(y0, x0 + 1)]
    g10 = g[np.ix_(y0 + 1, x0)]
    g11 = g[np.ix_(y0 + 1, x0 + 1)]
    return (g00 * (1 - fx) * (1 - fy) + g01 * fx * (1 - fy)
            + g10 * (1 - fx) * fy + g11 * fx * fy)


def _fbm(h: int, w: int, octaves: int, base_freq: int, seed: int) -> np.ndarray:
    out = np.zeros((h, w))
    amp, total = 1.0, 0.0
    for o in range(octaves):
        out += amp * _value_noise(h, w, base_freq * (2 ** o), seed + o * 101)
        total += amp
        amp *= 0.5
    return out / total


def _panel_height(size: int) -> np.ndarray:
    """Height field: grid seams + rivets + vent slats + micro noise."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float64) / size
    h = np.full((size, size), 0.5)

    # panel grid seams (2 × 2 panels)
    seam = 0.012
    for c in (0.5,):
        h -= 0.35 * np.exp(-((xx - c) / seam) ** 2)
        h -= 0.35 * np.exp(-((yy - c) / seam) ** 2)
    # inner frame line
    for lo, hi in ((0.08, 0.08), (0.92, 0.92)):
        h -= 0.22 * np.exp(-((xx - lo) / 0.006) ** 2)
        h -= 0.22 * np.exp(-((yy - hi) / 0.006) ** 2)

    # rivets along the seams
    for t in np.linspace(0.05, 0.95, 9):
        for cx, cy in ((t, 0.5), (0.5, t)):
            d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
            h += 0.30 * np.exp(-(d / 0.010) ** 2)

    # vent slats bottom-right panel
    slats = (np.sin((yy - 0.55) * np.pi * 46) > 0.3) & (xx > 0.56) & (xx < 0.9) \
        & (yy > 0.56) & (yy < 0.9)
    h[slats] += 0.18

    # tech strips (raised rectangles, top-left panel)
    strip = (xx > 0.14) & (xx < 0.44) & (yy > 0.2) & (yy < 0.26)
    h[strip] += 0.22
    strip2 = (xx > 0.14) & (xx < 0.34) & (yy > 0.32) & (yy < 0.36)
    h[strip2] += 0.16

    h += 0.05 * _fbm(size, size, 4, 16, 7)  # micro surface noise
    return h


def _normal_from_height(h: np.ndarray, strength: float = 2.2) -> np.ndarray:
    gy, gx = np.gradient(h)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack([nx / ln, ny / ln, nz / ln], axis=-1)
    return ((rgb * 0.5 + 0.5) * 255).astype(np.uint8)


def _rust_mask(size: int, seed: int) -> np.ndarray:
    n = _fbm(size, size, 5, 4, seed)
    mask = np.clip((n - 0.52) * 6.0, 0.0, 1.0)
    return mask


def generate_texture_set(size_bc: int = 4096, size_mr: int = 2048,
                         seed: int = 42) -> dict[str, bytes]:
    """Returns image-key → PNG bytes for one material set + per-theme basecolors."""
    h = _panel_height(size_bc)
    normal = _normal_from_height(h)
    rust = _rust_mask(size_bc, seed)
    grime = _fbm(size_bc, size_bc, 4, 8, seed + 5)

    # ── basecolor: clean hull ────────────────────────────────────────
    steel = np.array([0.52, 0.56, 0.62])
    dark = np.array([0.30, 0.33, 0.38])
    base = np.where((h < 0.35)[..., None], dark, steel)          # seams darker
    base *= (0.86 + 0.20 * grime)[..., None]
    accent = np.array([0.15, 0.55, 0.75])                        # cyan tech glow
    tech = ((h > 0.66) & (h < 0.78))[..., None]
    base = np.where(tech, accent, base)
    clean = np.clip(base, 0, 1)

    # ── basecolor: rusted industrial ─────────────────────────────────
    rust_col = np.array([0.45, 0.22, 0.10])
    rusted = np.where(rust[..., None] > 0.35,
                      rust_col * (0.7 + 0.6 * grime)[..., None],
                      clean * 0.92)
    rusted = np.clip(rusted, 0, 1)

    # ── roughness (per theme) ────────────────────────────────────────
    rough_base = np.clip(0.42 + 0.25 * grime + 0.30 * (h < 0.35), 0, 1)
    rough_clean = np.repeat((rough_base * 255).astype(np.uint8)[..., None], 3, axis=2)
    rough_rust = np.clip(rough_base + 0.40 * rust, 0, 1)
    rough_rust_img = np.repeat((rough_rust * 255).astype(np.uint8)[..., None], 3, axis=2)

    # ── metallic (rust kills metalness) ──────────────────────────────
    metal = np.clip(1.0 - 0.85 * rust - 0.4 * (h < 0.35), 0, 1)
    metal_img = np.repeat((metal * 255).astype(np.uint8)[..., None], 3, axis=2)

    def downsample(arr: np.ndarray, new: int) -> np.ndarray:
        if arr.shape[0] == new:
            return arr
        step = arr.shape[0] // new
        return arr[::step, ::step]

    return {
        "basecolor_clean": encode_png((clean * 255).astype(np.uint8)),
        "basecolor_rust": encode_png((rusted * 255).astype(np.uint8)),
        "normal": encode_png(normal),
        "roughness_clean": encode_png(downsample(rough_clean, size_mr)),
        "roughness_rust": encode_png(downsample(rough_rust_img, size_mr)),
        "metallic": encode_png(downsample(metal_img, size_mr)),
    }
