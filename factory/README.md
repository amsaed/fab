# ⚙️ Factory — المصنع

| Folder | Purpose |
|---|---|
| `qa/` | The **fabqa** engine — 34 automated checks + its test suite |
| `templates/` | Skeleton files used by `tools/new_product.py` |
| `schema/` | JSON Schema for `product.yaml` (validated by tests) |

## fabqa

```bash
# from repo root
PYTHONPATH=factory/qa python -m fabqa --product-dir products/megaui
PYTHONPATH=factory/qa python -m fabqa --product-dir products/megaui --json
PYTHONPATH=factory/qa python -m fabqa --product-dir products/megaui --strict-warnings
```

Exit codes: `0` = no errors · `1` = errors found · `2` = usage/internal error.

### Rule groups — مجموعات الفحص

| Group | Rules | What it protects |
|---|---|---|
| **A** Archive | A01–A09 | zip exists, not encrypted, no nested archives, single root, named after product, no OS junk, no executables, path ≤140, size limit |
| **B** Naming | B01–B05 | ASCII-only names, no vague/reserved names, artifact naming pattern, no temp/backup files |
| **C** Unity | C01–C06 | unitypackage present, GUID layout, no absolute paths, ASCII pathnames, min-version declared & consistent, size limit |
| **D** Docs | D01–D05 | README, LICENSE, font licenses (OFL), valid `manifest.json`, TEST-REPORT |
| **E** Claims | E01–E04 | listing numbers == manifest counts, description numbers == claims, 4 themes complete, 84 screens = layouts × themes |
| **F** Listing | F01–F05 | metadata complete, thumbnail ≥1080p, gallery limits, video limits, AI disclosure |

Every rule carries its **official source** (`rule.source`) — see
[`../docs/FAB_REQUIREMENTS.md`](../docs/FAB_REQUIREMENTS.md).

## Adding a rule — إضافة فحص جديد

1. Write a function `(ctx: Context) -> list[Issue]` in `checks.py`.
2. Register it in `RULES` with a unique id, severity and source URL.
3. Add a test in `tests/test_fabqa.py` (both the pass and the fail path).
4. Keep `len(RULES) == 34` or update the count in README + test.
