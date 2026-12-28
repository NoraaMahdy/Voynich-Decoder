# مختبر فوينيتش البصري — الإصدار 0.3

## المبدأ الحاكم

هذا الإصدار **لا يستخدم أي تفريغ أبجدي أو مفتاح transliteration** للمخطوط. مصدر الرمز هو صورة صفحة MS 408، ثم تُنشأ قصاصات من الصورة ويُعطى كل شكل معرّفًا محايدًا مثل `G001`. لا تُنسب إلى هذه المعرّفات أصوات أو حروف مسبقًا.

لا يوجد ملف تفريغ سابق داخل الحزمة. ولا توجد خطوة تستورد نظام ترميز أبجدي خارجيًا.

## حالة التحقق من هذا الملف

كل أمر في هذا الملف اتشغّل من كلون نضيف للفرع `run-package-2026-12-28`، والخرج بالحرف وكود الخروج في `RUN-LOG.txt` وفي الملف المرفق مع التسليم. الجدول ده ملخص:

| الأمر | النتيجة | كود الخروج |
|---|---|---|
| `python -m unittest discover -s tests -v` | 10 اختبارات OK | 0 |
| `fetch-manifest` | 213 لوحة، "Cipher manuscript" | 0 |
| `download-pages --limit 5` | 5 صور في `data/pages/` في 65 ثانية | 0 |
| `download-pages --all` | **مشغّلتهوش** (213 صورة، مش عملي في جلسة اختبار) | - |
| `propose --image data/pages/002_1r.jpg` | 44 سطر، 1296 مكوّن في 16 ثانية | 0 |
| `propose-folder --images data/pages` | 5 صور، 141 سطر، 4577 مكوّن، 28 مستبعد في 53 ثانية | 0 |
| `assemble-sequences --components prepared/component_annotations.csv` | 373 سطر | 0 |
| `build-atlas --components prepared/component_annotations.csv` | **0 رمز**، لأن صور القصاصات مش موجودة في المستودع (تفصيل تحت) | 0 |
| `build-registry --output /tmp/reg-test` | بنى السجل من Glottolog + ISO في 3.6 ثانية | 0 |
| `download-corpora --sources prepared/data/corpus_sources.csv` | **فشل**: HTTP 429 من ويكيبيديا بعد 12 مصدر من 29 | 1 |
| `index-corpora` | 29 ملف، 29 لغة، 27761 سجل | 0 |
| `compare --language-id ell` | `held_out_js_divergence` = 0.8445677552132742 | 0 |
| `compare-all` | 29 مقارنة، 22461 مش مستورد، 5271 سجل غير لغوي، 131 ثانية | 0 |
| `render --text prepared/corpora/ell/ell.txt ...` | كتب الصورة، بس الأطلس فاضي (تفصيل تحت) | 0 |

## ما الذي ينفذه الإصدار؟

1. يجلب بيان صور Yale IIIF للمخطوط، ويفهرس اللوحات وصورها.
2. ينزل صور الصفحات من خدمة IIIF، صفحة واحدة أو مجموعة محددة أو كل اللوحات.
3. يقترح أسطرًا ومكونات مرئية أولية بواسطة معالجة الصور؛ هذه **مقترحات قصّ فقط** وليست قراءة آلية صحيحة للرموز.
4. ينتج قصاصات وصور contact sheets وملف CSV يراجعه الباحث. يدوّن الباحث `glyph_id` محايدًا، ويصحح الدمج/التقسيم، ويحدد حدود الكلمات.
5. يجمع التسلسل المرئي للرموز من الصفحات التي تمت مراجعتها يدويًا.
6. يبني سجلًا واسعًا للغات من Glottolog وISO 639-3، ويُبقي اللغات القديمة والتاريخية والمنقرضة والحية والإنشائية والماكرو-لغات واللهجات، كما يحفظ رموز التقاعد. يسجل العائلات/الأكواد الخاصة لكن لا يعاملها كلغة قابلة للمقارنة.
7. يفهرس النصوص الرقمية الموجودة في `prepared/corpora/<language_id>/` أو المُنزّلة من ملف مصادر موثق.
8. يتيح تجربة خريطة استكشافية من عناقيد الحروف في اللغة إلى قصاصات الرموز الفعلية، ثم إنشاء صورة للنص بعد تحويله.

## ما لا يدّعيه الإصدار

