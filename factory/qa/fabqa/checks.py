"""The 34 fabqa rules — Fab's official requirements, automated.

Every rule carries the official documentation URL it enforces.
Rule count is asserted by tests: keep in sync with docs + README.
"""

from __future__ import annotations

import json
import re
import struct
import tarfile
import zipfile
from pathlib import Path

from .imageinfo import probe
from .model import Context, Issue, Rule, Severity, slugify

# ── Official sources ─────────────────────────────────────────────────
DOCS_STRUCTURE = (
    "https://dev.epicgames.com/documentation/fab/"
    "asset-file-format-and-structure-requirements-in-fab"
)
DOCS_PUBLISHING = (
    "https://dev.epicgames.com/documentation/en-us/fab/"
    "publishing-assets-for-sale-or-free-download-in-fab"
)
DOCS_PUBLISHER = (
    "https://dev.epicgames.com/documentation/fab/publisher-get-started-in-fab"
)
DOCS_ROOT = "https://dev.epicgames.com/documentation/en-us/fab"

# ── Constants from the official docs ─────────────────────────────────
MAX_PATH_LEN = 140               # "Keep every asset file path to 140 characters or less"
MAX_ADDITIONAL_FILE = 6 * 1024**3   # "For Additional Files, the size limit is 6GB"
MAX_IMAGE_BYTES = 3 * 1024**2       # "File size: less than 3MB"
MAX_GALLERY_TOTAL = 25 * 1024**2    # "2D images in the media gallery must be less than 25MB"
MAX_VIDEO_BYTES = 300 * 1024**2     # "Maximum file size: 300MB"
MIN_IMAGE = (1920, 1080)            # "Minimum Image size: 1920 x 1080 pixels"
VIDEO_EXTS = {".mp4", ".mov", ".webm"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg"}
NESTED_ARCHIVE_EXTS = (".zip", ".7z", ".rar", ".tar", ".tgz", ".tar.gz")
EXECUTABLE_EXTS = {".exe", ".bat", ".cmd", ".msi", ".com", ".scr", ".app"}
SCRIPT_EXTS = {".sh", ".ps1"}
BINARY_EXTS = {".dll", ".so", ".dylib"}
TEMP_EXTS = {".tmp", ".bak", ".orig", ".rej", ".swp", ".swo", ".crdownload"}
OS_JUNK = (".ds_store", "thumbs.db", "desktop.ini", "__macosx")
VAGUE_NAMES = {
    "assets", "newfolder", "new folder", "temp", "tmp", "misc", "stuff",
    "folder", "dir", "files", "file", "data", "new", "untitled", "unnamed",
    "output", "final", "stuff2", "asdf", "test",
}
WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
NAME_SAFE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\- ]*$")
NAME_STRICT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]*$")

RULES: list[Rule] = []


def rule(rule_id: str, title: str, group: str, source: str,
         when: "Callable[[Context], bool] | None" = None):
    def deco(fn):
        RULES.append(Rule(rule_id, title, group, source, fn, when))
        return fn
    return deco


# ── profile predicates ───────────────────────────────────────────────

def is_3d(ctx: Context) -> bool:
    return str(ctx.meta.get("type", "2d")) == "3d"


def unity_applicable(ctx: Context) -> bool:
    if (ctx.meta.get("artifacts") or {}).get("unitypackage"):
        return True
    return any(str(f.get("type", "")).lower() == "unity"
               for f in (ctx.listing.get("formats") or []))


def _norm(name: str) -> str:
    return slugify(name)


def _zip_names(ctx: Context) -> tuple[Path | None, list[str]]:
    zpath = ctx.complete_zip
    if zpath is None or not zpath.exists():
        return None, []
    with zipfile.ZipFile(zpath) as zf:
        return zpath, [n for n in zf.namelist() if n]


def _roots(names: list[str]) -> set[str]:
    roots: set[str] = set()
    for n in names:
        n = n.lstrip("./")
        if n:
            roots.add(n.split("/")[0])
    return roots


