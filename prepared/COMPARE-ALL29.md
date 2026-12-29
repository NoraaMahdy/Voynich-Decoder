# مقارنة الـ29 لغة — Voynich-Decoder

إعدادات: steps=2000، seed=20261226، الكود v03-fixed بعد إصلاح ثبات مفاتيح JS، التسلسل glyph_sequences.csv بعد إصلاح فواصل الكلمات.

| # | لغة | held_out_js | baseline عشوائي | training_js | أنواع حروف المصدر |
|---|---|---|---|---|---|
| 1 | bzi | 0.6799 | 0.8947 | 0.6978 | 199 |
| 2 | dzo | 0.6838 | 0.8560 | 0.6496 | 461 |
| 3 | div | 0.7028 | 0.8677 | 0.6837 | 336 |
| 4 | tir | 0.7106 | 0.8634 | 0.6978 | 292 |
| 5 | hye | 0.7135 | 0.8979 | 0.6986 | 160 |
| 6 | cop | 0.7212 | 0.9070 | 0.7135 | 60 |
| 7 | chr | 0.7252 | 0.8822 | 0.7251 | 168 |
| 8 | ben | 0.7274 | 0.8610 | 0.7031 | 544 |
| 9 | rus | 0.7321 | 0.8927 | 0.7254 | 133 |
| 10 | mvf | 0.7340 | 0.9211 | 0.7299 | 49 |
| 11 | kat | 0.7355 | 0.9109 | 0.7486 | 116 |
| 12 | aii | 0.7360 | 0.8807 | 0.7247 | 311 |
| 13 | guj | 0.7410 | 0.8598 | 0.7088 | 586 |
| 14 | kan | 0.7412 | 0.8652 | 0.7168 | 484 |
| 15 | brb | 0.7419 | 0.8552 | 0.7148 | 467 |
| 16 | tel | 0.7444 | 0.8566 | 0.7331 | 763 |
| 17 | mya | 0.7448 | 0.8747 | 0.7237 | 1132 |
| 18 | san | 0.7532 | 0.8616 | 0.7373 | 998 |
| 19 | kor | 0.7566 | 0.8508 | 0.7292 | 702 |
| 20 | crk | 0.7592 | 0.9078 | 0.7512 | 89 |
| 21 | ell | 0.7714 | 0.8956 | 0.7567 | 119 |
| 22 | tam | 0.7756 | 0.8708 | 0.7523 | 263 |
| 23 | heb | 0.7763 | 0.8976 | 0.7673 | 96 |
| 24 | juy | 0.7765 | 0.8758 | 0.7397 | 279 |
| 25 | cmn | 0.7765 | 0.8680 | 0.7689 | 1431 |
| 26 | kjg | 0.7782 | 0.8852 | 0.7645 | 321 |
| 27 | uig | 0.7830 | 0.9191 | 0.7975 | 74 |
| 28 | nqo | 0.7917 | 0.8906 | 0.7679 | 130 |
| 29 | epo | 0.8291 | 0.9045 | 0.8027 | 93 |

## الأمر اللي بيعيد توليد الملفات دي

```bash
python3 scripts/compare29.py
```

بيشغّل نفس دالة المقارنة على الـ29 لغة بنفس الوسائط (steps=2000، max-source-symbols=128، seed=20261226) ويكتب `comparison_<lang>.json` و`log_<lang>.txt` و`mapping_<lang>.csv` في `prepared/compare-all29/` بمسارات نسبية. المجلد فيه ٨٧ ملف (٢٩ comparison + ٢٩ log + ٢٩ mapping)، منهم ٦١ اتغيروا في الجولة دي (٢٩ comparison + ٢٩ log + ٣ mapping) والباقي زي ما هو. من كلون نضيف، الأمر بيرجّع الـ٦١ دول مطابقين بالبايت للمنشورين، والتحقق ده اتعمل بعد تثبيت `regex==2026.9.29`.