- اقتراحات Connected Components لا تعني أن كل مكوّن يساوي رمزًا مستقلًا؛ الرمز قد يتصل بغيره، وقد تنفصل علامة من الرمز. لذلك يلزم تصحيح يدوي.
- سجل Glottolog + ISO كبير ومفيد، لكنه ليس ادعاءً بأن هناك قائمة ميتافيزيقية نهائية متفقًا عليها لكل لغة/لهجة في التاريخ. `registry_audit.json` يسجل الأعداد والمصادر والإضافات غير المطابقة.
- لا يحتوي ملف سجل اللغات وحده على جميع النصوص الرقمية. يجب ربط كل لغة بنصوص فعلية وبيانات مصدر وترخيص. `language_corpus_coverage.csv` يظهر كل سجل، بما في ذلك ما لم يُستورد نصه بعد؛ لا يتم إسقاطه من القائمة بصمت.
- نموذج المقارنة الحالي واحد فقط: تحويل عنقود Unicode grapheme إلى معرّف رمز مرئي بطريقة many-to-one، مع تحسين مسافة Jensen–Shannon على توزيعات 1-gram/2-gram/3-gram واختبار على صفحات محجوبة. إنه **اختبار فرضية إحلال واحدة** وليس طريقة تمثيل شاملة لكل أنظمة الكتابة، ولا يثبت أن اللغة المرشحة هي لغة المخطوط.
- متوسط الخرائط العشوائية في التقرير تشخيصي فقط، وليس قيمة p ولا اختبار دلالة إحصائية.
- الخط المرئي في الإخراج مركّب من صور رموز مقصوصة من صفحات الكتاب، وليس خط Unicode قابلًا للتثبيت أو إعادة استخدامه كنظام كتابة أصلي.

## التثبيت

Python 3.10 أو أحدث (اتجرب على 3.10.12). من داخل مجلد المشروع:

