# RUN.md — حزمة تشغيل حقيقية / Real run package

الفرع: `run-package-2026-12-28` (مبني على `wire-corpora-20261228`, كوميت `c31da0e`)
تاريخ التشغيل: 2026-12-28
كل الأرقام تحت خرج فعلية من كلون نضيف، والخرج بالحرف في `RUN-LOG.txt`.

---

# بالعربي

## ١. المتطلبات

- Python 3.10 أو أحدث. اختُبر على **3.10.12**.
- `git` (اختُبر على 2.34.1).
- إنترنت وقت تنصيب الحزم، ووقت أوامر الصور (`fetch-manifest`, `download-pages`).
- الإصدارات اللي اتثبتت واتجربت بيها (من `pip freeze`):

```
requests==2.34.2
Pillow==12.3.0
numpy==2.2.6
opencv-python-headless==5.1.0.95
regex==2026.9.29
certifi==2026.11.20
charset-normalizer==3.5.3
idna==3.22
urllib3==2.8.1
```

`requirements.txt` فيه `>=` مش `==`، فممكن يجيب إصدارات أحدث. الأرقام فوق هي اللي اشتغلت.

## ٢. التنصيب

```bash
git clone --branch run-package-2026-12-28 https://github.com/NoraaMahdy/Voynich-Decoder.git
cd Voynich-Decoder
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

على ويندوز: `.venv\Scripts\activate` بدل السطر الرابع.

ولو التنصيب اتقطع في النص، `import cv2` بيفشل بـ `ImportError` عن `libavcodec`. الحل:

```bash
python -m pip install --force-reinstall --no-deps opencv-python-headless
```

## ٣. سكربت واحد لكل الخطوات

```bash
bash scripts/run_linux.sh              # لينكس وماك
scripts\run_windows.bat             # ويندوز
```

لو الملف مش متسجل executable عندك، `bash scripts/run_linux.sh` بيشتغل في كل الأحوال، أو شغّل `chmod +x scripts/run_linux.sh` مرة واحدة.

بيعمل خمس خطوات بالترتيب: بيئة افتراضية، تنصيب المتطلبات، الاختبارات، `index-corpora`، وبعدها `compare --language-id ell` و`compare-all`. مفيش خطوة ناقصة ومفيش تفريعات.

اتجرب من كلون نضيف وخلص الخمس خطوات بكود خروج **0** في **58 ثانية** مع `--steps 50`. في التشغيل الافتراضي بياخد حوالي 3 دقايق، أغلبها `compare-all`.

`--steps 50` بيقلل خطوات تحسين الخريطة فالأرقام بتختلف: اليوناني طلع `held_out_js_divergence` = **0.8780810161420782**، والتشغيل الافتراضي بيدّي **0.8445677552132742**. كل الأرقام في الجداول تحت من التشغيل الافتراضي إلا لو مكتوب غير كده.

**`run_windows.bat` مكتوب كنسخة من الـ`.sh` بس مشغّلتهوش، مفيش ويندوز في البيئة اللي اختبرت فيها.** محتاج تجربة من حد على ويندوز قبل ما يتقال إنه متأكد.

## ٤. التشغيل اليدوي بالترتيب والمخرجات المتوقعة

```bash
python -m unittest discover -s tests -v
```
المتوقع: `Ran 10 tests ... OK` في أقل من ثانية.

```bash
python -m voynichlab.cli --version
```
المتوقع: `0.3.0`

```bash
python -m voynichlab.cli index-corpora
```
المتوقع بالحرف:
```json
{
  "indexed_files": 29,
  "languages_with_corpora": 29,
  "registry_languages_total": 27761,
  "coverage_file": "data/language_registry/language_corpus_coverage.csv"
}
```
بيكتب `data/language_registry/corpus_index.csv` و`data/language_registry/language_corpus_coverage.csv`.

```bash
python -m voynichlab.cli compare --language-id ell
```
المتوقع: 119 نوع حرف مغطى بالكامل، مخزون 149 رمز، 12 صفحة (9 تدريب و3 محجوزة)، `training_js_divergence` = 0.8216265750548368، `held_out_js_divergence` = 0.8445677552132742، خط الأساس العشوائي 0.890170640420382. حوالي 9 ثواني، وبيعمل `results/mapping_ell.csv`.

```bash
python -m voynichlab.cli compare-all
```
بيعدّي على 27761 سجل. النتيجة الفعلية من تشغيل كامل:

| الحالة | العدد |
|---|---|
| `compared` | **29** |
| `corpus_not_imported_yet` | **22461** |
| `catalogued_non_language_record` | **5271** |
| الإجمالي | 27761 |

29 + 22461 + 5271 = 27761، يعني كل سطر اتحسب. الوقت: **131 ثانية** حساب، يعني التشغيل الواحد من دقيقتين لدقيقتين ونص. المخرجات في `results/all_languages/`.

## ٥. الخطوات اللي محتاجة إنترنت

| الخطوة | إنترنت؟ |
|---|---|
| `pip install -r requirements.txt` | أيوه |
| `fetch-manifest` | أيوه (Yale IIIF): 213 لوحة، "Cipher manuscript"، أقل من ثانية |
| `download-pages --limit 5` | أيوه: 5 صور في `data/pages/` في 65 ثانية، حوالي 2 ميجا للصورة |
| `download-pages --all` | أيوه، **مشغّلتهوش**: 213 صورة |
| `build-registry` | أيوه (Glottolog من Zenodo + ISO 639-3): اتجرب في 3.6 ثانية |
| `download-corpora` | أيوه، **بيفشل**: HTTP 429 من ويكيبيديا بعد 12 مصدر من 29 |
| `propose`, `propose-folder`, `assemble-sequences`, `build-atlas`, `index-corpora`, `compare`, `compare-all`, `render`, الاختبارات | لأ، كلها من ملفات المستودع |

## ٦. اللي كان مكسور واتصلح

1. `README.md` كان فاضي (0 بايت). بقى فيه مدخل إنجليزي قصير بيوصّل لـ RUN.md و RUN-LOG.txt.
2. `README_AR.md` كان بيقول النصوص في `data/corpora/` والتسلسلات في `data/glyph_sequences.csv`. اتصلح لـ `prepared/corpora/` و`prepared/glyph_sequences.csv`، و`--sources` بقى `prepared/data/corpus_sources.csv`. كل أمر فيه اتجرب من كلون نضيف، وفيه جدول في أول الملف بالنتايج وأكواد الخروج.
3. `README_AR.md` كان بيستخدم `compare --language-id ara` و`data/pages/000_1r.jpg`. `ara` مش من اللغات المشحونة، والملف الحقيقي اسمه `002_1r.jpg`. اتصلحوا الاتنين للي موجود فعلًا.
4. `scripts/run_linux.sh` و`run_windows.bat` كانوا بينزّلوا الصور بس ومش بيوصلوا لأي مقارنة. بقوا الخمس خطوات كاملة، والـ`.sh` اتجرب من كلون نضيف.
5. على `main` (مش على الفرع): `--registry` الافتراضي `data/language_registry/language_registry.csv` مش موجود في `main` خالص، و`--corpora` الافتراضي `data/corpora` مش موجود. على الفرع الاتنين موجودين والـdefaults متصححة.

## ٧. حدود معروفة

- `compare-all` بياخد من دقيقتين لدقيقتين ونص. بيخلص من غير أي خطأ، بس أطول من سقف 120 ثانية للأمر الواحد في الجلسة اللي اختبرت فيها، فالأرقام فوق من تشغيل كامل للسجل مقسوم على تلت ملفات بنفس الترتيب (التفاصيل في الجزء التالت من RUN-LOG.txt).
- `build-atlas` بيكمل بكود خروج 0 بس بيطلع **0 رمز** على كلون نضيف: عمود `crop_path` في `prepared/component_annotations.csv` بيشير لـ `../prepare-missing/proposals/glyph_crops/...`، والصور دي مش في المستودع. الأمر بيطبع `glyph_types` وده اللي بيقولك إن الأطلس فاضي.
- `render` بيكتب الصورة بكود خروج 0، بس لو الأطلس فاضي الصورة مش فيها رموز حقيقية.
- `assemble-sequences` من `prepared/component_annotations.csv` بيطلع **373 سطر**، والملف المشحون `prepared/glyph_sequences.csv` فيه **356 سطر**. يعني الملف المشحون مش ناتج من إعادة تجميع نفس ملفات المراجعة.
- `download-corpora` مش شغال حاليًا بسبب rate limit من ويكيبيديا. النصوص مشحونة في `prepared/corpora/` فالخطوة مش محتاجة أصلًا.
- كل نص لغة هو ملف واحد، والمقارنة استكشافية: بتقيس تباعد توزيعات مش بتثبت لغة.
- مفيش أي تغيير في منطق الحساب في الفرع ده. رقم اليوناني المحجوز طلع نفسه بالحرف على `main` لما ادّيت المسارات صريحة (`0.8445677552132742`).

---

# English

Branch `run-package-2026-12-28`, based on `wire-corpora-20261228` (`c31da0e`). Tested 2026-12-28 from clean clones. Every number is real output; the verbatim transcript is `RUN-LOG.txt`.

## Requirements

Python 3.10 or newer (tested 3.10.12), `git` (tested 2.34.1), internet for the install step and for the image commands.

Tested versions: requests 2.34.2, Pillow 12.3.0, numpy 2.2.6, opencv-python-headless 5.1.0.95, regex 2026.9.29 (plus certifi 2026.11.20, charset-normalizer 3.5.3, idna 3.22, urllib3 2.8.1). `requirements.txt` uses `>=`, so newer versions may install.

## Setup

```bash
git clone --branch run-package-2026-12-28 https://github.com/NoraaMahdy/Voynich-Decoder.git
cd Voynich-Decoder
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

