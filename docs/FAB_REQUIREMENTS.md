# 📜 Fab Requirements — متطلبات فاب (Official Summary)

> Source of truth: [Asset File Format and Structure Requirements in Fab](https://dev.epicgames.com/documentation/fab/asset-file-format-and-structure-requirements-in-fab)
> · [Publishing Assets for Sale](https://dev.epicgames.com/documentation/en-us/fab/publishing-assets-for-sale-or-free-download-in-fab)
> · [Publisher Get Started](https://dev.epicgames.com/documentation/fab/publisher-get-started-in-fab)
> · [Fab Support — Listing Statuses](https://support.fab.com/s/article/Listing-Statuses?language=en_US)
>
> آخر تحديث موثّق: December 2026 — كل قاعدة تحت مترجمة ومربوطة بمصدرها.
> القواعد دي هي اللي `factory/qa` بيطبقها آليًا (34 فحص).

---

## 1. General content rules — قواعد المحتوى العامة

**EN**
- Assets must not contain visual defects; products must be **complete** and must
  **function as described** in the listing.
- Additional files must relate to the product they ship with.
- No copyrighted / trademarked names, logos, or content (incl. Epic trademarks)
  unless you own or license them.
- Products must follow the Fab Terms of Service and Epic Content Guidelines.
- **AI-generated content must be disclosed** (AI tag) per Fab's AI policy;
  listings that hide AI assistance are a rejection risk.

**AR**
- الملفات مالهاش عيوب بصرية، والمنتج لازم يكون **مكمل** و**شتغل زي ما الـ
  listing بيقول** بالظبط.
- أي ملفات إضافية لازم تكون ليها علاقة بالمنتج.
- ممنوع أي أسماء أو شعارات محمية بحقوق نشر (وحقوق إيبك) من غير ترخيص.
- محتوى الـ AI لازم يتصرّح بيه (تاج الـ AI) — إخفاؤه سبب رفض محتمل.

---

## 2. File size limits — حدود حجم الملفات

| Upload type | Limit | الحد |
|---|---|---|
| Unreal Engine zip | ≤ 15 GB (larger needs Fab review) | ١٥ جيجا |
| Unity package | Same limit as Unity Asset Store (≤ 6 GB) | حجم أصول يونتي |
| **Additional Files** | ≤ 6 GB each · **max 3 files** (18 GB total) | ٦ جيجا للفайл · ٣ ملفات كحد أقصى |
| One file of each other type | ≤ 6 GB, one file per type | ملف واحد لكل نوع |

---

## 3. Media gallery — معرض الصور والفيديو

| Item | Requirement | المتطلب |
|---|---|---|
| 2D image | ≥ **1920 × 1080** px · < **3 MB** · JPEG or PNG | دقة وحجم ونوع |
| All 2D images total | < **25 MB** | مجموع الصور |
| 3D preview | < **500 MB** | معاينة ثلاثية |
| Video | **1920 × 1080** · < **300 MB** · MP4 / MOV / WEBM | فيديو |
| Thumbnail | Required; Fab auto-generates tags **from it** — make it represent the product clearly | الصورة الرئيسية بتولّد تاجات أوتوماتيك |

Minimum content (for applicable categories): **2D art → 25 assets**,
**2D backgrounds → 10 backgrounds**. Textures at highest intended resolution,
power-of-two where applicable.

**AR** — الصور على الأقل 1920×1080 وأقل من 3 ميجا وب JMP/PNG، مجموعهم أقل من
25 ميجا، الفيديو 1080p وأقل من 300 ميجا بصيغ mp4/mov/webm. **الصورة الرئيسية
أهم من أي حاجة**: فاب بيولّد منها التاجات اللي بتوصل للعملاء.

---

## 4. Archive / project structure — بنية الأرشيف

Applies to UE zips, UEFN archives, and best-practice for every format:

- **No nested archives** — no .zip inside the uploaded .zip. — **ممنوع زيب جوه زيب**
- Exactly **one project/plugin** per archive (UE), single root folder.
- **English, alphanumeric, consistent** directory/file names that *describe* the
  assets. No vague names like `Assets`, `NewFolder`. — **أسماء إنجليزي واضحة**
- Only English alphanumeric + underscores (UEFN rule), paths ≤ **140 characters**.
- Remove unused folders/files, fix up all redirectors, no OS junk
  (`.DS_Store`, `Thumbs.db`, `__MACOSX`).
- Content products must **not contain C++ code**; Unity products must follow the
  **Unity Asset Store Submission Guidelines**, and dependencies must be stated
  in the description.
- Visual products need an **overview** (map / gallery) showing everything laid out.

---

## 5. Listing rules — قواعد صفحة البيع

- Listing states: Draft → Pending approval → (Changes needed | Approved) →
  Pending Publication → **Live**. Editing a Live listing spawns a duplicate that
  goes through moderation again.
- Title, description, thumbnail, images/video changes **require review**.
- Description must be accurate: every claim (counts, versions, platforms) must
  be true of the shipped files. — **كل رقم في الوصف لازم يبقى موجود في الملفات**
- State required dependencies, password protection (if any), and AI disclosure.
- Tags: use Fab's tag system (up to what the form allows) — MegaUI uses 25.
- License: **Standard** (Personal / Professional tiers) for paid products,
  CC for free products. Revenue share: **88%**.

**AR** — أي تعديل على الوصف أو الصور بيرجع للمراجعة، فالوصف لازم يكون صحيح
من أول مرة. اذكر أي dependencies بصراحة، وبيان الـ AI إلزامي.

---

## 6. What causes rejection — أسباب الرفض الشائعة

1. Structure violations (multiple roots, vague names, junk files, nested zips).
2. Claims in description ≠ files inside the package.
3. Images below 1080p / over 3 MB / wrong format.
4. Missing overview of the content.
5. Copyrighted or trademarked material.
6. Undisclosed AI content or policy violations.
7. Broken/incomplete product — "functions as described" failed.

**AR** — أشهر أسباب الرفض: بنية ملفات غلط، أرقام في الوصف مش موجودة في
الباكدج، صور أقل من 1080p، نقص في عرض المحتوى، حقوق تجارية، إخفاء الـ AI،
ومنتج ناقص أو مش شغال زي ما اتوصف.

---

## 7. How our factory maps to these rules — المصنع بيطبق إزاي

| Requirement | Factory enforcement |
|---|---|
| No nested archives | check `A03` |
| Single root named after product | `A04`, `A05` |
| English alphanumeric names | `B01`–`B03` |
| Artifact naming `{slug}_v{n}` | `B04` |
| Path ≤ 140 chars | `A08` |
| Size limits | `A09`, `C06` |
| Docs / manifest / test report | `D01`–`D05` |
| Claims ↔ manifest ↔ description | `E01`–`E04` |
| Listing metadata + media limits | `F01`–`F04` |
| AI disclosure | `F05` |
| Unity package integrity | `C01`–`C05` |

Full rule list: [`factory/qa/fabqa/checks.py`](factory/qa/fabqa/checks.py).