```bash
python3 -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows:
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

أو شغّل السكربت اللي بيعمل كل حاجة من أول خطوة لآخر مقارنة:

```bash
bash scripts/run_linux.sh              # لينكس وماك
scripts\run_windows.bat             # ويندوز
```

لو الملف مش متسجل executable عندك، `bash scripts/run_linux.sh` بيشتغل في كل الأحوال، أو شغّل `chmod +x scripts/run_linux.sh` مرة واحدة.

السكربت بيعمل خمس خطوات: البيئة الافتراضية، تنصيب المتطلبات، الاختبارات، `index-corpora`، وبعدها `compare` و`compare-all`. اتجرب من كلون نضيف وخلص بكود خروج 0. ولو عايز تجربة سريعة من غير ما تستنى المقارنة الكاملة:

```bash
bash scripts/run_linux.sh --steps 50
```

خد بالك: `--steps` بيقلل خطوات تحسين الخريطة، فالأرقام بتختلف. التجربة السريعة طلعت `held_out_js_divergence` = 0.8780810161420782 لليوناني، والتشغيل الافتراضي بيدّي 0.8445677552132742. الأرقام اللي في الجدول فوق كلها من التشغيل الافتراضي إلا لو مكتوب غير كده.

ولو التنصيب اتقطع في النص، هتلاقي خطأ `ImportError` عن `cv2` أو `libavcodec`. ساعتها أعد تنصيب OpenCV:

```bash
python -m pip install --force-reinstall --no-deps opencv-python-headless
```

## سير العمل

### 1) جلب صور المخطوط (محتاج إنترنت)

```bash
python -m voynichlab.cli fetch-manifest
python -m voynichlab.cli download-pages --limit 5
```

المتوقع: `fetch-manifest` بيطلع 213 لوحة واسم "Cipher manuscript"، و`download-pages --limit 5` بينزل 5 صور في `data/pages/` (حوالي 2 ميجا للصورة، حوالي دقيقة).

تنزيل كل اللوحات الـ213:

```bash
# مشغّلتهوش في اختبار الحزمة: 213 صورة بحجم حوالي 2 ميجا للصورة.
python -m voynichlab.cli download-pages --all
```

الصور بتنزل من بيان Yale الرسمي بالدقة الأصلية افتراضيًا (`--max-dimension 0`). لتقليل الحجم استخدم مثلًا `--max-dimension 2600`. فيه لوحات مطوية وأجزاء متعددة؛ مش كل Canvas صفحة نص عادية.

أسماء الملفات بتتولد من ترتيب اللوحة واسمها، مش من رقم الصفحة لوحده. أول خمسة ملفات مثلًا: `000_Front_cover.jpg`، `001_Inside_front_cover.jpg`، `002_1r.jpg`، `003_1v.jpg`، `004_2r.jpg`. شوف `data/pages/downloaded_pages.csv` عشان تعرف الاسم الفعلي قبل ما تشغّل `propose`.

### 2) اقتراح الأسطر والقصاصات

```bash
python -m voynichlab.cli propose-folder --images data/pages --output data/annotations
```

المتوقع على أول 5 صور: 141 سطر و4577 مكوّن و28 مكوّن مستبعد خارج منطقة النص المكتشفة آليًا، في حوالي 53 ثانية.

أو صفحة واحدة:

```bash
python -m voynichlab.cli propose --image data/pages/002_1r.jpg --page-id 1r --output data/annotations
```

المتوقع: 44 سطر و1296 مكوّن في حوالي 16 ثانية.

افتح `component_annotations.csv` و`contact_sheets/` في برنامج جداول/عرض صور. راجع كل قصاصة:

- اكتب معرّفًا محايدًا مثل `G001` في `glyph_id`.
- إذا كانت القصاصة تحتوي رمزين متصلين، صحح حدودها أو أضف قصاصات منفصلة بدل تسجيلها رمزًا واحدًا.
- إذا كان الرمز مقسومًا إلى أكثر من connected component، اجمعه في سجل واحد أو عيّن نفس `glyph_id` وفق قرار المراجع.
- صحح `reading_order` إذا لزم.
- ضع `space_before=true` قبل أول رمز في كل كلمة بعد الأولى.
- بعد المراجعة غيّر `review_status` إلى `reviewed`. كل من تجميع التسلسلات وبناء الأطلس يتجاهل أي سجل لم يحمل حالة مراجعة صريحة.

لا تُدخل أي مقابلة صوتية أو حرفية في مرحلة إنشاء المعجم البصري.

### 3) تجميع التسلسل وبناء أطلس الصور

الملف اللي فيه مراجعة بشرية كاملة واللي بيشحنه المستودع هو `prepared/component_annotations.csv` (12884 سطر، كلهم `reviewed`). عشان تبني منه:

```bash
python -m voynichlab.cli assemble-sequences --components prepared/component_annotations.csv --output data/glyph_sequences.csv
python -m voynichlab.cli build-atlas --components prepared/component_annotations.csv --output data/glyph_atlas
```

المتوقع من `assemble-sequences`: 373 سطر. لاحظ إن الملف المشحون `prepared/glyph_sequences.csv` فيه 356 سطر، يعني مش نفس الملف الناتج من إعادة التجميع، فخد بالك من أي مقارنة بتستخدم أنهي واحد فيهم.

`build-atlas` بيطلع **0 رمز** على كلون نضيف، وكوده سليم: هو بينسخ صورة القصاصة اللي في عمود `crop_path`، والعمود ده بيشير لـ `../prepare-missing/proposals/glyph_crops/...` وده مش موجود في المستودع. عشان الأطلس يشتغل لازم تكون القصاصات موجودة على نفس المسارات (يعني من جلسة `propose` اتعملت على نفس الجهاز). الأمر بيكمل بكود خروج 0 حتى لو الأطلس فاضي، فالرقم اللي بيتطبع `glyph_types` هو اللي يقولك إنه فاضي.

ولو انت عايز تبني من مراجعتك انت، سيبه على الافتراضي `data/annotations/component_annotations.csv` بعد ما تحوّل حالات `review_status` لـ `reviewed`.

الناتجان المتوقعان لما القصاصات تكون موجودة:
- `data/glyph_sequences.csv`: تسلسلات الرموز المحايدة حسب الصفحة والسطر.
- `data/glyph_atlas/G001.png` وما شابه: مثال صورة حقيقي لكل رمز.

### 4) بناء سجل اللغات

السجل مبني ومشحون بالفعل في `data/language_registry/language_registry.csv` (27761 سجل). مش محتاج تبنيه عشان تشتغل. ولو عايز تعيد بناءه من المصادر:

```bash
python -m voynichlab.cli build-registry --output /tmp/reg-test
```

اتجرب بالأمر ده بالظبط (الخرج في مجلد مؤقت عشان ميكتبش فوق الملف المشحون) وخلص في 3.6 ثانية. ولو شغّلته من غير `--output` هيكتب فوق `data/language_registry/` نفسه.

المخرجات:
- `data/language_registry/language_registry.csv`
- `data/language_registry/registry_audit.json`

يبقى كل سجل مستقلًا بمعرّفه. لا تدمج أسماء متشابهة تلقائيًا؛ يربط ISO بـ Glottolog فقط عبر code crosswalk صريح. لإضافة لغة موثقة لا تظهر في المصدرين، انسخ `data/manual_language_additions.template.csv` إلى `data/manual_language_additions.csv` واملأ المعرف والاسم ونوع اللغة ونظام الكتابة والمصدر، ثم أعد بناء السجل. الإضافات اليدوية تظل موسومة كمضافة يدويًا حتى مراجعتها.

### 5) إضافة النصوص الرقمية

النصوص المشحونة مع المستودع في `prepared/corpora/`، مجلد لكل لغة بمعرّف ISO 639-3، وملف نصي واحد في كل مجلد:

```text
prepared/corpora/
  ell/ell.txt
  heb/heb.txt
  cop/cop.txt
  ... 29 لغة
