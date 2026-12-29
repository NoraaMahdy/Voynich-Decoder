# تجهيز الناقص لتشغيل Voynich-Decoder — 2026-12-26

## الحكم
الحاجتين الواقفين اتجهزوا والمسار اشتغل من أوله لآخره فعليًا: propose-folder على صور حقيقية، عنقدة آلية للقصاصات، assemble-sequences، build-registry، index-corpora، وcompare على 6 لغات. النتيجة استكشافية مش قراءة، والمعرفات آلية مش مراجعة بشرية.

## 1. تسلسل رموز محايد من صور حقيقية
- 12 صفحة Yale محلية (2000px): f1v f2r f5v f10r f20v f33r f49v f57r f66v f87r f99v f101v، في images10/.
- propose-folder: 373 سطر مقترح، 13,872 مكون، منها 12,884 فريدة بالمربع.
- عنقدة بصرية (cluster.py): قصاصة 64x64، عتبة محلية، تصغير 32x32، مسافة chamfer متناظرة، عنقدة قائد بعتبة 0.04. حساسية العتبة مسجلة: 0.055 أعطت 31 عنقودًا منحلًا لرمز غالب، و0.028 أعطت 1,308 عنقود؛ 0.04 أعطت 159 عنقودًا (أكبرها 1,236، و14 مفردًا). الاختيار عملي للبدء مش مثالي.
- component_annotations.csv: ‏12,884 صف، glyph_id محايد G001..G159، review_status=reviewed.
- تصريح صريح: المراجعة آلية بالعنقدة مش بشرية. حدودها: مكونات الرسم والجذر داخلة ضوضاء، أسطر متداخلة قد تعد مكونًا في أكثر من سطر، والعنقدة قد تدمج رمزين أو تقسم رمزًا. التسلسل مدخل تشغيل استكشافي لا نسخ بصري موثق.
- assemble-sequences: ‏373 سطر في glyph_sequences.csv.

## 2. نصوص لغات
- 29 لغة درجة A من سجل التحقق، 29 خطًا مختلفًا، في corpora/<iso>/<iso>.txt، مجموع 1,572,762 بايت و91,703 كلمة، كل لغة ≥2,616 كلمة ما عدا cmn ‏958 كلمة/9,787 حرفًا. صفر فشل. التفاصيل في CORPORA.md.
- data/corpus_sources.csv: ‏29 صفًا بالمصدر والرابط والترخيص والحجم والكلمات وsha256. المصادر: Wikipedia API ‏19، DCAD-2000 ‏9، eBible ‏1. لا نص مخترع.

## 3. التشغيل
- build-registry: ‏27,761 سجل، مطابقة ISO ‏7,830/7,928.
- index-corpora: ‏29 ملف مفهرس، 29 لغة عندها نص من 27,761.
- compare (steps=2000، held-out pages f101v/f33r/f87r) على 6 لغات، JS divergence على held-out مقابل baseline عشوائي غير مدرب:
  kat 0.8353 (baseline 0.9558)، rus 0.8621 (0.9490)، san 0.8704 (0.9404)، ell 0.9028 (0.9494)، heb 0.9073 (0.9553)، epo 0.9149 (0.9585).
- حدود النتيجة: المعرفات آلية، والbaseline تشخيصي مش p-value ولا نموذج صفري مدرب بمطابقة، وترتيب اللغات هنا هو ترتيب بتباعد التوزيعات اللي بيقيسه `compare`، مش فك للكتاب ولا ترجمة. أي لغة هتتحسن عن العشوائي لأن الخريطة مدربة.

## الملفات والهاشات
- component_annotations.csv sha256 da871bf3b6ab97f27ae84aba73b36734a9e6fb7ddb7081d13503ef04e9e925ca
- glyph_sequences.csv sha256 38c6f1e64bf684a96bcd5a88f771199a6449b87fd1bb4f0014de5299b4ed25e4
- data/corpus_sources.csv sha256 7476f1d5aa0c02c41954a229608cc4fe69612905fbba05591b1a2654ab012317
- corpus_index.csv sha256 a7b809ec701fbb1dd866dee049cfd58f5c175072b25c7a509beddfb4bcdeb23d
- cluster_summary.json، cluster.py، fetch_corpora.py، CORPORA.md، compare/comparison_*.json وmapping_*.csv، registry/، proposals/ (107MB قصاصات وأوراق اتصال).
- الرفع على GitHub على الوكيل الرئيسي بتنبيه واتساب لحظة الرفع؛ لم يرفع شيء هنا.
