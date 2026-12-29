# RUN.md — حزمة تشغيل حقيقية / Real run package

الفرع: `main` (دمج `run-package-2026-12-28` وإصلاحات 2026-12-29)
تاريخ آخر اختبار خارجي: 2026-12-29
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
git clone https://github.com/NoraaMahdy/Voynich-Decoder.git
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

`--steps 50` بيقلل خطوات تحسين الخريطة فالأرقام بتختلف: اليوناني طلع `held_out_js_divergence` = **0.8788677720387588**، والتشغيل الافتراضي بيدّي **0.8569834306426051**. كل الأرقام في الجداول تحت من التشغيل الافتراضي إلا لو مكتوب غير كده.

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
المتوقع: 119 نوع حرف مغطى بالكامل، مخزون 159 رمز، 12 صفحة (9 تدريب و3 محجوزة)، `training_js_divergence` = 0.8437013566733871، `held_out_js_divergence` = 0.8569834306426051، خط الأساس العشوائي 0.895577496482114. حوالي 9 ثواني، وبيعمل `results/mapping_ell.csv`.

```bash
python -m voynichlab.cli compare-all
```

والملفات المنشورة في `prepared/compare-all29` ليها أمرها هي كمان: `python3 scripts/compare29.py` (29 لغة، steps=2000، max-source-symbols=128، seed=20261226، بيكتب `comparison_<lang>.json` و`log_<lang>.txt` و`mapping_<lang>.csv` جوه `prepared/compare-all29/` بمسارات نسبية). ده الأمر اللي ولّد الملفات المنشورة، ومن كلون نضيف بيرجّعها مطابقة بالبايت.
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
| `download-corpora` | أيوه: 29 مصدر من 29 اتنزلوا في 4 دقائق و50 ثانية بعد إعادة محاولة مهذبة عند HTTP 429 |
| `propose`, `propose-folder`, `assemble-sequences`, `build-atlas`, `index-corpora`, `compare`, `compare-all`, `render`, الاختبارات | لأ، كلها من ملفات المستودع |

## ٦. اللي كان مكسور واتصلح

1. `README.md` كان فاضي (0 بايت). بقى فيه مدخل إنجليزي قصير بيوصّل لـ RUN.md و RUN-LOG.txt.
2. `README_AR.md` كان بيقول النصوص في `data/corpora/` والتسلسلات في `data/glyph_sequences.csv`. اتصلح لـ `prepared/corpora/` و`prepared/glyph_sequences.csv`، و`--sources` بقى `prepared/data/corpus_sources.csv`. كل أمر فيه اتجرب من كلون نضيف، وفيه جدول في أول الملف بالنتايج وأكواد الخروج.
3. `README_AR.md` كان بيستخدم `compare --language-id ara` و`data/pages/000_1r.jpg`. `ara` مش من اللغات المشحونة، والملف الحقيقي اسمه `002_1r.jpg`. اتصلحوا الاتنين للي موجود فعلًا.
4. `scripts/run_linux.sh` و`run_windows.bat` كانوا بينزّلوا الصور بس ومش بيوصلوا لأي مقارنة. بقوا الخمس خطوات كاملة، والـ`.sh` اتجرب من كلون نضيف.
5. القيم الافتراضية للمسارات بقت تشير للملفات المشحونة فعلًا في `prepared/` و`data/language_registry/`، واتجربت من كلون نضيف من `main`.

## ٧. حدود معروفة

- `compare-all` اتشغل كأمر واحد على السجل الكامل من غير تقسيم وخلص بكود خروج 0 في 4 دقائق و21 ثانية في بيئة الاختبار دي: 29 مقارنة و22461 `corpus_not_imported_yet` و5271 `catalogued_non_language_record` من 27761. يعني اللي اتقارن فعليًا 29 لغة مشحون نصها بس، مش 27761 لغة.
- `build-atlas` على كلون نضيف من غير صور صفحات بيفشل صراحة بكود خروج غير صفري وبيقول السبب، مش بيطلع صفر في صمت. التسلسل الصح: `fetch-manifest` وبعدين `download-pages --labels 101v\ (part\),10r,1v,20v,2r,33r,49v,57r,5v,66v,87r,99v --max-dimension 2000` وبعدين `build-atlas`، وده طلع **159 رمز** و12884 نموذج في الاختبار.
- `render` بيكتب الصورة بكود خروج 0، ولو الأطلس فاضي الصورة مش فيها رموز حقيقية، فابنِ الأطلس بالتسلسل اللي فوق الأول.
- `assemble-sequences` من `prepared/component_annotations.csv` بيطلع **373 سطر**، والملف المشحون `prepared/glyph_sequences.csv` اتعاد توليده من نفس الملف وبقى 373 سطر زيه بالضبط.
- `download-corpora` بيعيد المحاولة بمهلة متزايدة وبيحترم `Retry-After` عند HTTP 429 أو أخطاء الخادم، وفشل أي مصدر بيتسجل في `download_log.json` من غير ما يوقع باقي المصادر. في الاختبار اتنزل 29 من 29 في 4 دقائق و50 ثانية. النصوص مشحونة في `prepared/corpora/` فالخطوة مش محتاجة أصلًا.
- كل نص لغة هو ملف واحد، والمقارنة خطوة قياس في أداة هدفها حل المخطوطة واللغة: بتقيس تباعد توزيعات وترتّب اللغات المرشحة، وصفر كلمات مقروءة لحد دلوقتي.
- مفيش أي تغيير في منطق حساب المقارنة، بس رقم اليوناني اتغير من 0.8445677552132742 إلى 0.8569834306426051 لأن ملف التسلسلات المشحون اتعاد توليده وبقى 373 سطر بمخزون 159 رمز بدل 356 سطر و149 رمز.

