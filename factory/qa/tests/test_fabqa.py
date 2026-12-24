"""fabqa test suite — every rule gets a pass path and a fail path."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest
import yaml

from fabqa.checks import RULES
from fabqa.imageinfo import jpeg_size, png_size, probe
from fabqa.runner import run

from conftest import (SLUG, VERSION, make_jpeg_bytes, make_obj_bytes, make_png,
                      write_description)


def result(report, rule_id: str):
    for r in report.results:
        if r.rule.id == rule_id:
            return r
    raise AssertionError(f"rule {rule_id} not found")


def rewrite_zip(path: Path, *, mutate=None, add: dict[str, bytes] | None = None,
                remove: tuple[str, ...] = ()) -> None:
    with zipfile.ZipFile(path) as zf:
        entries = {n: zf.read(n) for n in zf.namelist()}
    for n in remove:
        entries.pop(n, None)
    if add:
        entries.update(add)
    if mutate:
        entries = mutate(entries)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for n, data in entries.items():
            zf.writestr(n, data)


# ── meta ─────────────────────────────────────────────────────────────

def test_rule_counts():
    ids = [r.id for r in RULES]
    core = [r for r in RULES if r.group != "3d"]
    three_d = [r for r in RULES if r.group == "3d"]
    assert len(core) == 34, f"expected 34 core rules, got {len(core)}: {ids}"
    assert len(three_d) == 7, f"expected 7 3D rules, got {len(three_d)}"
    assert len(set(ids)) == len(RULES), "duplicate rule ids"


def test_clean_release_passes_all_34(release: Path):
    report = run(release)
    failed = [(r.rule.id, [i.message for i in r.errors]) for r in report.results if r.errors]
    assert report.failed == 0, f"clean fixture should pass, failed: {failed}"
    assert report.applicable == 34
    assert report.passed == 34
    assert report.skipped == 7, "G-group must be skipped for a 2D product"


# ── A: archive ───────────────────────────────────────────────────────

def test_a01_missing_zip(release: Path):
    (release / "dist" / f"{SLUG}_complete_v{VERSION}.zip").unlink()
    report = run(release)
    assert result(report, "A01").status == "fail"


def test_a03_nested_archive(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"
    rewrite_zip(zpath, add={f"{SLUG}/bonus_pack.zip": b"PK\x05\x06" + b"\x00" * 18})
    report = run(release)
    assert result(report, "A03").status == "fail"


def test_a04_multiple_roots(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"
    rewrite_zip(zpath, add={"extra_root/README.md": b"x"})
    report = run(release)
    assert result(report, "A04").status == "fail"


def test_a06_os_junk(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"
    rewrite_zip(zpath, add={f"{SLUG}/.DS_Store": b"junk"})
    report = run(release)
    assert result(report, "A06").status == "fail"


def test_a07_executable(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"
    rewrite_zip(zpath, add={f"{SLUG}/setup.exe": b"MZ"})
    report = run(release)
    assert result(report, "A07").status == "fail"


# ── B: naming ────────────────────────────────────────────────────────

def test_b01_non_ascii_name(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"
    rewrite_zip(zpath, add={f"{SLUG}/ملف_عربي.png": b"\x89PNG"})
    report = run(release)
    assert result(report, "B01").status == "fail"


def test_b01_space_is_warning(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"
    rewrite_zip(zpath, add={f"{SLUG}/dark fantasy/panel.png": b"\x89PNG"})
    report = run(release)
    r = result(report, "B01")
    assert r.status == "warn", "spaces should warn, not fail"
    assert report.failed == 0


def test_b02_vague_folder(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"
    rewrite_zip(zpath, add={f"{SLUG}/Assets/thing.png": b"\x89PNG"})
    report = run(release)
    assert result(report, "B02").status == "fail"


def test_b04_version_skew_warns(release: Path):
    old = release / "dist" / f"{SLUG}_unity_v{VERSION}.unitypackage"
    new = release / "dist" / f"{SLUG}_unity_v999.unitypackage"
    old.rename(new)
    meta_path = release / "product.yaml"
    meta = yaml.safe_load(meta_path.read_text())
    meta["artifacts"]["unitypackage"] = new.name
    meta_path.write_text(yaml.safe_dump(meta, sort_keys=False))
    report = run(release)
    r = result(report, "B04")
    assert r.status == "warn", "version skew must be a warning"
    assert report.failed == 0


def test_b05_temp_file(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"
    rewrite_zip(zpath, add={f"{SLUG}/notes.txt.bak": b"x"})
    report = run(release)
    assert result(report, "B05").status == "fail"


# ── C: unity ─────────────────────────────────────────────────────────

def test_c01_missing_unitypackage(release: Path):
    (release / "dist" / f"{SLUG}_unity_v{VERSION}.unitypackage").unlink()
    report = run(release)
    assert result(report, "C01").status == "fail"


def test_c02_bad_guid_layout(release: Path):
    import io
    import tarfile
    up = release / "dist" / f"{SLUG}_unity_v{VERSION}.unitypackage"
    with tarfile.open(up, "w:gz") as tf:
        info = tarfile.TarInfo(name="not-a-guid/asset")
        info.size = 3
        tf.addfile(info, io.BytesIO(b"bad"))
    report = run(release)
    assert result(report, "C02").status == "fail"


def test_c05_version_mismatch_in_description(release: Path):
    write_description(release / "listing" / "description.md")  # says 2023.x → clean
    report = run(release)
    assert result(report, "C05").status == "pass"

    # live-listing bug: description claims 2021.3, meta says 2023.x
    desc = (release / "listing" / "description.md")
    desc.write_text(desc.read_text().replace("Unity 2023.x", "Unity 2021.3+"))
    report = run(release)
    assert result(report, "C05").status == "fail"


# ── D: docs ──────────────────────────────────────────────────────────

def test_d01_missing_readme(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"
    rewrite_zip(zpath, remove=(f"{SLUG}/README.md",))
    report = run(release)
    assert result(report, "D01").status == "fail"


def test_d03_font_without_license(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"
    rewrite_zip(zpath, add={f"{SLUG}/vendor/ExtraFont.ttf": b"\x00\x01\x00\x00"})
    report = run(release)
    assert result(report, "D03").status == "fail"


def test_d04_manifest_tampered(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"

    def mutate(entries: dict[str, bytes]) -> dict[str, bytes]:
        key = f"{SLUG}/manifest.json"
        data = json.loads(entries[key])
        data["counts"]["components"] = 9999
        entries[key] = json.dumps(data).encode()
        return entries

    rewrite_zip(zpath, mutate=mutate)
    report = run(release)
    assert result(report, "D04").status == "pass"  # still valid JSON…
    assert result(report, "E01").status == "fail"  # …but claims disagree


def test_d05_missing_test_report(release: Path):
    zpath = release / "dist" / f"{SLUG}_complete_v{VERSION}.zip"
    rewrite_zip(zpath, remove=(f"{SLUG}/TEST-REPORT.md",))
    report = run(release)
    assert result(report, "D05").status == "fail"


# ── E: claims ────────────────────────────────────────────────────────

def test_e02_description_number_drift(release: Path):
    write_description(release / "listing" / "description.md", icons=200)  # claims say 244
    report = run(release)
    r = result(report, "E02")
    assert r.status == "fail"
    assert any("icons" in i.message for i in r.errors)


def test_e02_qa_claim_drift(release: Path):
    write_description(release / "listing" / "description.md", qa=30)
    report = run(release)
    assert result(report, "E02").status == "fail"


def test_e04_layouts_times_themes(release: Path):
    meta_path = release / "product.yaml"
    meta = yaml.safe_load(meta_path.read_text())
    meta["claims"]["screens"] = 100  # 21 × 4 ≠ 100
    meta_path.write_text(yaml.safe_dump(meta, sort_keys=False))
    report = run(release)
    assert result(report, "E04").status == "fail"


# ── F: listing & media ───────────────────────────────────────────────

def test_f01_missing_tags(release: Path):
    (release / "listing" / "tags.txt").write_text("Gui\n", encoding="utf-8")
    report = run(release)
    assert result(report, "F01").status == "fail"


def test_f02_thumbnail_too_small(release: Path):
    make_png(release / "media" / "thumbnail.png", 800, 450)
    report = run(release)
    r = result(report, "F02")
    assert r.status == "fail"
    assert any("800" in i.message for i in r.errors)


def test_f03_gallery_image_too_small(release: Path):
    make_png(release / "media" / "gallery" / "tiny.png", 640, 360)
    report = run(release)
    assert result(report, "F03").status == "fail"


def test_f05_ai_disclosure_missing(release: Path):
    write_description(release / "listing" / "description.md", ai=False)
    report = run(release)
    assert result(report, "F05").status == "fail"


# ── image header parsing ─────────────────────────────────────────────

def test_imageinfo_png(tmp_path: Path):
    p = tmp_path / "x.png"
    make_png(p, 2560, 1440)
    assert probe(p) == (2560, 1440)
    assert png_size(p.read_bytes()) == (2560, 1440)


def test_imageinfo_jpeg():
    assert jpeg_size(make_jpeg_bytes(1920, 1080)) == (1920, 1080)
    assert jpeg_size(b"not a jpeg") is None


# ── CLI ──────────────────────────────────────────────────────────────

def test_cli_success(release: Path, capsys):
    from fabqa.cli import main
    rc = main(["--product-dir", str(release)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "34/34" in out


def test_cli_failure(release: Path, capsys):
    from fabqa.cli import main
    (release / "dist" / f"{SLUG}_complete_v{VERSION}.zip").unlink()
    rc = main(["--product-dir", str(release)])
    assert rc == 1


def test_cli_missing_dir(capsys):
    from fabqa.cli import main
    rc = main(["--product-dir", "/nonexistent/path"])
    assert rc == 2


def test_cli_json(release: Path, capsys):
    from fabqa.cli import main
    rc = main(["--product-dir", str(release), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["ok"] is True
    assert payload["applicable"] == 34
    assert payload["skipped"] == 7


# ── 3D profile (G rules) ─────────────────────────────────────────────

def test_3d_clean_release_passes(release3d: Path):
    report = run(release3d)
    failed = [(r.rule.id, [i.message for i in r.errors]) for r in report.results if r.errors]
    assert report.failed == 0, f"clean 3D fixture should pass, failed: {failed}"
    assert report.skipped == 6, "C-group must be skipped when no Unity format ships"
    assert report.applicable == 35          # 41 total − 6 skipped
    g_status = {r.rule.id: r.status for r in report.results if r.rule.group == "3d"}
    assert all(s == "pass" for s in g_status.values()), g_status


def test_3d_g01_unknown_format(release3d: Path):
    lp = release3d / "listing" / "listing.yaml"
    listing = yaml.safe_load(lp.read_text())
    listing["formats"].append({"type": "magic_format"})
    lp.write_text(yaml.safe_dump(listing, sort_keys=False))
    report = run(release3d)
    assert result(report, "G01").status == "fail"


def test_3d_g02_bad_texture_name(release3d: Path):
    zpath = release3d / "dist" / "hexforge_complete_v1001.zip"
    rewrite_zip(zpath, add={"hexforge/textures/random_noise.png": b"\x89PNG"})
    report = run(release3d)
    assert result(report, "G02").status == "fail"


def test_3d_g03_non_power_of_two(release3d: Path):
    zpath = release3d / "dist" / "hexforge_complete_v1001.zip"
    tmp = release3d / ".." / "pot.png"
    make_png(Path(tmp).resolve(), 1000, 500)
    rewrite_zip(zpath, add={"hexforge/textures/panel_b_roughness.png": Path(tmp).resolve().read_bytes()})
    report = run(release3d)
    assert result(report, "G03").status == "fail"


def test_3d_g04_missing_overview(release3d: Path):
    (release3d / "media" / "overview.png").unlink()
    report = run(release3d)
    assert result(report, "G04").status == "fail"


def test_3d_g05_absolute_path_reference(release3d: Path):
    zpath = release3d / "dist" / "hexforge_complete_v1001.zip"
    rewrite_zip(zpath, add={"hexforge/models/decal_a.obj":
                            make_obj_bytes(extra=b"map_Kd C:\\Users\\me\\tex.png\n")})
    report = run(release3d)
    assert result(report, "G05").status == "fail"


def test_3d_g06_corrupt_glb(release3d: Path):
    zpath = release3d / "dist" / "hexforge_complete_v1001.zip"
    rewrite_zip(zpath, add={"hexforge/models/broken.glb": b"XXXX" + b"\x00" * 20})
    report = run(release3d)
    assert result(report, "G06").status == "fail"


def test_3d_g07_declared_fbx_missing(release3d: Path):
    zpath = release3d / "dist" / "hexforge_complete_v1001.zip"
    rewrite_zip(zpath, remove=("hexforge/models/crate_a.fbx",))
    report = run(release3d)
    assert result(report, "G07").status == "fail"


def test_2d_product_skips_3d_rules(release: Path):
    report = run(release)
    g = [r for r in report.results if r.rule.group == "3d"]
    assert len(g) == 7 and all(r.status == "skip" for r in g)