If an install is interrupted, `import cv2` fails with an `ImportError` about `libavcodec`. Fix: `python -m pip install --force-reinstall --no-deps opencv-python-headless`.

## One script for every step

```bash
bash scripts/run_linux.sh              # Linux and macOS
scripts\run_windows.bat             # Windows
```

If the script did not arrive with the executable bit set, `bash scripts/run_linux.sh` works either way, or run `chmod +x scripts/run_linux.sh` once.

Five steps: virtualenv, install, tests, `index-corpora`, then `compare --language-id ell` and `compare-all`. No missing step, no branches.

Tested from a clean clone: all five steps, exit code **0**, **58 seconds** with `--steps 50`. The default run takes about 3 minutes, mostly `compare-all`.

`--steps 50` lowers the number of fitting steps, so numbers differ: Greek gives `held_out_js_divergence` = **0.8780810161420782** instead of **0.8445677552132742**. All numbers below are from the default run unless stated.

**`run_windows.bat` is a mirror of the `.sh` and was not executed: there is no Windows machine in my test environment.** It needs a Windows run before anyone calls it verified.

## Commands, in order

```bash
python -m unittest discover -s tests -v      # expect: Ran 10 tests ... OK
python -m voynichlab.cli --version            # expect: 0.3.0
python -m voynichlab.cli index-corpora        # expect: 29 files, 29 languages, 27761 registry records
python -m voynichlab.cli compare --language-id ell   # ~9 s, writes results/mapping_ell.csv
python -m voynichlab.cli compare-all          # ~2 to 2.5 min, writes results/all_languages/
```

