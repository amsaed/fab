# ✅ Submission Checklist — قائمة ما قبل الرفع

> Run this before **every** upload to Fab. الـ QA الآلي بيلغي أغلب البنود،
> لكن البنود اللي تحت الـ (manual) لازم تتراجع بإيدك.

## 0. Automated — آلي (مش محتاج حد)

```bash
PYTHONPATH=factory/qa .venv/bin/python -m fabqa --product-dir products/<slug>
# → 0 errors — 2D: 34/34 · 3D: 35/35 (Unity checks skip when unused)  ✅
```

- [ ] `fabqa` = **zero errors** (all applicable checks green).
- [ ] CI green on the release commit.

## 1. Package — الباكدج

- [ ] One root folder, named after the product.
- [ ] No `.zip` inside the zip; no `.DS_Store` / `Thumbs.db` / `__MACOSX`.
- [ ] No vague names (`Assets`, `NewFolder`, `temp`, `misc`).
- [ ] All names English alphanumeric; paths ≤ 140 chars.
- [ ] `README` + `LICENSE` + `manifest.json` + `TEST-REPORT` at root.
- [ ] Fonts ship with their OFL/license file.
- [ ] No executables; no passwords on archives.
- [ ] Unity: `slug_vNNNN.unitypackage` imports clean into a **fresh** project
      (Built-in **and** URP — no console errors). — **يدوي**
- [ ] Offline gallery opens by double-clicking `index.html`. — **يدوي**

## 2. Listing — صفحة البيع

- [ ] Title, description, tags, price/license filled.
- [ ] Description numbers == manifest counts (QA `E01`–`E04` covers it).
- [ ] Unity min-version in description **matches** the Fab format table
      (see `KNOWN_ISSUES.md` — this mismatch exists on the live listing!).
- [ ] Thumbnail ≥ 1920×1080, < 3 MB, clearly represents the product.
- [ ] ≥ 3 gallery images, all ≥ 1920×1080, total < 25 MB.
- [ ] Video (if any): 1080p, < 300 MB, mp4/mov/webm.
- [ ] AI disclosure present if AI-assisted. — **إلزامي**
- [ ] Dependencies / prerequisites stated in description.
- [ ] Tags match product (use the live listing's 25-tag set as reference).

## 3. Final proofread — المراجعة الأخيرة

- [ ] Read the description as a buyer: does every promise ship? — **يدوي**
- [ ] Preview listing on Fab (Preview listing button). — **يدوي**
- [ ] Spelling/grammar pass in English. — **يدوي**
- [ ] No trademarked names (game titles, logos, brands). — **يدوي**

## 4. After submit — بعد الرفع

- [ ] Track status: Pending approval → Live
      ([statuses](https://support.fab.com/s/article/Listing-Statuses?language=en_US)).
- [ ] If **Changes needed**: fix, re-run `fabqa`, resubmit.
- [ ] Record the outcome in `products/<slug>/KNOWN_ISSUES.md` so the next
      release never repeats it.