## تحديث ٢٩ ديسمبر ٢٠٢٦: تحذير الصياغة وتثبيت نسخة regex

الملفات دي أعيد توليدها بعد تغيير نص `interpretation_warning` في `voynichlab/compare.py`، وبعد تحويل المسارات المسجّلة في `source_files` و`mapping_csv` لمسارات نسبية جوه المستودع (كانت مسارات مكنة التوليد القديمة `/home/hatch/...`). كود الحساب نفسه ما اتغيرش: الفرق في `compare.py` نص التحذير وdocstring بس.

٢٦ لغة من ٢٩ طلعت أرقامها مطابقة بالحرف، و`mapping_<lang>.csv` مطابق بايت ببايت. تلات لغات اتغيرت أرقامها:

| اللغة | held_out قديم | held_out جديد | training قديم | training جديد | أنواع المصدر |
|---|---|---|---|---|---|
| ben | 0.7358 | 0.7274 | 0.7101 | 0.7031 | 544 → 544 |
| brb | 0.7476 | 0.7419 | 0.7170 | 0.7148 | 467 → 467 |
| mya | 0.7827 | 0.7448 | 0.7670 | 0.7237 | 1161 → 1132 |

السبب المرجّح، ومش مثبت للنسخة بالظبط: تقسيم تتابعات grapheme في الخطوط المركبة (البنغالي، الخميري/البراو، البورمي) بيتغير بين نسخ مكتبة `regex`. جرّبت أربع نسخ على نفس ملفات المستودع: 2024.11.6 و2025.7.34 بيدّوا mya = 705 نوع، و2025.11.3 و2026.9.29 بيدّوا 1132؛ والرقم القديم 1161 مش مطابق لأي منهم، يعني نسخة مكنة التوليد القديمة كانت بينهم. عشان كده التثبيت هو الإصلاح مش التوضيح: `requirements.txt` فيه دلوقتي `regex==2026.9.29`، والأرقام في الجدول فوق من النسخة دي.

الأثر على الترتيب نفسه، مش على الأرقام بس: mya اتحرك من المركز ٢٦ إلى المركز ١٧ (0.7827 → 0.7448)، وben من ١١ إلى ٨، وbrb من ١٦ إلى ١٥.


## حدود صريحة
- معرفات الرموز آلية بالعنقدة البصرية (159 عنقودًا من 12 صفحة)، مش مراجعة بشرية.
- فواصل الكلمات مستخرجة آليًا من فجوات المواضع بعتبة 20px معلنة (3,171 فاصلًا)، وحساسية العتبة غير مقاسة في هذا التشغيل.
- الـbaseline تشخيصي فقط، مش p-value ولا نموذج عدم مُحسَّن مطابق.
- الترتيب هنا هو ترتيب بتباعد التوزيعات اللي بيقيسه الموديل، وهو خطوة قياس في أداة هدفها حل المخطوطة واللغة؛ صفر كلمات مقروءة لحد دلوقتي.
- الست لغات السابقة أعيدت ضمن الكل وطابقت أرقام compare-fixed1 بالحرف.

