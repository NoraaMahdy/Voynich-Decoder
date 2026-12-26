# مختبر فوينيتش البصري — الإصدار 0.3

## المبدأ الحاكم

هذا الإصدار **لا يستخدم أي تفريغ أبجدي أو مفتاح transliteration** للمخطوط. مصدر الرمز هو صورة صفحة MS 408، ثم تُنشأ قصاصات من الصورة ويُعطى كل شكل معرّفًا محايدًا مثل `G001`. لا تُنسب إلى هذه المعرّفات أصوات أو حروف مسبقًا.

لا يوجد ملف تفريغ سابق داخل الحزمة. ولا توجد خطوة تستورد نظام ترميز أبجدي خارجيًا.

## ما الذي ينفذه الإصدار؟

1. يجلب بيان صور Yale IIIF للمخطوط، ويفهرس اللوحات وصورها.
2. ينزل صور الصفحات من خدمة IIIF، صفحة واحدة أو مجموعة محددة أو كل اللوحات.
3. يقترح أسطرًا ومكونات مرئية أولية بواسطة معالجة الصور؛ هذه **مقترحات قصّ فقط** وليست قراءة آلية صحيحة للرموز.
4. ينتج قصاصات وصور contact sheets وملف CSV يراجعه الباحث. يدوّن الباحث `glyph_id` محايدًا، ويصحح الدمج/التقسيم، ويحدد حدود الكلمات.
5. يجمع التسلسل المرئي للرموز من الصفحات التي تمت مراجعتها يدويًا.
6. يبني سجلًا واسعًا للغات من Glottolog وISO 639-3، ويُبقي اللغات القديمة والتاريخية والمنقرضة والحية والإنشائية والماكرو-لغات واللهجات، كما يحفظ رموز التقاعد. يسجل العائلات/الأكواد الخاصة لكن لا يعاملها كلغة قابلة للمقارنة.
7. يفهرس النصوص الرقمية التي تُضاف إلى `data/corpora/<language_id>/` أو تُنزّل من ملف مصادر موثق.
8. يتيح تجربة خريطة استكشافية من عناقيد الحروف في اللغة إلى قصاصات الرموز الفعلية، ثم إنشاء صورة للنص بعد تحويله.

## ما لا يدّعيه الإصدار

- اقتراحات Connected Components لا تعني أن كل مكوّن يساوي رمزًا مستقلًا؛ الرمز قد يتصل بغيره، وقد تنفصل علامة من الرمز. لذلك يلزم تصحيح يدوي.
- سجل Glottolog + ISO كبير ومفيد، لكنه ليس ادعاءً بأن هناك قائمة ميتافيزيقية نهائية متفقًا عليها لكل لغة/لهجة في التاريخ. `registry_audit.json` يسجل الأعداد والمصادر والإضافات غير المطابقة.
- لا يحتوي ملف سجل اللغات وحده على جميع النصوص الرقمية. يجب ربط كل لغة بنصوص فعلية وبيانات مصدر وترخيص. `language_corpus_coverage.csv` يظهر كل سجل، بما في ذلك ما لم يُستورد نصه بعد؛ لا يتم إسقاطه من القائمة بصمت.
- نموذج المقارنة الحالي واحد فقط: تحويل عنقود Unicode grapheme إلى معرّف رمز مرئي بطريقة many-to-one، مع تحسين مسافة Jensen–Shannon على توزيعات 1-gram/2-gram/3-gram واختبار على صفحات محجوبة. إنه **اختبار فرضية إحلال واحدة** وليس طريقة تمثيل شاملة لكل أنظمة الكتابة، ولا يثبت أن اللغة المرشحة هي لغة المخطوط.
- متوسط الخرائط العشوائية في التقرير تشخيصي فقط، وليس قيمة p ولا اختبار دلالة إحصائية.
- الخط المرئي في الإخراج مركّب من صور رموز مقصوصة من صفحات الكتاب، وليس خط Unicode قابلًا للتثبيت أو إعادة استخدامه كنظام كتابة أصلي.

## التثبيت

Python 3.10 أو أحدث. من داخل مجلد المشروع:

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## سير العمل المقترح

### 1) جلب صور المخطوط

```bash
python -m voynichlab.cli fetch-manifest
python -m voynichlab.cli download-pages --limit 5
```

للتنزيل الكامل بعد التأكد من حجم البيانات وشروط الاستخدام:

```bash
python -m voynichlab.cli download-pages --all
```

تُنزّل صور IIIF من بيان Yale الرسمي بالدقة الأصلية افتراضيًا (`--max-dimension 0`). لتقليل الحجم يمكن استخدام مثلًا `--max-dimension 2600`. توجد لوحات مطوية وأجزاء متعددة؛ لا يُفترض أن كل Canvas صفحة نصية عادية.

### 2) اقتراح الأسطر والقصاصات

```bash
python -m voynichlab.cli propose-folder --images data/pages --output data/annotations
```

أو صفحة واحدة:

```bash
python -m voynichlab.cli propose --image data/pages/000_1r.jpg --page-id 1r --output data/annotations
```