```

`index-corpora` على الفرع ده بيفهرس `prepared/corpora` افتراضيًا. ولو أضفت نصوص من عندك:

```text
prepared/corpora/<iso639-3>/<code>.txt
```

ثم:

```bash
python -m voynichlab.cli index-corpora
```

المتوقع: 29 ملف مفهرس، 29 لغة عندها نص، 27761 سجل في السجل، وملفات `data/language_registry/corpus_index.csv` و`data/language_registry/language_corpus_coverage.csv`.

أمر التنزيل من قائمة المصادر **مش شغال** حاليًا ومش محتاجه، لأن النصوص مشحونة أصلًا:

```bash
# فشل في الاختبار: HTTP 429 Too Many Requests من bn.wikipedia.org بعد 12 مصدر من 29.
# python -m voynichlab.cli download-corpora --sources prepared/data/corpus_sources.csv
```

لو حبيت تجربه، شغّله على دفعات صغيرة بينها وقت، أو نزّل النصوص بإيدك في `prepared/corpora/<code>/`. كل مصدر محتاج URL مباشر وترخيص مسجل، والبرنامج مش بيتجاوز تراخيص النصوص.

### 6) المقارنة الاستكشافية

اليوناني `ell` من اللغات المشحونة:

```bash
python -m voynichlab.cli compare --language-id ell
```

المتوقع في حوالي 9 ثواني: 119 نوع حرف مغطى بالكامل، مخزون 149 رمز، 12 صفحة (9 تدريب و3 محجوزة)، `training_js_divergence` = 0.8216265750548368، `held_out_js_divergence` = 0.8445677552132742، خط الأساس العشوائي 0.890170640420382، وملف `results/mapping_ell.csv`.

مش شرط تكون `ara` موجودة. الموجود حاليًا: `aii ben brb bzi chr cmn cop crk div dzo ell epo guj heb hye juy kan kat kjg kor mvf mya nqo rus san tam tel tir uig`. أي كود تاني هيطلع "لا توجد ملفات نصية" لحد ما تضيف نصه.

للتشغيل الجماعي:

```bash
python -m voynichlab.cli compare-all
```

بيعدّي على 27761 سجل وياخد حوالي دقيقتين ودقيقتين ونص. النتيجة الفعلية: 29 لغة اتقارنت، 22461 `corpus_not_imported_yet`، 5271 `catalogued_non_language_record`، والمجموع 27761. المخرجات في `results/all_languages/`، وأهمها `all_language_comparison_status.csv`. عدم استيراد corpus مش بيحذف اللغة من السجل.

### 7) إخراج نص بصري

```bash
python -m voynichlab.cli render --text prepared/corpora/ell/ell.txt --mapping results/mapping_ell.csv --atlas data/glyph_atlas --output results/ell_as_voynich.png
```

الأمر بيكتب الصورة بكود خروج 0. بس خد بالك: لو الأطلس فاضي (زي كلون نضيف، لأن صور القصاصات مش في المستودع) الصورة مش هتكون فيها رموز حقيقية. لازم تشغّل `propose` على نفس الجهاز وتعمل الأطلس الأول.

الرموز غير الموجودة في الخريطة تظهر كفراغ قصير بدل اختلاق شكل غير موجود.

## الاختبارات

```bash
python -m unittest discover -s tests -v
```

المتوقع: 10 اختبارات، كلها OK، في أقل من ثانية. الاختبارات محلية ولا تتصل بالإنترنت؛ وهي تتحقق من قراءة IIIF 2/3، ومعالجة Unicode، واقتراحات الصورة على عينة مصطنعة، وتجميع التسلسل، وبناء الأطلس والإخراج البصري.

## المصادر وحقوق الاستخدام

- Yale Beinecke MS 408: https://beinecke.library.yale.edu/beinecke/collections/beinecke-cipher-voynich-manuscript
- Yale IIIF manifest: https://collections.library.yale.edu/manifests/2002046
- Glottolog downloads: https://glottolog.org/download
- ISO 639-3 downloads: https://iso639-3.sil.org/code_tables/download_tables
- OPUS corpora catalogue: https://opus.nlpl.eu/
- CLTK corpus documentation: https://v0.cltk.org/en/latest/importing_corpora.html

صور المخطوط تبقى مستضافة من ييل؛ هذه الحزمة لا تعيد توزيع صورها. على المستخدم مراجعة شروط Yale وحقوق كل corpus قبل التنزيل أو إعادة الاستخدام.
