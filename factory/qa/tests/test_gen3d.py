"""gen3d pipeline tests — units + full generate→build→QA e2e."""

from __future__ import annotations

import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fabqa.imageinfo import png_size                      # noqa: E402
from fabqa.runner import run                              # noqa: E402
from tools.gen3d.gltf import build_glb                    # noqa: E402
from tools.gen3d.kit import build_kit                     # noqa: E402
from tools.gen3d.mesh import Mesh, box, cylinder          # noqa: E402
from tools.gen3d.objio import write_mtl, write_obj        # noqa: E402
from tools.gen3d.pngio import encode_png                  # noqa: E402
from tools.gen3d.textures import generate_texture_set     # noqa: E402


def test_png_roundtrip():
    arr = np.zeros((4, 6, 3), dtype=np.uint8)
    arr[1, 2] = (200, 100, 50)
    data = encode_png(arr)
    assert png_size(data) == (6, 4)
    assert data[:8] == b"\x89PNG\r\n\x1a\n"


def test_mesh_primitives():
    b = box(2, 2, 2)
    assert b.tris == 12 and len(b.positions) == 24
    cyl = cylinder(1, 2, segments=8)
    assert cyl.tris == 8 * 2 + 8 * 2  # sides + 2 caps
    merged = b.merged_with(cyl)
    assert merged.tris == b.tris + cyl.tris
    # indices must reference valid vertices after merge
    assert max(max(t) for t in merged.indices) == len(merged.positions) - 1
    moved = b.transformed(translate=(5, 0, 0))
    assert abs(moved.positions[0][0] - (b.positions[0][0] + 5)) < 1e-9
    assert moved.positions[0][1] == b.positions[0][1]


def test_kit_content_matches_claims():
    """The kit's real model count must equal product.yaml claims (E02 honesty)."""
    pieces, props = build_kit()
    meta = yaml.safe_load((REPO_ROOT / "products" / "hexforge" / "product.yaml")
                          .read_text(encoding="utf-8"))
    assert len(pieces) == meta["claims"]["pieces"]
    assert len(props) == meta["claims"]["props"]
    names = [n for n, _ in pieces + props]
    assert len(names) == len(set(names)), "duplicate model names"
    assert all(n.isascii() and n.replace("_", "").isalnum() for n in names)


def test_glb_structure():
    m = box(1, 1, 1)
    png = encode_png(np.zeros((2, 2, 3), dtype=np.uint8))
    data = build_glb([("part_a", m)], {"t_basecolor.png": png},
                     {"name": "mat", "basecolor": "t_basecolor.png"})
    magic, ver, total = struct.unpack("<4sII", data[:12])
    assert magic == b"glTF" and ver == 2 and total == len(data)
    jlen, jtype = struct.unpack("<II", data[12:20])
    assert jtype == 0x4E4F534A  # 'JSON'
    g = json.loads(data[20:20 + jlen])
    assert g["asset"]["version"] == "2.0"
    assert len(g["meshes"]) == 1 and g["nodes"][0]["name"] == "part_a"
    acc = g["accessors"][0]
    assert acc["type"] == "VEC3" and "min" in acc and "max" in acc
    # image round-trips out of the BIN chunk
    bv = g["bufferViews"][g["images"][0]["bufferView"]]
    off = bv["byteOffset"]
    bin_start = 20 + jlen + 8
    assert data[bin_start + off:bin_start + off + 8] == b"\x89PNG\r\n\x1a\n"


def test_obj_mtl_relative_paths(tmp_path: Path):
    m = box(1, 1, 1)
    obj_p = tmp_path / "kit.obj"
    mtl_p = tmp_path / "kit.mtl"
    write_obj(obj_p, [("part_a", m)], mtl_name="kit.mtl", material_name="mat")
    write_mtl(mtl_p, material_name="mat", basecolor_rel="../textures/a_basecolor.png",
              normal_rel="../textures/a_normal.png", mr_rel="../textures/a_metallic.png")
    obj_text = obj_p.read_text()
    mtl_text = mtl_p.read_text()
    assert "mtllib kit.mtl" in obj_text
    assert obj_text.count("\nf ") == 12  # box = 12 triangles
    for text in (obj_text, mtl_text):
        assert "C:\\" not in text and "/home/" not in text and "\\\\" not in text
    assert "../textures/a_basecolor.png" in mtl_text


