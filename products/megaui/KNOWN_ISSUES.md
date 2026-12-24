# 🐞 MegaUI — Known Issues & v2 Improvements
# مشاكل معروفة وتحسينات الإصدار الجاي

> Findings from auditing the **live** Fab listing against the factory QA rules.
> كل مشكلة هنا هتتحوّل لفحص آلي أو تتصلح في الإصدار الجاي.

## 1. Unity minimum-version mismatch — تعارض إصدار Unity ⚠️ HIGH

| Where | Value |
|---|---|
| Listing description ("QUICK FACTS") | **Unity 2021.3+** |
| Fab format table ("Minimum Unity version") | **Unity 2023.x** |

**Risk:** buyer on 2021.3 imports and breaks → refund / bad review; also a
"does not function as described" flag during review.
**Fix for v2:** single source of truth in `product.yaml → unity.min_version`,
description generated from it. fabqa `C05` warns on mismatch.

## 2. Artifact version skew — تعارض الإصدارات ⚠️ MEDIUM

| Artifact | Version |
|---|---|
| `megaui_unity_v1002.unitypackage` | **v1002** |
| `megaui_complete_v100.zip` | **v100** |

**Risk:** buyer downloads "complete v100" next to "unity v1002" — which is
newer? Reviewers and buyers both notice. Support confusion guaranteed.
**Fix for v2:** one version for the whole release; both artifacts regenerate
from `build_release.py --version N`.

## 3. Media not verifiable from the repo ⚠️ CHECK MANUALLY

Thumbnail + gallery live on Fab/Drive, not in git (binaries policy).
Before v2 upload, run through [`docs/SUBMISSION_CHECKLIST.md`](../docs/SUBMISSION_CHECKLIST.md)
§2: every image ≥1920×1080 & <3 MB, total <25 MB, thumbnail clearly
represents the product (it drives Fab's auto-tags).

## 4. Description is hand-written — الوصف مكتوب بإيد ❗

The description's numbers are currently maintained **by hand**. fabqa `E02`
now verifies them against `manifest.json`, but for v2 the QUICK FACTS block
should be **generated** from claims during `build_release.py` so it can never
drift.

---

## v2 wishlist — قائمة تحسينات "أحسن من كده"

- [ ] Generate description QUICK FACTS from `product.yaml` claims.
- [ ] Unify versioning (`megaui_v1003` for both artifacts).
- [ ] Resolve 2021.3 vs 2023.x (decide support floor, state it once).
- [ ] Add a product demo video (1080p, <300 MB) — Fab videos boost conversion.
- [ ] Ship `CHANGELOG.md` inside the package (rule-ready for a future `D06`).
- [ ] Run `fabqa --strict-warnings` clean before every submission.