`index-corpora` output:

```json
{"indexed_files": 29, "languages_with_corpora": 29, "registry_languages_total": 27761,
 "coverage_file": "data/language_registry/language_corpus_coverage.csv"}
```

`compare --language-id ell`: 119 source grapheme types, coverage 1.0, glyph inventory 149, 12 pages (9 training, 3 held out), `training_js_divergence` 0.8216265750548368, `held_out_js_divergence` 0.8445677552132742, random baseline mean 0.890170640420382.

`compare-all` actual counts from a complete pass: **29** compared, **22461** `corpus_not_imported_yet`, **5271** `catalogued_non_language_record`, total 27761. Timing: 131 s of compute, so about two to two and a half minutes per run.

## Steps that need internet

`pip install`, `fetch-manifest` (213 canvases, under a second), `download-pages --limit 5` (5 images, 65 s, about 2 MB each), `download-pages --all` (not run, 213 images), `build-registry` (tested, 3.6 s), `download-corpora` (fails: HTTP 429 from Wikipedia after 12 of 29 sources). Everything else runs offline.

## What was broken and is fixed

1. `README.md` was empty (0 bytes). It now points to this file and to `RUN-LOG.txt`.
2. `README_AR.md` documented `data/corpora/` and `data/glyph_sequences.csv`; corrected to `prepared/corpora/` and `prepared/glyph_sequences.csv`, with `--sources prepared/data/corpus_sources.csv`. Every command in it was run from a clean clone, and its first table lists results and exit codes.
3. `README_AR.md` used `compare --language-id ara` and `data/pages/000_1r.jpg`. `ara` is not among the shipped languages and the real file is `002_1r.jpg`. Both corrected.
4. `scripts/run_linux.sh` and `run_windows.bat` only fetched images and never reached a comparison. They now run the five steps, and the `.sh` was tested from a clean clone.
5. On `main` only: the default registry path does not exist in that branch and neither does `data/corpora`. On this branch both exist and the defaults are corrected.

## Known limits

- `compare-all` needs two to two and a half minutes. It completes with no error, but it runs longer than the 120 s per-command cap in my session, so the counts above come from a complete pass over the registry split into three files in the same order (PART 3 of `RUN-LOG.txt`).
- `build-atlas` exits 0 but produces **0 glyph types** on a clean clone: `crop_path` in `prepared/component_annotations.csv` points at `../prepare-missing/proposals/glyph_crops/...`, and those images are not in the repo. The printed `glyph_types` tells you the atlas is empty.
- `render` writes the image with exit code 0, but with an empty atlas the image has no real glyph crops.
- `assemble-sequences` from `prepared/component_annotations.csv` produces **373 lines**; the shipped `prepared/glyph_sequences.csv` has **356 lines**. The shipped file was not rebuilt from those annotations.
- `download-corpora` is currently blocked by Wikipedia rate limiting. The corpora ship in `prepared/corpora/`, so the step is not needed.
- Each language is one text file. The comparison measures distributional divergence; it does not prove a language.
- No computational logic changed on this branch. The Greek held-out number is identical on `main` when the paths are passed explicitly (`0.8445677552132742`).