def test_texture_set_pot_and_pbr_names():
    tex = generate_texture_set(size_bc=256, size_mr=128, seed=1)
    assert len(tex) == 6
    expected = {"kit_clean_basecolor.png", "kit_rust_basecolor.png", "kit_normal.png",
                "kit_clean_roughness.png", "kit_rust_roughness.png", "kit_metallic.png"}
    # logical keys → file names are assigned in generate.py; here check dims + variety
    for key, data in tex.items():
        w, h = png_size(data)
        assert (w & (w - 1)) == 0 and (h & (h - 1)) == 0, f"{key}: {w}x{h} not POT"
        assert w in (256, 128) and h in (256, 128)
    # themes must actually differ
    assert tex["basecolor_clean"] != tex["basecolor_rust"]


def test_e2e_generate_build_qa(tmp_path: Path):
    """The crown jewel: generate → build_release → fabqa all green."""
    from tools.gen3d.generate import generate

    product_dir = tmp_path / "products" / "hexforge"
    # minimal product scaffold (same shape as products/hexforge)
    src = REPO_ROOT / "products" / "hexforge"
    (product_dir / "listing").mkdir(parents=True)
    for rel in ("product.yaml", "listing/listing.yaml", "listing/description.md",
                "listing/tags.txt"):
        (product_dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (product_dir / rel).write_text((src / rel).read_text(encoding="utf-8"),
                                       encoding="utf-8")

    claims = yaml.safe_load((product_dir / "product.yaml").read_text())["claims"]
    summary = generate(product_dir)
    assert summary["models"] == claims["pieces"] + claims["props"]
    assert summary["textures"] == claims["textures"]

    build = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools" / "build_release.py"),
         "--product", str(product_dir)],
        capture_output=True, text=True, cwd=REPO_ROOT, timeout=300)
    assert build.returncode == 0, f"build failed:\n{build.stdout}\n{build.stderr}"

    # the unitypackage must contain EVERYTHING the shipped zip contains
    # (user requirement: "الـ unity يبقى فيه كل حاجة وكل اللي في الزيب")
    import tarfile
    import zipfile as zf_mod

    with zf_mod.ZipFile(product_dir / "dist" / "hexforge_complete_v1001.zip") as zf:
        zip_files = {n.split("/", 1)[1] for n in zf.namelist()
                     if not n.endswith("/")}
    up_path = product_dir / "dist" / "hexforge_unity_v1001.unitypackage"
    assert up_path.exists()
    with tarfile.open(up_path, "r:gz") as tf:
        unity_files = set()
        for m in tf.getmembers():
            if m.name.endswith("/pathname"):
                p = tf.extractfile(m).read().decode()
                if p.startswith("Assets/Hexforge/"):
                    unity_files.add(p[len("Assets/Hexforge/"):])
    missing = zip_files - unity_files
    assert not missing, f"unitypackage missing zip contents: {missing}"
    # …plus the Unity-only extras
    assert "Materials/HexforgeClean.mat" in unity_files
    assert "Scripts/HexforgeThemeSwitcher.cs" in unity_files

    report = run(product_dir)
    failed = [(r.rule.id, [i.message for i in r.errors])
              for r in report.results if r.errors]
    assert report.failed == 0, f"QA gate failed: {failed}"
    # 3D + Unity profile: every rule applies — nothing skipped
    assert report.applicable == 41 and report.skipped == 0
    assert "41/41" in report.format_text()


def test_unitypackage_structure(tmp_path: Path):
    """The .unitypackage must be exactly what Unity's importer expects."""
    import tarfile

    from tools.gen3d.unitypack import UnityAsset, write_unitypackage

    up = tmp_path / "demo.unitypackage"
    assets = [
        UnityAsset("Assets/Demo", None, "folder"),
        UnityAsset("Assets/Demo/icon.png", b"\x89PNG fake", "texture"),
        UnityAsset("Assets/Demo/Script.cs", b"class C {}", "mono"),
    ]
    write_unitypackage(up, assets)
    write_unitypackage(tmp_path / "demo2.unitypackage", assets)
    assert up.read_bytes() == (tmp_path / "demo2.unitypackage").read_bytes(), \
        "unitypackage builds must be deterministic"

    with tarfile.open(up, "r:gz") as tf:
        names = tf.getmembers()
        tops = {m.name.split("/")[0] for m in names}
        assert len(tops) == 3
        for top in tops:
            assert re.fullmatch(r"[0-9a-f]{32}", top), top
            entry = f"{top}/pathname"
            assert any(m.name == entry for m in names), f"missing {entry}"
            path = tf.extractfile(entry).read().decode()
            assert path.startswith("Assets/") and path.isascii()
            meta = tf.extractfile(f"{top}/asset.meta").read().decode()
            assert f"guid: {top}" in meta, "meta guid must equal folder name"