افتح `component_annotations.csv` و`contact_sheets/` في برنامج جداول/عرض صور. راجع كل قصاصة:

- اكتب معرّفًا محايدًا مثل `G001` في `glyph_id`.
- إذا كانت القصاصة تحتوي رمزين متصلين، صحح حدودها أو أضف قصاصات منفصلة بدل تسجيلها رمزًا واحدًا.
- إذا كان الرمز مقسومًا إلى أكثر من connected component، اجمعه في سجل واحد أو عيّن نفس `glyph_id` وفق قرار المراجع.
- صحح `reading_order` إذا لزم.
- ضع `space_before=true` قبل أول رمز في كل كلمة بعد الأولى.
- بعد المراجعة غيّر `review_status` إلى `reviewed`. كل من تجميع التسلسلات وبناء الأطلس يتجاهل أي سجل لم يحمل حالة مراجعة صريحة.

لا تُدخل أي مقابلة صوتية أو حرفية في مرحلة إنشاء المعجم البصري.

### 3) تجميع التسلسل وبناء أطلس الصور

```bash
python -m voynichlab.cli assemble-sequences
python -m voynichlab.cli build-atlas
```

الناتجان:
- `data/glyph_sequences.csv`: تسلسلات الرموز المحايدة حسب الصفحة والسطر.
- `data/glyph_atlas/G001.png` وما شابه: أمثلة صور حقيقية لكل رمز.

### 4) بناء سجل اللغات

```bash
python -m voynichlab.cli build-registry
```

المخرجات:
- `data/language_registry/language_registry.csv`
- `data/language_registry/registry_audit.json`

يبقى كل سجل مستقلًا بمعرّفه. لا تدمج أسماء متشابهة تلقائيًا؛ يربط ISO بـ Glottolog فقط عبر code crosswalk صريح. لإضافة لغة موثقة لا تظهر في المصدرين، انسخي `data/manual_language_additions.template.csv` إلى `data/manual_language_additions.csv` واملئي المعرف والاسم ونوع اللغة ونظام الكتابة والمصدر، ثم أعيدي بناء السجل. الإضافات اليدوية تظل موسومة كمضافة يدويًا حتى مراجعتها.

### 5) إضافة النصوص الرقمية

رتّب النصوص كالتالي:

```text
data/corpora/
  iso639-3/ara/arabic_corpus.txt
  iso639-3/lat/latin_corpus.txt
  glottolog/anci1244/ancient_hebrew.txt
```

أبسط طريقة هي حفظ ملفات نصية في مجلد باسم `record_id` أو رمز ISO أو Glottocode. ويمكنك ملء `data/corpus_sources.template.csv` باسم `data/corpus_sources.csv` ثم تشغيل:

```bash
python -m voynichlab.cli download-corpora --sources data/corpus_sources.csv
python -m voynichlab.cli index-corpora
```

كل مصدر يحتاج URL مباشرًا وترخيصًا مسجلًا. لا يتجاوز البرنامج تراخيص النصوص ولا يفترض أن كل مستودع متاح لإعادة التوزيع.

### 6) المقارنة الاستكشافية

بعد استيراد النصوص وإنجاز مراجعة عدد كافٍ من صفحات المخطوط:

```bash
python -m voynichlab.cli compare --language-id ara --steps 600
```

أو سجل لغة آخر باستخدام `record_id`/المجلد المقابل. للتشغيل الجماعي:

```bash
python -m voynichlab.cli compare-all --steps 300
```

التشغيل الجماعي يمر على سجل اللغات كله ويكتب حالة كل مدخل: `compared` أو `corpus_not_imported_yet` أو سبب الخطأ. عدم استيراد corpus لا يحذف اللغة من السجل.

### 7) إخراج نص بصري

```bash
python -m voynichlab.cli render --text data/corpora/ara/sample.txt --mapping results/mapping_ara.csv --atlas data/glyph_atlas --output results/ara_as_voynich.png
```

الرموز غير الموجودة في الخريطة تظهر كفراغ قصير بدل اختلاق شكل غير موجود.

## الاختبارات

```bash
python -m unittest discover -s tests -v
```

الاختبارات محلية ولا تتصل بالإنترنت؛ وهي تتحقق من قراءة IIIF 2/3، ومعالجة Unicode، واقتراحات الصورة على عينة مصطنعة، وتجميع التسلسل، وبناء الأطلس والإخراج البصري.

## المصادر وحقوق الاستخدام

- Yale Beinecke MS 408: https://beinecke.library.yale.edu/beinecke/collections/beinecke-cipher-voynich-manuscript
- Yale IIIF manifest: https://collections.library.yale.edu/manifests/2002046
- Glottolog downloads: https://glottolog.org/download
- ISO 639-3 downloads: https://iso639-3.sil.org/code_tables/download_tables
- OPUS corpora catalogue: https://opus.nlpl.eu/
- CLTK corpus documentation: https://v0.cltk.org/en/latest/importing_corpora.html

صور المخطوط تبقى مستضافة من ييل؛ هذه الحزمة لا تعيد توزيع صورها. على المستخدم مراجعة شروط Yale وحقوق كل corpus قبل التنزيل أو إعادة الاستخدام.