def _load_manifest(ctx: Context) -> tuple[dict | None, str]:
    """Find and parse manifest.json (or .yaml) inside the package zip."""
    zpath = ctx.complete_zip
    if zpath is None or not zpath.exists():
        return None, "package zip missing"
    with zipfile.ZipFile(zpath) as zf:
        candidates = [
            n for n in zf.namelist()
            if Path(n).name.lower() in {"manifest.json", "manifest.yaml", "manifest.yml"}
            and n.count("/") <= 1
        ]
        if not candidates:
            return None, "manifest.json not found at package root"
        raw = zf.read(candidates[0])
    try:
        if candidates[0].lower().endswith(".json"):
            data = json.loads(raw.decode("utf-8"))
        else:
            import yaml
            data = yaml.safe_load(raw.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 — any parse failure is a finding
        return None, f"manifest unparseable: {exc}"
    if not isinstance(data, dict):
        return None, "manifest root must be an object"
    return data, ""


# ════════════════════════════════════════════════════════════════════
# A — Archive structure (9)
# ════════════════════════════════════════════════════════════════════

@rule("A01", "Complete package zip exists in dist/", "archive", DOCS_STRUCTURE)
def a01_zip_present(ctx: Context) -> list[Issue]:
    if ctx.complete_zip is None:
        return [Issue("product.yaml → artifacts.complete_zip is not set")]
    if not ctx.complete_zip.exists():
        return [Issue(f"missing artifact: dist/{ctx.complete_zip.name}")]
    return []


@rule("A02", "Archive is not password-protected", "archive", DOCS_STRUCTURE)
def a02_zip_not_encrypted(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    if not names:
        return []
    with zipfile.ZipFile(ctx.complete_zip) as zf:  # type: ignore[arg-type]
        locked = [i.filename for i in zf.infolist() if i.flag_bits & 0x1]
    if locked:
        return [Issue(f"encrypted entries (no passwords allowed): {locked[:3]}")]
    return []


@rule("A03", "No nested archives inside the package", "archive", DOCS_STRUCTURE)
def a03_no_nested_archives(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    bad = [n for n in names if n.lower().endswith(NESTED_ARCHIVE_EXTS)]
    return [Issue(f"nested archive: {n}", path=n) for n in bad[:5]]


@rule("A04", "Exactly one root folder in the archive", "archive", DOCS_STRUCTURE)
def a04_single_root(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    if not names:
        return [Issue("archive is empty")]
    issues: list[Issue] = []
    roots = _roots(names)
    if len(roots) != 1:
        issues.append(Issue(f"expected 1 root folder, found {len(roots)}: {sorted(roots)[:6]}"))
    loose = [n for n in names if n.lstrip("./") and "/" not in n.lstrip("./")]
    if loose:
        issues.append(Issue(f"files directly at archive root (must be inside the root folder): {loose[:3]}"))
    return issues


@rule("A05", "Root folder is named after the product", "archive", DOCS_STRUCTURE)
def a05_root_named_product(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    if not names:
        return []
    roots = _roots(names)
    if len(roots) != 1:
        return []  # A04 already reports this
    root = next(iter(roots))
    if _norm(root) != _norm(ctx.slug):
        return [Issue(f"root folder '{root}' should be named after product slug '{ctx.slug}'")]
    return []


@rule("A06", "No OS junk files (.DS_Store, Thumbs.db, __MACOSX)", "archive", DOCS_STRUCTURE)
def a06_no_os_junk(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    bad = [n for n in names if any(j in n.lower() for j in OS_JUNK) or n.split("/")[-1].startswith("~$")]
    return [Issue(f"OS junk: {n}", path=n) for n in bad[:5]]


@rule("A07", "No executables in a content package", "archive", DOCS_STRUCTURE)
def a07_no_executables(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    issues: list[Issue] = []
    allow_binaries = bool(ctx.meta.get("allows_binaries") or ctx.meta.get("code_plugin"))
    for n in names:
        low = n.lower()
        if low.endswith(tuple(EXECUTABLE_EXTS)):
            issues.append(Issue(f"executable: {n}", path=n))
        elif low.endswith(tuple(SCRIPT_EXTS)):
            issues.append(Issue(f"script file (justify in listing or remove): {n}",
                                severity=Severity.WARNING, path=n))
        elif low.endswith(tuple(BINARY_EXTS)) and not allow_binaries:
            issues.append(Issue(f"binary library (content products must be code-free): {n}", path=n))
    return issues


@rule("A08", "File paths ≤ 140 characters", "archive", DOCS_STRUCTURE)
def a08_path_length(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    long = sorted((n for n in names if len(n) > MAX_PATH_LEN), key=len, reverse=True)
    if long:
        return [Issue(f"path too long ({len(long[0])} > {MAX_PATH_LEN}): {long[0][:100]}…", path=long[0])]
    return []


@rule("A09", "Archive within the 6 GB size limit", "archive", DOCS_STRUCTURE)
def a09_size_limit(ctx: Context) -> list[Issue]:
    if ctx.complete_zip is None or not ctx.complete_zip.exists():
        return []
    limit = ctx.limit("complete_zip_max_bytes", MAX_ADDITIONAL_FILE)
    size = ctx.complete_zip.stat().st_size
    if size > limit:
        return [Issue(f"{ctx.complete_zip.name} is {size / 1024**3:.2f} GB > limit {limit / 1024**3:.2f} GB")]
    return []


# ════════════════════════════════════════════════════════════════════
# B — Naming (5)
# ════════════════════════════════════════════════════════════════════

@rule("B01", "Names are English/alphanumeric (no Arabic, no symbols)", "naming", DOCS_STRUCTURE)
def b01_names_ascii(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    issues: list[Issue] = []
    for n in names:
        for seg in n.lstrip("./").split("/"):
            if not seg:
                continue
            if not NAME_SAFE_RE.match(seg):
                issues.append(Issue(f"illegal characters in name: '{seg}'", path=n))
            elif not NAME_STRICT_RE.match(seg):
                issues.append(Issue(f"spaces in name (UEFN rule: alphanumeric + underscore): '{seg}'",
                                    severity=Severity.WARNING, path=n))
            if seg.startswith("."):
                issues.append(Issue(f"hidden file: {seg}", severity=Severity.WARNING, path=n))
        if len(issues) >= 8:
            break
    return issues


@rule("B02", "No vague folder names (Assets, temp, misc…)", "naming", DOCS_STRUCTURE)
def b02_no_vague_names(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    issues: list[Issue] = []
    for n in names:
        for seg in n.lstrip("./").split("/"):
            base = seg.rsplit(".", 1)[0].strip().lower() if seg else ""
            if base in VAGUE_NAMES:
                issues.append(Issue(f"vague name: '{seg}' — name it after what it contains", path=n))
    return issues


@rule("B03", "No Windows-reserved device names", "naming", DOCS_STRUCTURE)
def b03_reserved_names(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    issues: list[Issue] = []
    for n in names:
        for seg in n.lstrip("./").split("/"):
            base = seg.rsplit(".", 1)[0].upper()
            if base in WINDOWS_RESERVED:
                issues.append(Issue(f"reserved name: '{seg}'", path=n))
    return issues


@rule("B04", "Artifact filenames follow slug_vNNNN convention", "naming", DOCS_STRUCTURE)
def b04_artifact_naming(ctx: Context) -> list[Issue]:
    issues: list[Issue] = []
    versions: dict[str, int] = {}

    zip_name = (ctx.meta.get("artifacts") or {}).get("complete_zip", "")
    m = re.fullmatch(rf"{re.escape(ctx.slug)}_complete_v(\d+)\.zip", zip_name)
    if not m:
        issues.append(Issue(f"complete zip must be named {ctx.slug}_complete_v<NNNN>.zip (got '{zip_name}')"))
    else:
        versions["zip"] = int(m.group(1))

    up_name = (ctx.meta.get("artifacts") or {}).get("unitypackage")
    if up_name:  # optional — only products that ship Unity validate this half
        m2 = re.fullmatch(rf"{re.escape(ctx.slug)}_unity_v(\d+)\.unitypackage", str(up_name))
        if not m2:
            issues.append(Issue(f"unitypackage must be named {ctx.slug}_unity_v<NNNN>.unitypackage (got '{up_name}')"))
        else:
            versions["unitypackage"] = int(m2.group(1))

    if ctx.version:
        versions["product.yaml"] = ctx.version
    if len(set(versions.values())) > 1:
        detail = ", ".join(f"{k}=v{v}" for k, v in versions.items())
        issues.append(Issue(f"version skew across artifacts: {detail} — one release, one version",
                            severity=Severity.WARNING))
    return issues


@rule("B05", "No temp/backup files in the package", "naming", DOCS_STRUCTURE)
def b05_no_temp_files(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    bad = [n for n in names
           if n.lower().endswith(tuple(TEMP_EXTS)) or n.endswith("~")]
    return [Issue(f"temp/backup file: {n}", path=n) for n in bad[:5]]


# ════════════════════════════════════════════════════════════════════
# C — Unity package (6)
# ════════════════════════════════════════════════════════════════════

def _unitypathnames(path: Path) -> tuple[list[str], list[str]]:
    """Return (all pathnames, layout errors) from a .unitypackage tarball."""
    pathnames: list[str] = []
    errors: list[str] = []
    try:
        with tarfile.open(path, "r:gz") as tf:
            members = [m for m in tf.getmembers() if m.name]
            tops: dict[str, bool] = {}
            for m in members:
                top = m.name.split("/")[0]
                tops.setdefault(top, False)
                if m.name.endswith("/pathname"):
                    tops[top] = True
                    try:
                        pathnames.append(tf.extractfile(m).read().decode("utf-8", "replace").strip())  # type: ignore[union-attr]
                    except Exception:  # noqa: BLE001
                        errors.append(f"unreadable pathname: {m.name}")
            for top, has_path in tops.items():
                if not re.fullmatch(r"[0-9a-f]{32}", top):
                    errors.append(f"entry '{top}' is not a GUID folder")
                elif not has_path:
                    errors.append(f"GUID folder '{top}' missing pathname")
    except tarfile.TarError as exc:
        errors.append(f"not a readable .unitypackage (tar.gz): {exc}")
    return pathnames, errors


@rule("C01", "Unity package artifact exists", "unity", DOCS_STRUCTURE, when=unity_applicable)
def c01_unitypackage_present(ctx: Context) -> list[Issue]:
    if ctx.unitypackage is None:
        return [Issue("product.yaml → artifacts.unitypackage is not set")]
    if not ctx.unitypackage.exists():
        return [Issue(f"missing artifact: dist/{ctx.unitypackage.name}")]
    return []


@rule("C02", "Unity package uses GUID-folder layout", "unity", DOCS_STRUCTURE, when=unity_applicable)
def c02_guid_layout(ctx: Context) -> list[Issue]:
    if ctx.unitypackage is None or not ctx.unitypackage.exists():
        return []
    _, errors = _unitypathnames(ctx.unitypackage)
    return [Issue(e) for e in errors[:6]]


@rule("C03", "Unity paths are relative (no drive letters / .. / absolutes)", "unity", DOCS_STRUCTURE, when=unity_applicable)
def c03_no_absolute_paths(ctx: Context) -> list[Issue]:
    if ctx.unitypackage is None or not ctx.unitypackage.exists():
        return []
    pathnames, _ = _unitypathnames(ctx.unitypackage)
    issues: list[Issue] = []
    for p in pathnames:
        if p.startswith("/") or re.match(r"^[A-Za-z]:[\\/]", p):
            issues.append(Issue(f"absolute path in package: {p}"))
        elif ".." in p.split("/"):
            issues.append(Issue(f"path escapes with '..': {p}"))
        elif "\\" in p:
            issues.append(Issue(f"backslash path (use forward slashes): {p}",
                                severity=Severity.WARNING))
    return issues[:6]


@rule("C04", "Unity pathnames are ASCII-only", "unity", DOCS_STRUCTURE, when=unity_applicable)
def c04_pathname_ascii(ctx: Context) -> list[Issue]:
    if ctx.unitypackage is None or not ctx.unitypackage.exists():
        return []
    pathnames, _ = _unitypathnames(ctx.unitypackage)
    bad = [p for p in pathnames if not p.isascii()]
    return [Issue(f"non-ASCII path in package: {p!r}") for p in bad[:6]]


@rule("C05", "Unity min-version declared and consistent with description", "unity", DOCS_PUBLISHING, when=unity_applicable)
def c05_min_version(ctx: Context) -> list[Issue]:
    issues: list[Issue] = []
    declared = str((ctx.meta.get("unity") or {}).get("min_version", "")).strip()
    if not declared:
        return [Issue("product.yaml → unity.min_version is not set")]
    declared_major = declared.split(".")[0].removesuffix(".x")
    for m in re.finditer(r"Unity\s+(20\d\d)(?:\.(\d+))?", ctx.description):
        found = m.group(1)
        if found != declared_major:
            issues.append(Issue(
                f"description says Unity {found}, format table/meta says {declared} "
                f"— buyers will hit import errors (see KNOWN_ISSUES)"
            ))
            break
    return issues


@rule("C06", "Unity package within size limit", "unity", DOCS_STRUCTURE, when=unity_applicable)
def c06_unitypackage_size(ctx: Context) -> list[Issue]:
    if ctx.unitypackage is None or not ctx.unitypackage.exists():
        return []
    limit = ctx.limit("unitypackage_max_bytes", MAX_ADDITIONAL_FILE)
    size = ctx.unitypackage.stat().st_size
    if size > limit:
        return [Issue(f"{ctx.unitypackage.name} is {size / 1024**3:.2f} GB > limit {limit / 1024**3:.2f} GB")]
    return []


# ════════════════════════════════════════════════════════════════════
# D — Documentation inside the package (5)
# ════════════════════════════════════════════════════════════════════

def _has_file(ctx: Context, prefixes: tuple[str, ...], max_depth: int = 2) -> bool:
    _, names = _zip_names(ctx)
    for n in names:
        base = Path(n).name.upper()
        if any(base.startswith(p) for p in prefixes) and n.count("/") <= max_depth:
            return True
    return False


@rule("D01", "README included in package", "docs", DOCS_PUBLISHER)
def d01_readme(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    if not names:
        return [Issue("cannot check README — package zip missing")]
    return [] if _has_file(ctx, ("README",)) else [Issue("README* file missing at package root")]


@rule("D02", "LICENSE included in package", "docs", DOCS_PUBLISHER)
def d02_license(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    if not names:
        return [Issue("cannot check LICENSE — package zip missing")]
    return [] if _has_file(ctx, ("LICENSE", "LICENCE", "COPYING")) else \
        [Issue("LICENSE/COPYING file missing at package root")]


@rule("D03", "Fonts ship with their OFL/license file", "docs", DOCS_PUBLISHER)
def d03_fonts_license(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    fonts = [n for n in names if n.lower().endswith((".ttf", ".otf", ".woff", ".woff2"))]
    if not fonts:
        return []
    license_files = [
        n for n in names
        if Path(n).name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "OFL"))
    ]
    issues: list[Issue] = []
    for f in fonts:
        font_dir = "/".join(f.split("/")[:-1])
        # a font license must live INSIDE the font's own folder (or below it)
        ok = any(
            (n.startswith(font_dir + "/") if font_dir else "/" not in n.rstrip("/"))
            and n != f
            for n in license_files
        )
        if not ok:
            issues.append(Issue(f"font '{f}' has no LICENSE/OFL file in its own folder"))
    return issues[:5]


@rule("D04", "manifest.json valid and matches product", "docs", DOCS_PUBLISHING)
def d04_manifest(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    if not names:
        return [Issue("cannot check manifest — package zip missing")]
    data, err = _load_manifest(ctx)
    if data is None:
        return [Issue(err)]
    issues: list[Issue] = []
    for key in ("product", "version", "counts", "themes", "qa"):
        if key not in data:
            issues.append(Issue(f"manifest missing required key '{key}'"))
    if data.get("product") and _norm(str(data["product"])) != _norm(ctx.slug):
        issues.append(Issue(f"manifest.product '{data['product']}' != slug '{ctx.slug}'"))
    if "version" in data and str(data["version"]) != str(ctx.version):
        issues.append(Issue(f"manifest.version '{data['version']}' != product version {ctx.version}"))
    if "counts" in data and not isinstance(data["counts"], dict):
        issues.append(Issue("manifest.counts must be an object"))
    if "qa" in data and not isinstance(data.get("qa"), dict):
        issues.append(Issue("manifest.qa must be an object"))
    return issues


@rule("D05", "TEST-REPORT included in package", "docs", DOCS_PUBLISHER)
def d05_test_report(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    if not names:
        return [Issue("cannot check TEST-REPORT — package zip missing")]
    ok = any(Path(n).name.upper().replace("_", "-").startswith("TEST-REPORT") for n in names if n.count("/") <= 2)
    return [] if ok else [Issue("TEST-REPORT* file missing at package root")]


# ════════════════════════════════════════════════════════════════════
# E — Claims integrity (4)
# ════════════════════════════════════════════════════════════════════

@rule("E01", "product.yaml claims == manifest counts", "claims", DOCS_PUBLISHING)
def e01_claims_match_manifest(ctx: Context) -> list[Issue]:
    data, err = _load_manifest(ctx)
    if data is None:
        return [Issue(err)]
    counts = data.get("counts") or {}
    claims = ctx.claims
    issues: list[Issue] = []
    for key, value in claims.items():
        if key not in counts:
            issues.append(Issue(f"claim '{key}' missing from manifest.counts"))
        elif counts[key] != value:
            issues.append(Issue(f"claim {key}={value} but manifest.counts={counts[key]}"))
    for key in counts:
        if key not in claims:
            issues.append(Issue(f"manifest.counts '{key}' has no matching claim in product.yaml",
                                severity=Severity.WARNING))
    return issues


@rule("E02", "Every number in the description matches the claims", "claims", DOCS_PUBLISHING)
def e02_description_numbers(ctx: Context) -> list[Issue]:
    desc = ctx.description
    if not desc.strip():
        return [Issue("listing description missing")]
    claims = ctx.claims
    labels = {
        "components": "components",
        "designs": "designs",
        "screens": "screens",
        "screen_layouts": "layouts",
        "icons": "icons",
        "themes": "themes",
        # 3D product vocabulary
        "pieces": "pieces",
        "props": "props",
        "textures": "textures",
        "materials": "materials",
    }
    issues: list[Issue] = []
    for key, label in labels.items():
        if key not in claims:
            continue
        found_num: int | None = None
        for m in re.finditer(rf"(\d[\d,]*)\s*[^0-9]{{0,20}}{label}", desc, re.IGNORECASE):
            # skip resolution speak: "4K textures", "2K normal maps"
            if desc[m.start(1) + len(m.group(1)):m.start(1) + len(m.group(1)) + 1].lower() == "k":
                continue
            found_num = int(m.group(1).replace(",", ""))
            break
        if found_num is None:
            issues.append(Issue(f"description never states '{label}' — add it or drop the claim"))
            continue
        if found_num != claims[key]:
            issues.append(Issue(f"description says {found_num} {label}, claims say {claims[key]}"))
    qa = claims.get("qa_checks")
    if qa is not None:
        m = re.search(r"(\d+)\s*/\s*(\d+)\s*passed", desc, re.IGNORECASE)
        if not m:
            issues.append(Issue("description never states QA result 'N/N passed'"))
        elif int(m.group(1)) != qa or int(m.group(2)) != qa:
            issues.append(Issue(f"description QA claim {m.group(0)} != claims.qa_checks={qa}"))
    return issues


@rule("E03", "All themes complete and consistent (meta ↔ claims ↔ manifest)", "claims", DOCS_PUBLISHING)
def e03_themes_complete(ctx: Context) -> list[Issue]:
    issues: list[Issue] = []
    themes = list(ctx.meta.get("themes") or [])
    claim_themes = ctx.claims.get("themes")
    if not themes:
        issues.append(Issue("product.yaml → themes list is empty"))
    if len(set(themes)) != len(themes):
        issues.append(Issue("duplicate theme names in product.yaml"))
    if claim_themes is not None and len(themes) != claim_themes:
        issues.append(Issue(f"{len(themes)} themes listed but claims.themes={claim_themes}"))
    data, err = _load_manifest(ctx)
    if data is not None:
        m_themes = data.get("themes") or []
        if claim_themes is not None and len(m_themes) != claim_themes:
            issues.append(Issue(f"manifest lists {len(m_themes)} themes, claims say {claim_themes}"))
        if sorted(map(_norm, m_themes)) != sorted(map(_norm, themes)):
            issues.append(Issue("manifest.themes differ from product.yaml themes"))
    elif err:
        issues.append(Issue(err))
    return issues


@rule("E04", "Screens = layouts × themes, manifest agrees", "claims", DOCS_PUBLISHING)
def e04_screens_consistent(ctx: Context) -> list[Issue]:
    claims = ctx.claims
    issues: list[Issue] = []
    layouts = claims.get("screen_layouts")
    themes = claims.get("themes")
    screens = claims.get("screens")
    if None not in (layouts, themes, screens) and layouts * themes != screens:
        issues.append(Issue(
            f"{layouts} layouts × {themes} themes = {layouts * themes} ≠ claims.screens={screens}"
        ))
    data, _ = _load_manifest(ctx)
    if data is not None and isinstance(data.get("counts"), dict):
        m_screens = data["counts"].get("screens")
        if screens is not None and m_screens != screens:
            issues.append(Issue(f"manifest.counts.screens={m_screens} != claims.screens={screens}"))
    return issues


# ════════════════════════════════════════════════════════════════════
# F — Listing & media (5)
# ════════════════════════════════════════════════════════════════════

@rule("F01", "Listing metadata complete (title, description, tags, formats, license)", "listing", DOCS_PUBLISHING)
def f01_listing_metadata(ctx: Context) -> list[Issue]:
    issues: list[Issue] = []
    if not ctx.listing:
        return [Issue("listing/listing.yaml missing")]
    if not str(ctx.listing.get("title", "")).strip():
        issues.append(Issue("listing title is empty"))
    if len(ctx.description.strip()) < 100:
        issues.append(Issue("listing description missing or too short (<100 chars)"))
    tags_file = ctx.listing_dir / str(ctx.listing.get("tags_file", "tags.txt"))
    tags = [t.strip() for t in tags_file.read_text(encoding="utf-8").splitlines()
            if t.strip()] if tags_file.exists() else []
    if len(tags) < 5:
        issues.append(Issue(f"only {len(tags)} tags — Fab listings need at least 5 (target ~25)"))
    formats = ctx.listing.get("formats") or []
    if not formats:
        issues.append(Issue("no file formats declared for the listing"))
    if not (ctx.listing.get("license") or ctx.meta.get("license")):
        issues.append(Issue("license not declared (Standard / CC)"))
    if not ctx.listing.get("free") and ctx.listing.get("price") in (None, ""):
        if not ctx.meta.get("free") and ctx.meta.get("price") in (None, ""):
            issues.append(Issue("neither price nor free=true is set"))
    return issues


@rule("F02", "Thumbnail ≥1920×1080, <3MB, PNG/JPEG", "listing", DOCS_STRUCTURE)
def f02_thumbnail(ctx: Context) -> list[Issue]:
    rel = ctx.media.get("thumbnail")
    if not rel:
        return [Issue("listing.yaml → media.thumbnail not set")]
    path = ctx.product_dir / str(rel)
    if not path.exists():
        return [Issue(f"thumbnail missing: {rel}")]
    issues: list[Issue] = []
    if path.suffix.lower() not in IMAGE_EXTS:
        issues.append(Issue(f"thumbnail must be PNG or JPEG (got {path.suffix})"))
    size = path.stat().st_size
    if size >= MAX_IMAGE_BYTES:
        issues.append(Issue(f"thumbnail {size / 1024**2:.1f} MB ≥ 3 MB limit"))
    dims = probe(path)
    if dims is None:
        issues.append(Issue("thumbnail dimensions unreadable"))
    elif dims[0] < MIN_IMAGE[0] or dims[1] < MIN_IMAGE[1]:
        issues.append(Issue(f"thumbnail {dims[0]}×{dims[1]} below minimum {MIN_IMAGE[0]}×{MIN_IMAGE[1]}"))
    return issues


@rule("F03", "Gallery images meet resolution/size/total limits", "listing", DOCS_STRUCTURE)
def f03_gallery(ctx: Context) -> list[Issue]:
    rel = ctx.media.get("gallery_dir")
    if not rel:
        return [Issue("listing.yaml → media.gallery_dir not set")]
    dirpath = ctx.product_dir / str(rel)
    if not dirpath.is_dir():
        return [Issue(f"gallery dir missing: {rel}")]
    images = [p for p in sorted(dirpath.iterdir()) if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
    issues: list[Issue] = []
    if not images:
        issues.append(Issue("gallery has no images — need at least one (thumbnail alone is not enough)"))
    total = 0
    for img in images:
        size = img.stat().st_size
        total += size
        if size >= MAX_IMAGE_BYTES:
            issues.append(Issue(f"{img.name}: {size / 1024**2:.1f} MB ≥ 3 MB"))
        dims = probe(img)
        if dims is None:
            issues.append(Issue(f"{img.name}: dimensions unreadable"))
        elif dims[0] < MIN_IMAGE[0] or dims[1] < MIN_IMAGE[1]:
            issues.append(Issue(f"{img.name}: {dims[0]}×{dims[1]} below {MIN_IMAGE[0]}×{MIN_IMAGE[1]}"))
    if total >= MAX_GALLERY_TOTAL:
        issues.append(Issue(f"gallery total {total / 1024**2:.1f} MB ≥ 25 MB limit"))
    stray = [p.name for p in dirpath.iterdir()
            if p.is_file() and not p.name.startswith(".")
            and p.suffix.lower() not in IMAGE_EXTS]
    for s in stray:
        issues.append(Issue(f"non-image file in gallery: {s}", severity=Severity.WARNING))
    return issues


@rule("F04", "Videos: mp4/mov/webm, <300MB, 1080p", "listing", DOCS_STRUCTURE)
def f04_videos(ctx: Context) -> list[Issue]:
    rel = ctx.media.get("videos_dir")
    if not rel:
        return []  # videos are optional
    dirpath = ctx.product_dir / str(rel)
    if not dirpath.is_dir():
        return []
    issues: list[Issue] = []
    videos = [p for p in sorted(dirpath.iterdir())
              if p.is_file() and not p.name.startswith(".")]
    for vid in videos:
        if vid.suffix.lower() not in VIDEO_EXTS:
            issues.append(Issue(f"video must be MP4/MOV/WEBM: {vid.name}"))
            continue
        size = vid.stat().st_size
        if size >= MAX_VIDEO_BYTES:
            issues.append(Issue(f"{vid.name}: {size / 1024**2:.0f} MB ≥ 300 MB"))
        dims = probe(vid)
        if dims is None:
            issues.append(Issue(f"verify {vid.name} is exactly 1920×1080 before upload",
                                severity=Severity.WARNING))
        elif dims != MIN_IMAGE:
            issues.append(Issue(f"{vid.name}: {dims[0]}×{dims[1]}, Fab requires 1920×1080"))
    return issues


@rule("F05", "AI usage disclosed in the listing when AI-assisted", "listing", DOCS_ROOT)
def f05_ai_disclosure(ctx: Context) -> list[Issue]:
    if not ctx.meta.get("ai_assisted"):
        return []
    desc = ctx.description
    pattern = r"(AI assistance|AI-assisted|AI assisted|AI-generated|AI generated|No-AI|No AI)"
    if not re.search(pattern, desc, re.IGNORECASE):
        return [Issue("product.yaml says ai_assisted but the description never discloses AI use "
                      "— Fab requires AI content to be flagged")]
    return []


# ════════════════════════════════════════════════════════════════════
# G — 3D exchange formats (7) — active only when product.type == "3d"
# ════════════════════════════════════════════════════════════════════

KNOWN_FORMATS = {
    "unity", "unreal", "uefn", "additional",
    "fbx", "glb", "gltf", "obj", "usd", "usdz", "blend", "max", "c4d", "ma",
}
EXCHANGE_FORMATS = {"fbx", "glb", "gltf", "obj", "usd", "usdz", "blend", "max", "c4d", "ma"}
TEXTURE_EXTS = {".png", ".jpg", ".jpeg", ".tga", ".dds", ".exr", ".tif", ".tiff", ".bmp"}
# PBR suffixes per Fab's recognized texture-type table (+ glTF ORM packing)
PBR_SUFFIX_RE = re.compile(
    r".*_(?:basecolor|albedo|color|col|diff|diffuse|"
    r"normal|normalmap|nmap|norm|nor|"
    r"roughness|rough|rou|metalness|metallic|metal|"
    r"ao|occlusion|occ|emissive|emit|emission|"
    r"height|displacement|displ|disp|orm)$",
    re.IGNORECASE,
)
# screenshots/docs imagery inside the package is not a PBR texture
NON_TEXTURE_STEM_RE = re.compile(
    r"screenshot|preview|thumbnail|overview|gallery|icon|logo|readme|grid", re.IGNORECASE)
ABS_PATH_PATTERNS = (b"C:\\", b"c:\\", b"C:/", b"/home/", b"/Users/", b"\\\\\\\\")


def _texture_dims(data: bytes, ext: str) -> tuple[int, int] | None:
    if ext == ".png":
        from .imageinfo import png_size
        return png_size(data)
    if ext in {".jpg", ".jpeg"}:
        from .imageinfo import jpeg_size
        return jpeg_size(data)
    if ext == ".dds" and data[:4] == b"DDS " and len(data) >= 20:
        h, w = struct.unpack("<II", data[12:20])
        return w, h
    if ext == ".tga" and len(data) >= 16 and data[2] in {1, 2, 3, 9, 10, 11}:
        w, h = struct.unpack("<HH", data[12:16])
        return w, h
    return None  # exr/tif/bmp — not verified (Fab's gallery types are png/jpg)


@rule("G01", "Declared 3D formats are supported by Fab", "3d", DOCS_STRUCTURE, when=is_3d)
def g01_formats(ctx: Context) -> list[Issue]:
    formats = [str(f.get("type", "")).lower() for f in (ctx.listing.get("formats") or [])]
    if not formats:
        return [Issue("no file formats declared for the listing")]
    issues: list[Issue] = []
    unknown = [f for f in formats if f not in KNOWN_FORMATS]
    if unknown:
        issues.append(Issue(f"unknown/unsupported format type(s): {unknown}"))
    if not (set(formats) & EXCHANGE_FORMATS):
        issues.append(Issue("a 3D product must ship ≥1 exchange format "
                            "(fbx / glb / gltf / obj / usd / blend / max / c4d / ma)"))
    return issues


@rule("G02", "Textures use model_suffix PBR naming", "3d", DOCS_STRUCTURE, when=is_3d)
def g02_texture_naming(ctx: Context) -> list[Issue]:
    _, names = _zip_names(ctx)
    issues: list[Issue] = []
    for n in names:
        p = Path(n)
        if p.suffix.lower() not in TEXTURE_EXTS:
            continue
        if NON_TEXTURE_STEM_RE.search(p.stem):
            continue
        if not PBR_SUFFIX_RE.fullmatch(p.stem):
            issues.append(Issue(
                f"texture lacks recognized PBR suffix: {p.name} "
                f"(e.g. crate_a_normal.png, crate_a_basecolor.png)", path=n))
    return issues[:8]


@rule("G03", "Textures are power-of-two", "3d", DOCS_STRUCTURE, when=is_3d)
def g03_power_of_two(ctx: Context) -> list[Issue]:
    zpath = ctx.complete_zip
    if zpath is None or not zpath.exists():
        return []
    issues: list[Issue] = []
    with zipfile.ZipFile(zpath) as zf:
        for info in zf.infolist():
            p = Path(info.filename)
            if p.suffix.lower() not in TEXTURE_EXTS or NON_TEXTURE_STEM_RE.search(p.stem):
                continue
            with zf.open(info) as fh:
                head = fh.read(512 * 1024)
            dims = _texture_dims(head, p.suffix.lower())
            if dims is None:
                continue  # format not verifiable — not a failure
            w, h = dims
            if (w & (w - 1)) or (h & (h - 1)):
                issues.append(Issue(f"{p.name}: {w}×{h} is not power-of-two", path=info.filename))
    return issues[:8]


@rule("G04", "Overview/grid image present for the pack", "3d", DOCS_PUBLISHING, when=is_3d)
def g04_overview(ctx: Context) -> list[Issue]:
    rel = ctx.media.get("overview")
    if not rel:
        return [Issue("listing.yaml → media.overview missing — packs need a grid shot "
                      "of all assets on a plain background")]
    path = ctx.product_dir / str(rel)
    if not path.exists():
        return [Issue(f"overview image missing: {rel}")]
    issues: list[Issue] = []
    if path.suffix.lower() not in IMAGE_EXTS:
        issues.append(Issue(f"overview must be PNG or JPEG (got {path.suffix})"))
    size = path.stat().st_size
    if size >= MAX_IMAGE_BYTES:
        issues.append(Issue(f"overview {size / 1024**2:.1f} MB ≥ 3 MB limit"))
    dims = probe(path)
    if dims is None:
        issues.append(Issue("overview dimensions unreadable"))
    elif dims[0] < MIN_IMAGE[0] or dims[1] < MIN_IMAGE[1]:
        issues.append(Issue(f"overview {dims[0]}×{dims[1]} below minimum "
                            f"{MIN_IMAGE[0]}×{MIN_IMAGE[1]}"))
    return issues


@rule("G05", "No absolute/external file references (FBX/OBJ/MTL)", "3d", DOCS_STRUCTURE, when=is_3d)
def g05_no_external_refs(ctx: Context) -> list[Issue]:
    zpath = ctx.complete_zip
    if zpath is None or not zpath.exists():
        return []
    issues: list[Issue] = []
    with zipfile.ZipFile(zpath) as zf:
        for info in zf.infolist():
            if not info.filename.lower().endswith((".fbx", ".obj", ".mtl")):
                continue
            with zf.open(info) as fh:
                head = fh.read(2 * 1024 * 1024)
            for pat in ABS_PATH_PATTERNS:
                if pat in head:
                    issues.append(Issue(
                        f"absolute path reference in {Path(info.filename).name}: "
                        f"{pat.decode('latin1', 'replace')!r} — use relative paths",
                        path=info.filename))
                    break
    return issues[:6]


@rule("G06", "GLB files are structurally valid (glTF 2.0)", "3d", DOCS_STRUCTURE, when=is_3d)
def g06_glb_valid(ctx: Context) -> list[Issue]:
    zpath = ctx.complete_zip
    if zpath is None or not zpath.exists():
        return []
    issues: list[Issue] = []
    with zipfile.ZipFile(zpath) as zf:
        for info in zf.infolist():
            if not info.filename.lower().endswith(".glb"):
                continue
            with zf.open(info) as fh:
                head = fh.read(12)
            if len(head) < 12 or head[:4] != b"glTF":
                issues.append(Issue(f"{Path(info.filename).name}: bad GLB magic", path=info.filename))
                continue
            version = struct.unpack("<I", head[4:8])[0]
            declared = struct.unpack("<I", head[8:12])[0]
            if version != 2:
                issues.append(Issue(f"{Path(info.filename).name}: glTF version {version}, need 2",
                                    path=info.filename))
            if declared != info.file_size:
                issues.append(Issue(
                    f"{Path(info.filename).name}: header says {declared} bytes, "
                    f"file is {info.file_size} — truncated/corrupt", path=info.filename))
    return issues[:6]


@rule("G07", "FBX files present (when declared) with valid headers", "3d", DOCS_STRUCTURE, when=is_3d)
def g07_fbx_header(ctx: Context) -> list[Issue]:
    zpath = ctx.complete_zip
    if zpath is None or not zpath.exists():
        return []
    formats = {str(f.get("type", "")).lower() for f in (ctx.listing.get("formats") or [])}
    issues: list[Issue] = []
    fbxs: list[zipfile.ZipInfo] = []
    with zipfile.ZipFile(zpath) as zf:
        fbxs = [i for i in zf.infolist() if i.filename.lower().endswith(".fbx")]
        if "fbx" in formats and not fbxs:
            return [Issue("listing declares FBX but the package contains no .fbx file")]
        for info in fbxs:
            with zf.open(info) as fh:
                head = fh.read(64)
            ok = head.startswith(b"Kaydara FBX Binary") or b"FBXVersion" in head
            if not ok:
                issues.append(Issue(f"{Path(info.filename).name}: not a recognizable FBX header",
                                    path=info.filename))
    return issues[:6]


def rules_by_id() -> dict[str, Rule]:
    return {r.id: r for r in RULES}
