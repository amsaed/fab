# 🔄 Release Process — مسار الإصدار

The factory pipeline from raw source to a **Live** listing. نفس الخطوات لكل
منتج — عشان الملفات اللي جاية تكون مقبولة 100%.

```
 ┌────────────┐   ┌────────────┐   ┌────────────┐   ┌────────────┐   ┌─────────┐
 │ 1. SOURCE  │ → │  2. BUILD  │ → │   3. QA    │ → │  4. UPLOAD │ → │ 5. LIVE │
 │ products/  │   │  tools/    │   │  fabqa     │   │    Fab     │   │  🎉     │
 │  <slug>/   │   │build_release│  │  34 / 34   │   │  portal    │   │         │
 └────────────┘   └────────────┘   └────────────┘   └────────────┘   └─────────┘
      git              gitignored      must pass       manual          manual
```

## 1. Source — المصدر

```
products/<slug>/
├── product.yaml        ← metadata + claims (committed)
├── listing/            ← description, tags, listing.yaml (committed)
├── media/              ← thumbnail + gallery images (committed, small)
├── source/             ← raw build output (GITIGNORED)
└── dist/               ← release artifacts (GITIGNORED)
```

Start a new one: `.venv/bin/python tools/new_product.py <slug>`.

## 2. Build — التجميع

```bash
.venv/bin/python tools/build_release.py --product products/<slug>
```

- Assembles `dist/<slug>_complete_v<NNNN>.zip` with **exactly one root folder**.
- Writes `manifest.json` (counts, themes, qa) into the package root.
- Copies/verifies `dist/<slug>_unity_v<NNNN>.unitypackage`.
- Injects `README`, `LICENSE`, `TEST-REPORT`.
- **Never** commits `dist/` — artifacts are reproducible from source.

## 3. QA — الفحص

```bash
PYTHONPATH=factory/qa .venv/bin/python -m fabqa --product-dir products/<slug>
```

- 34 checks across archive / naming / unity / docs / claims / listing.
- **Gate:** any error → fix and rebuild. Warnings → judge, optionally
  `--strict-warnings`.
- Output is written to `dist/TEST-REPORT.md` and attached to the release.

## 4. Upload — الرفع

1. Fab → **Publish → Listings → Create new listing** (or edit the draft).
2. Add formats: upload the `.unitypackage` as **Unity**, the complete zip as
   **Additional File** (≤ 3 allowed, ≤ 6 GB each).
3. Media gallery: thumbnail first (it drives auto-tags), then gallery images.
4. Paste description from `listing/description.md`, tags from `listing/tags.txt`.
5. Set license (Standard → Personal / Professional) and price.
6. **Submit for Review** — track the email.

## 5. Live & iterate — النشر والتطوير

- Editing a Live listing triggers re-moderation → batch your edits.
- Every review outcome (approved / changes needed) goes into
  `KNOWN_ISSUES.md` → becomes new QA rules when possible.
  **ال教训 بتتحوّل لفحص آلي** — ده اللي بيخلي المصنع أحسن مع كل إصدار.

---

## Rules of the factory — قواعده

1. ❌ Never upload with a single fabqa error (2D: 34/34 · 3D: 35/35).
2. ❌ Never hand-edit `manifest.json` — the build regenerates it.
3. ❌ Never put binaries in git (`dist/`, `source/`, `*.zip`, `*.unitypackage`).
4. ✅ Every number in the listing is generated from the manifest.
5. ✅ Every rejection reason becomes a checklist item or a QA rule.

## Download mirror (`releases/<tag>/`)

Some environments (CI sandboxes) cannot reach `uploads.github.com`, so
release **assets** may fail to upload. The canonical download mirror is
therefore committed to the repo: `releases/<git-tag>/<artifact>` — the
only place where `*.zip` / `*.unitypackage` are not gitignored
(`.gitignore` negation). Download links point at:

    https://github.com/<owner>/<repo>/raw/<tag-or-branch>/releases/<tag>/<file>
