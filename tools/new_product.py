#!/usr/bin/env python3
"""Scaffold a new product in the factory.

Usage:
  .venv/bin/python tools/new_product.py my-cool-pack
  .venv/bin/python tools/new_product.py my-cool-pack --title "My Cool Pack"
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = REPO_ROOT / "factory" / "templates"

DIRS = [
    "listing",
    "media/gallery",
    "media/videos",
    "source/package",
    "dist",
]

LISTING_FILES = {
    "listing/description.md": "description.md.tmpl",
    "listing/tags.txt": "tags.txt.tmpl",
    "listing/listing.yaml": "listing.yaml.tmpl",
}

README = """# {title}

> Scaffolded by `tools/new_product.py`. القالب جاهز — املأ الـ claims وابدأ.

## Checklist
- [ ] Fill `product.yaml` (claims = every number you will print in the listing)
- [ ] Write `listing/description.md` (numbers MUST match claims — fabqa E02)
- [ ] Put package contents in `source/package/`
- [ ] Export Unity package → `source/{slug}_unity_v1001.unitypackage`
- [ ] Add thumbnail → `media/thumbnail.png` (≥1920×1080) + gallery shots
- [ ] `tools/build_release.py --product products/{slug}`
- [ ] `PYTHONPATH=factory/qa .venv/bin/python -m fabqa --product-dir products/{slug}`
- [ ] Upload to Fab following `docs/RELEASE_PROCESS.md`
"""


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def main() -> int:
    ap = argparse.ArgumentParser(description="Scaffold a new Fab product")
    ap.add_argument("slug", help="product slug (e.g. pixel-forge)")
    ap.add_argument("--title", help="listing title (default: title-cased slug)")
    ap.add_argument("--version", type=int, default=1001)
    args = ap.parse_args()

    slug = slugify(args.slug)
    if not slug:
        print("❌ invalid slug", file=sys.stderr)
        return 1
    title = args.title or slug.replace("_", " ").title()
    product_dir = REPO_ROOT / "products" / slug
    if product_dir.exists():
        print(f"❌ {product_dir.relative_to(REPO_ROOT)} already exists", file=sys.stderr)
        return 1

    for d in DIRS:
        (product_dir / d).mkdir(parents=True, exist_ok=True)
    (product_dir / "dist" / ".gitkeep").write_text("", encoding="utf-8")

    subs = {"slug": slug, "title": title, "version": str(args.version)}

    def render(text: str) -> str:
        for k, v in subs.items():
            text = text.replace("{{" + k + "}}", v)
        return text

    product_yaml = render((TEMPLATES / "product.yaml.tmpl").read_text(encoding="utf-8"))
    (product_dir / "product.yaml").write_text(product_yaml, encoding="utf-8")

    for rel, tmpl in LISTING_FILES.items():
        out = product_dir / rel
        out.write_text(render((TEMPLATES / tmpl).read_text(encoding="utf-8")), encoding="utf-8")

    (product_dir / "README.md").write_text(
        render(README.format(title=title, slug=slug)), encoding="utf-8")
    (product_dir / "source" / "package" / "README.md").write_text(
        f"# {title}\n\nPackage root — everything here lands inside the release zip.\n",
        encoding="utf-8")

    print(f"✅ scaffolded products/{slug}/")
    print("   next: edit product.yaml, drop files in source/package/, then run build_release.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
