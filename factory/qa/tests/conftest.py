"""Shared fixtures: a fully valid synthetic MegaUI-style release."""

from __future__ import annotations

import json
import struct
import tarfile
import zipfile
import zlib
from pathlib import Path

import pytest
import yaml

SLUG = "megaui"
VERSION = 1002

CLAIMS = {
    "components": 2672,
    "designs": 668,
    "screens": 84,
    "screen_layouts": 21,
    "icons": 244,
    "themes": 4,
    "unity_scripts": 5,
    "qa_checks": 34,
}

THEMES = ["dark_fantasy", "sci_fi_neon", "clean_royal", "pixel_retro"]


def make_png(path: Path, width: int = 1920, height: int = 1080) -> None:
    """Write a minimal but structurally valid PNG (header + tiny IDAT)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)

    def chunk(ctype: bytes, payload: bytes) -> bytes:
        return (struct.pack(">I", len(payload)) + ctype + payload
                + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF))

    idat = zlib.compress(b"\x00\x00\x00\x00")
    path.write_bytes(sig + chunk(b"IHDR", ihdr_data) + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def make_jpeg_bytes(width: int = 1920, height: int = 1080) -> bytes:
    return (b"\xff\xd8"
            + b"\xff\xc0" + struct.pack(">H", 11) + b"\x08"
            + struct.pack(">HH", height, width)
            + b"\xff\xd9")


def write_description(path: Path, *, components: int = 2672, screens: int = 84,
                      icons: int = 244, themes: int = 4, layouts: int = 21,
                      designs: int = 668, qa: int = 34, ai: bool = True) -> None:
    ai_line = ("Created with AI assistance (flagged on Fab as required). "
               "No-AI tag active." if ai else
               "100% original parametric artwork, drawn entirely by hand.")
    text = f"""MEGAUI — GAME UI DESIGN SYSTEM

QUICK FACTS

- {components:,} components: SVG masters + PNGs at 4x ({designs} designs x {themes} themes)
- {screens} finished screens ({layouts} layouts x {themes} themes): HTML source + 3840x2160 PNG
- {icons} original icons on one shared 24px grid
- {themes} complete themes: Dark Fantasy, Sci-Fi Neon, Clean Royal, Pixel Retro
- Unity 2023.x: pre-sliced sprites, UI Toolkit (USS/UXML), {CLAIMS['unity_scripts']} C# scripts
- Automated QA: {qa}/{qa} passed

{ai_line}

Every number above is real; the screenshots are the actual files.
"""
    path.write_text(text, encoding="utf-8")


def make_unitypackage(path: Path) -> None:
    """Create a fake-but-well-formed .unitypackage (GUID folders + pathnames)."""
    entries = {
        "a" * 32 + "/pathname": b"Assets/MegaUI/Icons/heart.png",
        "a" * 32 + "/asset": b"\x89PNG fake",
        "a" * 32 + "/asset.meta": b"guid: " + b"a" * 32,
        "b" * 32 + "/pathname": b"Assets/MegaUI/Scripts/ThemeSwitcher.cs",
        "b" * 32 + "/asset": b"public class ThemeSwitcher {}",
        "b" * 32 + "/asset.meta": b"guid: " + b"b" * 32,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(path, "w:gz") as tf:
        for name, payload in entries.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(payload)
            import io
            tf.addfile(info, io.BytesIO(payload))


def make_package_zip(path: Path, *, extra_files: dict[str, bytes] | None = None,
                     drop: tuple[str, ...] = ()) -> None:
    """Build a valid complete-package zip with a single root folder."""
    root = SLUG
    files: dict[str, bytes] = {
        f"{root}/README.md": b"# MegaUI\nGame UI design system.\n",
        f"{root}/LICENSE": b"MIT License (fonts: OFL)\n",
        f"{root}/TEST-REPORT.md": b"# TEST REPORT\nfabqa 34/34 passed\n",
        f"{root}/manifest.json": json.dumps({
            "product": SLUG,
            "version": str(VERSION),
            "counts": CLAIMS,
            "themes": THEMES,
            "qa": {"suite": "fabqa", "passed": CLAIMS["qa_checks"]},
        }, indent=2).encode(),
        f"{root}/fonts/Inter-Regular.ttf": b"\x00\x01\x00\x00 fake font",
        f"{root}/fonts/LICENSE-OFL.txt": b"SIL Open Font License 1.1\n",
        f"{root}/gallery/index.html": b"<html><body>MegaUI gallery</body></html>",
        f"{root}/sprites/button_primary_4x.png": b"\x89PNG fake",
    }
    if extra_files:
        files.update(extra_files)
    for d in drop:
        files.pop(d, None)
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, payload in files.items():
            zf.writestr(name, payload)


def write_description_3d(path: Path, *, pieces: int = 48, props: int = 12,
                         textures: int = 56, themes: int = 2, qa: int = 34,
                         ai: bool = True) -> None:
    ai_line = ("Created with AI assistance (flagged on Fab as required). "
               "No-AI tag active." if ai else
               "100% original parametric artwork, drawn entirely by hand.")
    path.write_text(f"""HEXFORGE — ADVANCED MODULAR SCI-FI KIT