## هاشات
- glyph_sequences.csv sha256 062ff00330c671042c82279f2afdf546e2fdbbe624578d0cbb684aff3d142c4f
- compare-all29/comparison_bzi.json sha256 8f94827bf1603de1317e56d1725938bf4ef9e227e75c64772695593456f07cf2
- compare-all29/comparison_dzo.json sha256 40acfe7e7d8d351cb2d169aff10a2cdd2fc940c5e8c7191d868e6cde5b0d2c49
- compare-all29/comparison_div.json sha256 13286cfa6d397bfc7444cb804d05422eb9a6f960d32f025940929e4bf9c7f03e
- compare-all29/comparison_tir.json sha256 1e21f725d62dfd0db985cac2937b2599aa286c558c88ed718903f18608396341
- compare-all29/comparison_hye.json sha256 68c15a159c10a8042ff32409ac2ec17bfe07b84ad4e2e6f92d9e54dcd0e9a837
- compare-all29/comparison_cop.json sha256 71bdca781f79198dd625dbe3bf62293e7e8e1f95cae2d46cbd524c8f6b18df6f
- compare-all29/comparison_chr.json sha256 1c9623bd34d09b7bd099d4bc4935d5716a23cbbd2633351b8bbb4b35d69eceb8
- compare-all29/comparison_rus.json sha256 9352bdc1b2bc4420502fbf74b46d24b573f71980b974af99006c8c8767a774c1
- compare-all29/comparison_mvf.json sha256 ff77f113fb4396e5df6d7b4d02edce4c46ac20b95a276f96a6d3849171cd001b
- compare-all29/comparison_kat.json sha256 8699fc627aaf6b1dc0617b05f7a6320d87406c8d00ab306506ab28fc67737eda
- compare-all29/comparison_ben.json sha256 c4b6b8c241f844afe69e2102d47c58e112f19be65a50f680dfb3c990d58c947c
- compare-all29/comparison_aii.json sha256 3a3ef62f6f0893afb98cfab287582f0395fed235c42e8ce717b4ff07cb92cf5c
- compare-all29/comparison_guj.json sha256 d1bda07a060e15dd9ce59bbeff41422ab7eafdfe1ff3777d69754557a94611d0
- compare-all29/comparison_kan.json sha256 d5cc046f3f5f0bbfe7d017ce1e25cfebaec72b089a924600a8ea43039aa7e8f5
- compare-all29/comparison_tel.json sha256 7078efd705d82ff9f435213214e997d88c85924b74f20e04c809ed07119e8b8f
- compare-all29/comparison_brb.json sha256 811e26344186146e589a25aaacc6eba56755338582baed3d74bfedf4462cee15
- compare-all29/comparison_san.json sha256 ec2a6e40b2948c0f3168ea499c41bc147f0ed51e24a81b3d24088cf21be73adc
- compare-all29/comparison_kor.json sha256 56132f7bc8d15cd50fc808293e1626733de5a42b3c95b016a880a978b9a6a6c0
- compare-all29/comparison_crk.json sha256 04ab26a702d74cb6fc589bcb5f48a22e2fb66301382ffc3ae0a9856418363508
- compare-all29/comparison_ell.json sha256 9fd6fa8036aa63322011f2b78207a8bbfc626ee0f21eb835586d8776f594263f
- compare-all29/comparison_tam.json sha256 a8efd6b48a12c0c8e222b59c67c8d31c31c6a242173a7077f010739d955b48fe
- compare-all29/comparison_heb.json sha256 e7b3e7488da5131b6fdc63281e8cee68c93538391c29c2f831b7d99aa630d1d4
- compare-all29/comparison_juy.json sha256 b46a43af4490242dd1714b5f6140aa9d3155b8cf95ab422e8b07a9f3b3b471ce
- compare-all29/comparison_cmn.json sha256 4d4d62c929b16b74456d2a9a7666569a298174a7b6daf9432da4ed67f18b2120
- compare-all29/comparison_kjg.json sha256 ab40c74bcc73046c3881df5c34599bb2c24e059f7e141da55d9e879a616c6aa4
- compare-all29/comparison_mya.json sha256 cc3467d811ead66eeac35d763afa2362b5178c3679a52b5c7ecfc51ca33797b5
- compare-all29/comparison_uig.json sha256 f49349871326441414cf3288bb2af82c67530f774cefbe5a6cbd1ee49b0bd586
- compare-all29/comparison_nqo.json sha256 7162bdfc9357ed6ad5a7f1d5773bb5d49c08aee52978f8683330fb6f9fb12506
- compare-all29/comparison_epo.json sha256 3bf72f0523e2010a60241a5d4dd62559df230e0d204edf48a33ac87d431a0594
