# RUN.md — حزمة تشغيل حقيقية / Real run package

الفرع: `run-package-2026-12-28` (مبني على `wire-corpora-20261228`, كوميت `c31da0e`)
تاريخ التشغيل: 2026-12-28
كل الأرقام تحت خرج فعلية من كلون نضيف، والخرج بالحرف في `RUN-LOG.txt`.

---

## ١. المتطلبات

- Python 3.10 أو أحدث. اختُبر على **3.10.12**.
- `git` (اختُبر على 2.34.1).
- إنترنت وقت تنصيب الحزم فقط.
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

## ٣. التشغيل بالترتيب والمخرجات المتوقعة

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
بيكتب ملفين: `data/language_registry/corpus_index.csv` و`data/language_registry/language_corpus_coverage.csv`.

```bash
python -m voynichlab.cli compare --language-id ell
```
المتوقع (أهم الأرقام): ١١٩ نوع حرف في النص اليوناني اتغطّى بالكامل (`source_token_coverage: 1.0`)، مخزون الرموز ١٤٩، ١٢ صفحة، ٩ للتدريب و٣ محجوزة،
`training_js_divergence: 0.8216265750548368`، `held_out_js_divergence: 0.8445677552132742`، خط الأساس العشوائي `0.890170640420382`.
بياخد حوالي ٩ ثواني وبيعمل `results/mapping_ell.csv`. الأمر بيطبع كمان تحذير إن النتيجة استكشافية ومش إثبات لأي لغة.

```bash
python -m voynichlab.cli compare-all
```
بيعدّي على ٢٧٧٦١ سجل لغة. الأرقام الفعلية من تشغيل كامل للسجل:

| الحالة | العدد |
|---|---|
| `compared` (اتقارنت فعلًا) | **٢٩** |
| `corpus_not_imported_yet` | **٢٢٤٦١** |
| `catalogued_non_language_record` | **٥٢٧١** |
| الإجمالي | ٢٧٧٦١ |

المجموع ٢٩ + ٢٢٤٦١ + ٥٢٧١ = ٢٧٧٦١، يعني كل سطر في السجل اتحسب. المخرجات في `results/all_languages/`، وأهمها `all_language_comparison_status.csv`، وفيها مقارنة JSON لكل لغة اتقارنت.

**وقت التشغيل**: ١٣١ ثانية حساب للسجل كله (٤٦ + ٤٨ + ٣٧) على جهاز بنواتين، يعني التشغيل الواحد بياخد من دقيقتين لدقيقتين ونص. الأرقام فوق من تشغيل كامل للسجل، بس مقسوم على تلت ملفات سجل، لأن الجلسة اللي شغّلت فيها محدودة بـ ١٢٠ ثانية للأمر الواحد: تشغيل واحد للسجل كله اتقتل مرتين عند ١١٠ و١١٦ ثانية من غير أي خطأ أو تعليق. التفاصيل في `RUN-LOG.txt` الجزء التالت.

## ٤. الخطوات اللي محتاجة إنترنت

| الخطوة | إنترنت؟ |
|---|---|
| `pip install -r requirements.txt` | أيوه |
| `fetch-manifest` | أيوه (Yale IIIF) |
| `download-pages` | أيوه (تنزيل صور الصفحات) |
| `download-corpora` | أيوه (تنزيل نصوص) |
| `index-corpora`, `compare`, `compare-all`, `build-registry`, `propose`, `assemble-sequences`, `build-atlas`, `render`, الاختبارات | لأ، كلها من ملفات المستودع |

## ٥. مسارات غلط اتصلحت أو اتسجلت

1. `README.md` كان **فاضي (٠ بايت)**. اتكتب فيه مدخل إنجليزي قصير بيوصّل لـ `RUN.md`.
2. `README_AR.md` بيقول النصوص في `data/corpora/` والتسلسلات في `data/glyph_sequences.csv`. الملفات الفعلية في `prepared/corpora/` و`prepared/glyph_sequences.csv`. الأوامر زي ما هي مكتوبة في `README_AR.md` بتفشل.
3. `README_AR.md` سطر ١١٩: `download-corpora --sources data/corpus_sources.csv` — الملف مش موجود. الموجود `prepared/data/corpus_sources.csv` (وعلى الفرع ده بقى هو الافتراضي)، و`data/corpus_sources.template.csv` قالب.
4. على `main`: `--registry` الافتراضي `data/language_registry/language_registry.csv` والملف مش موجود في أي مكان في `main`، و`--corpora` الافتراضي `data/corpora` مش موجود. يعني `index-corpora` و`compare-all` مش بيشتغلوا على `main` خالص.
5. `scripts/run_linux.sh` و`scripts/run_windows.bat` بينادوا `fetch-manifest` و`download-pages` بس، يعني بينزّلوا صور ومش بيشغّلوا أي مقارنة. مش مسار مكسور، بس مش حزمة تشغيل كاملة.

## ٦. حدود معروفة (مكتوبة صريحة)