QUICK FACTS

- {pieces} modular pieces snap together on a 2 m grid
- {props} props: crates, barrels, pipes, consoles, light strips, airlock
- {textures} PBR textures (4K, power-of-two): basecolor, normal, roughness, metal, AO
- {themes} complete themes: Clean Hull, Rusted Industrial
- Formats: GLB + FBX + OBJ — imports anywhere
- Automated QA: {qa}/{qa} passed

{ai_line}

Every number above is real; the screenshots are the actual files.
""", encoding="utf-8")


def make_glb_bytes(payload: int = 128) -> bytes:
    total = 12 + payload
    return b"glTF" + struct.pack("<II", 2, total) + b"\x00" * payload


def make_fbx_bytes() -> bytes:
    return b"Kaydara FBX Binary  \x00" + b"\x00" * 200


def make_obj_bytes(extra: bytes = b"") -> bytes:
    return (b"o panel_a\nv 0.0 0.0 0.0\nv 1.0 0.0 0.0\nv 1.0 2.0 0.0\n"
            b"usemtl panel_a\ns off\nf 1 2 3\n") + extra


@pytest.fixture
def release3d(tmp_path: Path) -> Path:
    """A clean, QA-passing 3D exchange product (no Unity)."""
    slug = "hexforge"
    version = 1001
    product_dir = tmp_path / "products" / slug
    (product_dir / "listing").mkdir(parents=True)
    (product_dir / "media" / "gallery").mkdir(parents=True)
    (product_dir / "dist").mkdir(parents=True)

    claims3d = {"pieces": 48, "props": 12, "textures": 56, "themes": 2, "qa_checks": 34}
    themes3d = ["clean_hull", "rusted_industrial"]
    meta = {
        "type": "3d",
        "slug": slug,
        "title": "HEXFORGE - Advanced Modular Sci-Fi Kit",
        "version": version,
        "seller": "Dawsha",
        "status": "draft",
        "license": "standard",
        "free": False,
        "price": 24.99,
        "ai_assisted": True,
        "artifacts": {"complete_zip": f"{slug}_complete_v{version}.zip"},
        "claims": claims3d,
        "themes": themes3d,
        "limits": {},
    }
    (product_dir / "product.yaml").write_text(
        yaml.safe_dump(meta, sort_keys=False), encoding="utf-8")

    listing = {
        "title": "HEXFORGE - Advanced Modular Sci-Fi Kit",
        "description_file": "description.md",
        "tags_file": "tags.txt",
        "license": "standard",
        "free": False,
        "price": 24.99,
        "formats": [{"type": "glb"}, {"type": "fbx"}, {"type": "obj"}],
        "media": {
            "thumbnail": "media/thumbnail.png",
            "gallery_dir": "media/gallery",
            "videos_dir": "media/videos",
            "overview": "media/overview.png",
        },
    }
    (product_dir / "listing" / "listing.yaml").write_text(
        yaml.safe_dump(listing, sort_keys=False), encoding="utf-8")
    (product_dir / "listing" / "tags.txt").write_text(
        "\n".join(["Scifi", "Modular", "Environment", "Industrial", "Space",
                   "Station", "Kit", "Props", "Stylized", "Realistic"]) + "\n",
        encoding="utf-8")
    write_description_3d(product_dir / "listing" / "description.md")

    make_png(product_dir / "media" / "thumbnail.png")
    make_png(product_dir / "media" / "gallery" / "render_hero.png", 2560, 1440)
    make_png(product_dir / "media" / "overview.png")

    # package contents: models + PBR textures (POT) + docs + manifest
    files: dict[str, bytes] = {
        f"{slug}/README.md": b"# HEXFORGE\nModular sci-fi kit.\n",
        f"{slug}/LICENSE": b"Fab Standard License\n",
        f"{slug}/TEST-REPORT.md": b"# TEST REPORT\nfabqa passed\n",
        f"{slug}/manifest.json": json.dumps({
            "product": slug,
            "version": str(version),
            "counts": claims3d,
            "themes": themes3d,
            "qa": {"suite": "fabqa", "passed": 34},
        }).encode(),
        f"{slug}/models/panel_a.glb": make_glb_bytes(),
        f"{slug}/models/crate_a.fbx": make_fbx_bytes(),
        f"{slug}/models/pipe_a.obj": make_obj_bytes(),
        f"{slug}/textures/panel_a_basecolor.png": b"",   # replaced below
        f"{slug}/textures/panel_a_normal.png": b"",
        f"{slug}/textures/panel_a_roughness.png": b"",
        f"{slug}/textures/panel_a_metallic.png": b"",
    }
    zpath = product_dir / "dist" / f"{slug}_complete_v{version}.zip"
    zpath.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, payload in files.items():
            if name.endswith(".png") and payload == b"":
                continue  # write POT textures separately below
            zf.writestr(name, payload)
    # POT textures (2048×1024) written via header-crafted PNGs
    tmp_tex = tmp_path / "tex"
    for stem in ("basecolor", "normal", "roughness", "metallic"):
        make_png(tmp_tex / f"{stem}.png", 2048, 1024)
    with zipfile.ZipFile(zpath, "a", zipfile.ZIP_DEFLATED) as zf:
        for stem in ("basecolor", "normal", "roughness", "metallic"):
            zf.write(tmp_tex / f"{stem}.png", f"{slug}/textures/panel_a_{stem}.png")
    return product_dir


@pytest.fixture
def release(tmp_path: Path) -> Path:
    """A complete, QA-clean product directory."""
    product_dir = tmp_path / "products" / SLUG
    (product_dir / "listing").mkdir(parents=True)
    (product_dir / "media" / "gallery").mkdir(parents=True)
    (product_dir / "dist").mkdir(parents=True)

    meta = {
        "slug": SLUG,
        "title": "MegaUI - Game UI Design System",
        "version": VERSION,
        "seller": "Dawsha",
        "status": "draft",
        "license": "standard",
        "free": False,
        "price": 5.99,
        "ai_assisted": True,
        "unity": {
            "min_version": "2023.x",
            "render_pipelines": ["Built-in", "URP", "HDRP"],
            "has_package_dependencies": False,
            "platforms": ["Windows", "macOS", "Linux"],
        },
        "artifacts": {
            "unitypackage": f"{SLUG}_unity_v{VERSION}.unitypackage",
            "complete_zip": f"{SLUG}_complete_v{VERSION}.zip",
        },
        "claims": dict(CLAIMS),
        "themes": list(THEMES),
        "limits": {},
    }
    (product_dir / "product.yaml").write_text(
        yaml.safe_dump(meta, sort_keys=False), encoding="utf-8")

    listing = {
        "title": "MegaUI - Game UI Design System",
        "description_file": "description.md",
        "tags_file": "tags.txt",
        "license": "standard",
        "free": False,
        "price": 5.99,
        "formats": [
            {"type": "unity", "file": f"{SLUG}_unity_v{VERSION}.unitypackage"},
            {"type": "additional", "file": f"{SLUG}_complete_v{VERSION}.zip"},
        ],
        "media": {
            "thumbnail": "media/thumbnail.png",
            "gallery_dir": "media/gallery",
            "videos_dir": "media/videos",
        },
    }
    (product_dir / "listing" / "listing.yaml").write_text(
        yaml.safe_dump(listing, sort_keys=False), encoding="utf-8")
    (product_dir / "listing" / "tags.txt").write_text(
        "\n".join(["Gui", "Hud", "Icon", "Interface", "Menu", "Toolkit",
                   "Widget", "Rpg", "Scifi", "Modular"]) + "\n", encoding="utf-8")
    write_description(product_dir / "listing" / "description.md")

    make_png(product_dir / "media" / "thumbnail.png")
    make_png(product_dir / "media" / "gallery" / "overview.png")
    make_png(product_dir / "media" / "gallery" / "themes.png", 2560, 1440)

    make_package_zip(product_dir / "dist" / f"{SLUG}_complete_v{VERSION}.zip")
    make_unitypackage(product_dir / "dist" / f"{SLUG}_unity_v{VERSION}.unitypackage")
    return product_dir
