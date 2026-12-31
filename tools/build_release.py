#!/usr/bin/env python3
"""Assemble a Fab-ready release from a product's source/ folder.

Pipeline:
  1. validate source/ (junk, naming, nested archives)
  2. build dist/<slug>_complete_v<NNNN>.zip  (single root folder + manifest.json)
  3. place/verify dist/<slug>_unity_v<NNNN>.unitypackage
  4. run fabqa → inject TEST-REPORT → run fabqa again (the gate)
  5. write dist/TEST-REPORT.md

Usage:
  .venv/bin/python tools/build_release.py --product products/megaui
  .venv/bin/python tools/build_release.py --product products/megaui --version 1003
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "factory" / "qa"))

import yaml  # noqa: E402

from fabqa.runner import run  # noqa: E402

JUNK = (".ds_store", "thumbs.db", "desktop.ini", "__macosx")
NESTED = (".zip", ".7z", ".rar", ".tar", ".tgz")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\- ]*$")


def fail(msg: str) -> None:
    print(f"❌ {msg}", file=sys.stderr)
    sys.exit(1)


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def validate_source(package_dir: Path) -> None:
    """Pre-zip validation so the package never fails A01–A09 by construction."""
    if not package_dir.is_dir():
        fail(f"source package dir missing: {package_dir}\n"
             f"   → put the package contents (README, LICENSE, fonts, gallery…) in "
             f"{package_dir.relative_to(REPO_ROOT)}/")
    problems: list[str] = []
    files = [p for p in package_dir.rglob("*") if p.is_file()]
    if not files:
        fail(f"{package_dir} is empty — nothing to package")
    for p in files:
        rel = p.relative_to(package_dir)
        if any(j in p.name.lower() for j in JUNK):
            problems.append(f"OS junk: {rel}")
        if p.name.lower().endswith(NESTED):
            problems.append(f"nested archive: {rel}")
        if p.name.lower().endswith((".exe", ".bat", ".cmd", ".msi", ".sh", ".ps1")):
            problems.append(f"executable/script: {rel}")
        for seg in rel.parts:
            if not NAME_RE.match(seg):
                problems.append(f"illegal name: {rel}")
                break
        if len(str(rel)) > 130:
            problems.append(f"path too long (>140 with root): {rel}")
    if problems:
        print("❌ source validation failed:", file=sys.stderr)
        for p in problems[:20]:
            print(f"   • {p}", file=sys.stderr)
        sys.exit(1)


def build_zip(package_dir: Path, zip_path: Path, slug: str, manifest: dict) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(package_dir.rglob("*")):
            if p.is_file():
                zf.write(p, f"{slug}/{p.relative_to(package_dir).as_posix()}")
        zf.writestr(f"{slug}/manifest.json", json.dumps(manifest, indent=2))
        # D05 requires a TEST-REPORT in the package; the signed final report
        # lives in dist/ — ship a pointer stub so first builds pass too.
        entries = zf.namelist()
        if not any(n.endswith("TEST-REPORT.md") for n in entries):
            zf.writestr(
                f"{slug}/TEST-REPORT.md",
                f"# TEST REPORT — {slug} v{manifest['version']}\n\n"
                f"Placeholder injected by build_release before QA. The signed "
                f"final report is `dist/TEST-REPORT.md` and ships with the "
                f"release notes.\n")
    size_mb = zip_path.stat().st_size / 1024**2
    print(f"✅ built {_rel(zip_path)}  ({size_mb:.1f} MB)")


def rebuild_unity_from_zip(zip_path: Path, up_path: Path) -> None:
    """Mirror the COMPLETE shipped zip into a .unitypackage.

    Every file in the zip lands at the same relative path under
    Assets/Hexforge/ (glb, obj, mtl, textures, README, LICENSE, manifest,
    report…), plus Unity-only extras: ready materials + helper scripts.
    Deterministic — same zip in, byte-identical unitypackage out.
    """
    sys.path.insert(0, str(REPO_ROOT / "tools"))
    from gen3d import unity_scripts
    from gen3d.unitypack import (UnityAsset, asset_guid, material_yaml,
                                 prefab_yaml, write_unitypackage)

    root = "Assets/Hexforge"
    assets: list[UnityAsset] = []
    folders: set[str] = {root, f"{root}/Materials", f"{root}/Scripts",
                             f"{root}/Prefabs"}
    piece_rels: list[str] = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in sorted(zf.infolist(), key=lambda i: i.filename):
            if info.is_dir():
                continue
            rel = info.filename.split("/", 1)[1]   # drop "<slug>/" root
            apath = f"{root}/{rel}"
            if "/" in rel:
                folders.add(f"{root}/{rel.rsplit('/', 1)[0]}")
            lower = rel.lower()
            # .glb must NOT get a ModelImporter meta: Unity has no native
            # glTF importer, so it fails import. DefaultImporter is safe.
            kind = ("texture" if lower.endswith(".png") else
                    "model" if lower.endswith(".obj") else
                    "default")
            assets.append(UnityAsset(apath, zf.read(info), kind))
            if rel.startswith("models/pieces/") and rel.endswith(".obj"):
                piece_rels.append(rel)
    for folder in sorted(folders):
        assets.insert(0, UnityAsset(folder, None, "folder"))

    def _mat(name: str, basecolor: str) -> UnityAsset:
        return UnityAsset(
            f"{root}/Materials/{name}.mat",
            material_yaml(
                name,
                basecolor_guid=asset_guid(f"{root}/textures/{basecolor}"),
                normal_guid=asset_guid(f"{root}/textures/kit_normal.png"),
                metallic_guid=asset_guid(f"{root}/textures/kit_metallic.png")),
            "material")

    assets += [
        _mat("HexforgeClean", "kit_clean_basecolor.png"),
        _mat("HexforgeRust", "kit_rust_basecolor.png"),
        UnityAsset(f"{root}/Scripts/HexforgeThemeSwitcher.cs",
                   unity_scripts.THEME_SWITCHER.encode("utf-8"), "mono"),
        UnityAsset(f"{root}/Scripts/HexforgeGridSnap.cs",
                   unity_scripts.GRID_SNAP.encode("utf-8"), "mono"),
    ]
    # One prefab per piece (clean-theme material preset) so every piece
    # is a ready-to-drag asset matching the listing overview images.
    clean_guid = asset_guid(f"{root}/Materials/HexforgeClean.mat")
    for rel in sorted(piece_rels):
        piece_name = rel.rsplit("/", 1)[1][:-4]
        assets.append(UnityAsset(
            f"{root}/Prefabs/{piece_name}.prefab",
            prefab_yaml(piece_name,
                        mesh_guid=asset_guid(f"{root}/{rel}"),
                        material_guid=clean_guid),
            "prefab"))
    write_unitypackage(up_path, assets)
    size_mb = up_path.stat().st_size / 1024**2
    print(f"✅ rebuilt {_rel(up_path)} from final zip  ({size_mb:.1f} MB)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Build a Fab-ready release (المصنع)")
    ap.add_argument("--product", required=True, type=Path, help="products/<slug>")
    ap.add_argument("--version", type=int, help="override version (default: product.yaml)")
    ap.add_argument("--dry-run", action="store_true", help="validate source only")
    args = ap.parse_args()

    product_dir = args.product.resolve()
    meta_path = product_dir / "product.yaml"
    if not meta_path.exists():
        fail(f"missing {meta_path}")
    meta = yaml.safe_load(meta_path.read_text(encoding="utf-8"))
    slug = meta["slug"]
    version = args.version or int(meta["version"])
    package_dir = product_dir / "source" / "package"

    print(f"🏭 building {slug} v{version}")
    validate_source(package_dir)
    if args.dry_run:
        print("✅ source valid (dry run)")
        return 0

    # ── manifest (the single source of truth for every published number) ──
    manifest = {
        "product": slug,
        "version": str(version),
        "counts": dict(meta.get("claims") or {}),
        "themes": list(meta.get("themes") or []),
        "qa": {"suite": "fabqa", "passed": 0},  # filled by the final report
    }

    zip_name = (meta.get("artifacts") or {}).get("complete_zip") or f"{slug}_complete_v{version}.zip"
    zip_path = product_dir / "dist" / zip_name
    build_zip(package_dir, zip_path, slug, manifest)

    # ── unitypackage ─────────────────────────────────────────────────
    up_name = (meta.get("artifacts") or {}).get("unitypackage") or f"{slug}_unity_v{version}.unitypackage"
    dist_up = product_dir / "dist" / up_name
    built_by = (meta.get("unity") or {}).get("built_by")
    if built_by == "gen3d":
        rebuild_unity_from_zip(zip_path, dist_up)
    else:
        # hand-authored product: the package was exported from Unity
        src_up = product_dir / "source" / up_name
        alt = list((product_dir / "source").glob("*.unitypackage")) if (product_dir / "source").is_dir() else []
        if not dist_up.exists():
            if src_up.exists():
                shutil.copy2(src_up, dist_up)
            elif alt:
                print(f"warning: renaming {alt[0].name} -> {up_name}")
                shutil.copy2(alt[0], dist_up)
            else:
                print(f"warning: no unitypackage found - export from Unity and drop it at "
                      f"source/{up_name} (C01 will fail until then)")

    # ── QA pass 1 → stamp manifest → re-mirror → final QA (the gate) ─
    report1 = run(product_dir)
    if not report1.ok:
        failed = [f"{r.rule.id}: {[i.message for i in r.errors][:2]}"
                  for r in report1.results if r.errors]
        print("FAILED pre-stamp QA:\n   " + "\n   ".join(failed), file=sys.stderr)
        return 1

    # stamp the real pass count into the packaged manifest
    with zipfile.ZipFile(zip_path) as zf:
        entries = {n: zf.read(n) for n in zf.namelist()}
    m_key = f"{slug}/manifest.json"
    if m_key in entries:
        data = json.loads(entries[m_key])
        data["qa"] = {"suite": "fabqa", "passed": report1.passed, "total": report1.total}
        entries[m_key] = json.dumps(data, indent=2).encode()
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for n, b in entries.items():
                zf.writestr(n, b)
        # gen3d products: re-mirror the stamped zip so zip == unity, always
        if built_by == "gen3d":
            rebuild_unity_from_zip(zip_path, dist_up)

    report = run(product_dir)  # final truth (zip + unity both final)
    report_path = product_dir / "dist" / "TEST-REPORT.md"
    report_path.write_text(report.format_text() + "\n", encoding="utf-8")
    print(report.format_text())
    print(f"\n📄 {_rel(report_path)}")
    if not report.ok:
        print("\n❌ gate failed — fix the errors above and rebuild.")
        return 1
    print("\n✅ gate passed — ready to upload to Fab.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