- `compare-all` محتاج من دقيقتين لدقيقتين ونص. بيشتغل وبيخلص من غير أي خطأ (اتأكدت بتشغيل كامل للسجل على تلت أجزاء)، بس التشغيل الواحد أطول من الـ ١٢٠ ثانية المتاحة للأمر الواحد عندي.
- كل نص لغة هو ملف واحد (`prepared/corpora/<code>/<code>.txt`)، والمقارنة استكشافية: بتقيس تباعد توزيعات مش بتثبت لغة.
- مفيش أي تغيير في منطق الحساب في الفرع ده. الرقم `held_out_js_divergence` لليوناني طلع نفسه بالظبط على `main` لما ادّيت المسارات صريحة (`0.8445677552132742`).

---

# RUN.md (English)

Branch: `run-package-2026-12-28`, based on `wire-corpora-20261228` (`c31da0e`). Tested 2026-12-28 from clean clones. Every number below is real output; the verbatim transcript is in `RUN-LOG.txt`.

## Requirements

Python 3.10 or newer (tested on 3.10.12), `git` (tested 2.34.1), and internet for the install step only.

Tested versions: requests 2.34.2, Pillow 12.3.0, numpy 2.2.6, opencv-python-headless 5.1.0.95, regex 2026.9.29 (plus certifi 2026.11.20, charset-normalizer 3.5.3, idna 3.22, urllib3 2.8.1). `requirements.txt` uses `>=`, so newer versions may install.

## Setup

```bash
git clone --branch run-package-2026-12-28 https://github.com/NoraaMahdy/Voynich-Decoder.git
cd Voynich-Decoder
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Windows: `.venv\Scripts\activate` instead of the fourth line.

## Commands, in order

```bash
python -m unittest discover -s tests -v      # expect: Ran 10 tests ... OK
python -m voynichlab.cli --version            # expect: 0.3.0
python -m voynichlab.cli index-corpora        # expect: 29 indexed files, 29 languages, 27761 registry records
python -m voynichlab.cli compare --language-id ell   # ~9 s, writes results/mapping_ell.csv
python -m voynichlab.cli compare-all          # ~3 min, writes results/all_languages/
```

Expected `index-corpora` output:

```json
{"indexed_files": 29, "languages_with_corpora": 29, "registry_languages_total": 27761,
 "coverage_file": "data/language_registry/language_corpus_coverage.csv"}
```

Expected `compare --language-id ell`: 119 source grapheme types, coverage 1.0, glyph inventory 149, 12 pages (9 training, 3 held out), `training_js_divergence` 0.8216265750548368, `held_out_js_divergence` 0.8445677552132742, random baseline mean 0.890170640420382.

`compare-all` walks all 27761 registry records. Actual counts from a complete pass over the registry:

| Status | Count |
|---|---|
| `compared` | **29** |
| `corpus_not_imported_yet` | **22461** |
| `catalogued_non_language_record` | **5271** |
| Total | 27761 |

29 + 22461 + 5271 = 27761, so every catalogue row is accounted for. Output goes to `results/all_languages/`, mainly `all_language_comparison_status.csv` plus one comparison JSON per language that was compared.

Timing: 131 s of compute for the whole catalogue (46 + 48 + 37) on a 2-core machine, so a single run takes about two to two and a half minutes. The counts come from a complete pass over the registry, run as three registry files with the header kept, because one shell call in my session is capped at 120 s: a single full run was killed at 110 s and again at 116 s, with no exception or stall. See PART 3 of `RUN-LOG.txt`.

## Steps that need internet

`pip install -r requirements.txt`, `fetch-manifest`, `download-pages`, `download-corpora`. Everything else runs offline from files in the repo.

## Wrong paths found

1. `README.md` was empty (0 bytes). It now points to this file.
2. `README_AR.md` says corpora live in `data/corpora/` and sequences in `data/glyph_sequences.csv`; the shipped files are `prepared/corpora/` and `prepared/glyph_sequences.csv`. The README's commands fail as written.
3. `README_AR.md` line 119 uses `--sources data/corpus_sources.csv`, which does not exist. The real file is `prepared/data/corpus_sources.csv` (now the default on this branch); `data/corpus_sources.template.csv` is a template.
4. On `main`, the default `--registry data/language_registry/language_registry.csv` does not exist anywhere in that branch, and the default `--corpora data/corpora` does not exist either. So `index-corpora` and `compare-all` cannot run on `main` at all.
5. `scripts/run_linux.sh` and `scripts/run_windows.bat` only fetch the manifest and five pages; they never reach a comparison. Not broken, just not a run package.

## Known limits

- `compare-all` needs about two to two and a half minutes. It completes with no error (verified by a complete pass over the registry in three parts), but a single invocation runs longer than the 120 s per-command cap in my session.
- Each language is one text file. The comparison measures distributional divergence; it does not prove a language.
- No computational logic was changed on this branch. The Greek `held_out_js_divergence` is identical on `main` when the paths are passed explicitly (`0.8445677552132742`).