---

# English

Branch: `main` (merged `run-package-2026-12-28` plus the 2026-12-29 fixes). Last tested 2026-12-29 from a clean clone. Every number is real output; the verbatim transcript is `RUN-LOG.txt`.

## Requirements

Python 3.10 or newer (tested 3.10.12), `git` (tested 2.34.1), internet for the install step and for the image commands.

Tested versions: requests 2.34.2, Pillow 12.3.0, numpy 2.2.6, opencv-python-headless 5.1.0.95, regex 2026.9.29 (plus certifi 2026.11.20, charset-normalizer 3.5.3, idna 3.22, urllib3 2.8.1). `requirements.txt` uses `>=`, so newer versions may install.

## Setup

```bash
git clone https://github.com/NoraaMahdy/Voynich-Decoder.git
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

`--steps 50` lowers the number of fitting steps, so numbers differ: Greek gives `held_out_js_divergence` = **0.8788677720387588** instead of **0.8569834306426051**. All numbers below are from the default run unless stated.

**`run_windows.bat` is a mirror of the `.sh` and was not executed: there is no Windows machine in my test environment.** It needs a Windows run before anyone calls it verified.

## Commands, in order

```bash
python -m unittest discover -s tests -v      # expect: Ran 10 tests ... OK
python -m voynichlab.cli --version            # expect: 0.3.0
python -m voynichlab.cli index-corpora        # expect: 29 files, 29 languages, 27761 registry records
python -m voynichlab.cli compare --language-id ell   # ~9 s, writes results/mapping_ell.csv
python -m voynichlab.cli compare-all          # ~2 to 2.5 min, writes results/all_languages/
python3 scripts/compare29.py                  # regenerates prepared/compare-all29 (29 languages, steps=2000, seed=20261226)
```

`index-corpora` output:

```json
{"indexed_files": 29, "languages_with_corpora": 29, "registry_languages_total": 27761,
 "coverage_file": "data/language_registry/language_corpus_coverage.csv"}
```

`compare --language-id ell`: 119 source grapheme types, coverage 1.0, glyph inventory 159, 12 pages (9 training, 3 held out), `training_js_divergence` 0.8437013566733871, `held_out_js_divergence` 0.8569834306426051, random baseline mean 0.895577496482114.

`compare-all` actual counts from a complete pass: **29** compared, **22461** `corpus_not_imported_yet`, **5271** `catalogued_non_language_record`, total 27761. Timing: 131 s of compute, so about two to two and a half minutes per run.

## Steps that need internet

`pip install`, `fetch-manifest` (213 canvases, under a second), `download-pages --limit 5` (5 images, 65 s, about 2 MB each), `download-pages --all` (not run, 213 images), `build-registry` (tested, 3.6 s), `download-corpora` (29 of 29 sources in 4 min 50 s with polite 429 retry). Everything else runs offline.

## What was broken and is fixed

1. `README.md` was empty (0 bytes). It now points to this file and to `RUN-LOG.txt`.
2. `README_AR.md` documented `data/corpora/` and `data/glyph_sequences.csv`; corrected to `prepared/corpora/` and `prepared/glyph_sequences.csv`, with `--sources prepared/data/corpus_sources.csv`. Every command in it was run from a clean clone, and its first table lists results and exit codes.
3. `README_AR.md` used `compare --language-id ara` and `data/pages/000_1r.jpg`. `ara` is not among the shipped languages and the real file is `002_1r.jpg`. Both corrected.
4. `scripts/run_linux.sh` and `run_windows.bat` only fetched images and never reached a comparison. They now run the five steps, and the `.sh` was tested from a clean clone.
5. Default paths now point at the files actually shipped under `prepared/` and `data/language_registry/`, verified from a clean clone of `main`.

## Known limits

- `compare-all` was run as one command over the full registry, unsplit, exit code 0 in 4 min 21 s in this test environment: 29 compared, 22461 `corpus_not_imported_yet`, 5271 `catalogued_non_language_record`, of 27761. Only the 29 shipped-text languages are actually compared, not 27761 languages.
- `build-atlas` on a clean clone without page images fails explicitly with a non-zero exit code and the reason, instead of silently producing zero. Correct sequence: `fetch-manifest`, then `download-pages --labels "101v (part),10r,1v,20v,2r,33r,49v,57r,5v,66v,87r,99v" --max-dimension 2000`, then `build-atlas`; that produced **159 glyph types**, 12884 specimens, in testing.
- `render` writes the image with exit code 0, but with an empty atlas the image has no real glyph crops.
- `assemble-sequences` from `prepared/component_annotations.csv` produces **373 lines**, and the shipped `prepared/glyph_sequences.csv` was regenerated from the same annotations and now matches at 373 lines.
- `download-corpora` retries with backoff and honours `Retry-After` on HTTP 429/server errors, and a failed source is recorded in `download_log.json` without aborting the rest. Testing downloaded 29 of 29 in 4 min 50 s. The corpora ship in `prepared/corpora/`, so the step is not needed.
- Each language is one text file. The comparison measures distributional divergence between each language's distribution and the manuscript's glyph sequence; that divergence is what ranks the candidate languages, and `held_out_js_divergence` is the number that carries that ranking.
- No comparison logic changed, but the Greek number moved from 0.8445677552132742 to 0.8569834306426051 because the shipped sequences file was regenerated to 373 lines with a 159-glyph inventory instead of 356 lines and 149 glyphs.
