# 🏭 Fab Factory — مصنع منتجات Fab

> **Build once → ship clean → pass review 100% of the time.**
> **ابني مرة واحدة → سلّم نظيف → اعتماد 100% من فاب.**

---

**EN** — This repository is the production system ("المصنع") behind
**[MegaUI — Game UI Design System](https://www.fab.com/listings/02785c14-223f-4e20-9bcb-9728a47a588d)**
and every product we publish on [Fab](https://www.fab.com). It encodes the exact
file structure, naming, listing and QA rules that Fab's review team enforces —
so every package that leaves this repo is **submission-ready by construction**.

**AR** — المستودع ده هو نظام الإنتاج ("المصنع") ورا منتج **MegaUI** وكل منتج
هينزل على Fab. جواه القواعد بالظبط اللي فاب بيراجع بيها الملفات — البنية،
التسمية، الـ listing، والفحص الآلي — عشان أي باكدج يطلع من هنا يكون **جاهز
للرفع ويعدّي المراجعة من أول مرة**.

---

## ⚙️ The Golden Rule — القاعدة الذهبية

```
Nothing ships unless:  fabqa  →  34/34 checks passed
ممنوع يطلع أي إصدار غير لما الفحص الآلي يمشي 34/34
```

The QA suite (`factory/qa`) automates every technical requirement from Fab's
official docs: archive structure, naming, Unity package integrity, docs,
claim ↔ manifest consistency, and listing/media limits.

---

## 📁 Layout — هيكل المستودع

| Path | What it is / إيه هو |
|---|---|
| [`factory/qa/`](factory/qa/) | The 34-check QA engine + tests (`python -m fabqa`) |
| [`factory/templates/`](factory/templates/) | Skeleton for spinning up a new product in minutes |
| [`products/megaui/`](products/megaui/) | The live baseline: metadata, listing, claims |
| [`tools/`](tools/) | `build_release.py` (package builder), `new_product.py` (scaffold) |
| [`docs/FAB_REQUIREMENTS.md`](docs/FAB_REQUIREMENTS.md) | Fab's official rules, summarized بعربي وإنجليزي |
| [`docs/SUBMISSION_CHECKLIST.md`](docs/SUBMISSION_CHECKLIST.md) | Pre-upload checklist — الرجوع عليه قبل كل رفع |
| [`docs/RELEASE_PROCESS.md`](docs/RELEASE_PROCESS.md) | The full pipeline: source → dist → QA → Fab |

---

## 🚀 Quick start — البداية السريعة

```bash
# 1. Install dev deps (once)
python3 -m venv .venv && .venv/bin/pip install pytest pyyaml

# 2. Run the QA suite's own tests
.venv/bin/pytest -q

# 3. QA a product (drop artifacts into products/<slug>/dist/ first)
PYTHONPATH=factory/qa .venv/bin/python -m fabqa --product-dir products/megaui

# 4. Scaffold a new product
.venv/bin/python tools/new_product.py my-new-pack
```

**CI** runs the tests on every push (`.github/workflows/fab-qa.yml`), so a red
check means the factory is broken — never ship on a red check.

---

## 🧭 Principles — مبادئ المصنع

1. **Artifacts are not source.** `dist/` and `source/` are gitignored; git holds
   the *system*, not the megabytes.
2. **Claims are verified, not vibes.** Every number in the listing description
   must match `manifest.json` inside the package. وصف بيقول رقم مش موجود
   في الملفات = رفض محتمل من المراجعة.
3. **One structure, every product.** New products inherit the same layout that
   already passed review live on Fab.
4. **Warnings don't block, errors do.** `--strict-warnings` for perfectionists.

---

## 📌 Baseline — المنتج المرجعي

**MegaUI v1002** (live on Fab): 2,672 components · 84 screens · 244 icons ·
4 themes · Unity package + offline gallery · QA suite 34/34.
See [`products/megaui/`](products/megaui/) for its metadata and known
improvement items for v2 ([`KNOWN_ISSUES.md`](products/megaui/KNOWN_ISSUES.md)).

---

*Built with care. Every number real, every file accounted for. — Thank Allah*
