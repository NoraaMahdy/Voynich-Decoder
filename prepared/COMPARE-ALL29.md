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
| 8 | rus | 0.7321 | 0.8927 | 0.7254 | 133 |
| 9 | mvf | 0.7340 | 0.9211 | 0.7299 | 49 |
| 10 | kat | 0.7355 | 0.9109 | 0.7486 | 116 |
| 11 | ben | 0.7358 | 0.8611 | 0.7101 | 544 |
| 12 | aii | 0.7360 | 0.8807 | 0.7247 | 311 |
| 13 | guj | 0.7410 | 0.8598 | 0.7088 | 586 |
| 14 | kan | 0.7412 | 0.8652 | 0.7168 | 484 |
| 15 | tel | 0.7444 | 0.8566 | 0.7331 | 763 |
| 16 | brb | 0.7476 | 0.8547 | 0.7170 | 467 |
| 17 | san | 0.7532 | 0.8616 | 0.7373 | 998 |
| 18 | kor | 0.7566 | 0.8508 | 0.7292 | 702 |
| 19 | crk | 0.7592 | 0.9078 | 0.7512 | 89 |
| 20 | ell | 0.7714 | 0.8956 | 0.7567 | 119 |
| 21 | tam | 0.7756 | 0.8708 | 0.7523 | 263 |
| 22 | heb | 0.7763 | 0.8976 | 0.7673 | 96 |
| 23 | juy | 0.7765 | 0.8758 | 0.7397 | 279 |
| 24 | cmn | 0.7765 | 0.8680 | 0.7689 | 1431 |
| 25 | kjg | 0.7782 | 0.8852 | 0.7645 | 321 |
| 26 | mya | 0.7827 | 0.8745 | 0.7670 | 1161 |
| 27 | uig | 0.7830 | 0.9191 | 0.7975 | 74 |
| 28 | nqo | 0.7917 | 0.8906 | 0.7679 | 130 |
| 29 | epo | 0.8291 | 0.9045 | 0.8027 | 93 |

## حدود صريحة
- معرفات الرموز آلية بالعنقدة البصرية (159 عنقودًا من 12 صفحة)، مش مراجعة بشرية.
- فواصل الكلمات مستخرجة آليًا من فجوات المواضع بعتبة 20px معلنة (3,171 فاصلًا)، وحساسية العتبة غير مقاسة في هذا التشغيل.
- الـbaseline تشخيصي فقط، مش p-value ولا نموذج عدم مُحسَّن مطابق.
- الترتيب ما بيثبتش لغة ولا قراءة ولا صحة فرضية الإحلال؛ نتيجة استكشافية فقط.
- الست لغات السابقة أعيدت ضمن الكل وطابقت أرقام compare-fixed1 بالحرف.

## هاشات
- glyph_sequences.csv sha256 062ff00330c671042c82279f2afdf546e2fdbbe624578d0cbb684aff3d142c4f
- compare-all29/comparison_bzi.json sha256 40b90a7ad736a9790fafb356662325399b712f0a787ac415aad201260fc4f8d7
- compare-all29/comparison_dzo.json sha256 3694bc1201f6e1ea2da58521df069cd24c22951f9e191478f1218c2cbb99d587
- compare-all29/comparison_div.json sha256 e1d1cc883486cf0b178aaf4131d8e090dd1d7b6f657429aff47e70dcd23f81d3
- compare-all29/comparison_tir.json sha256 6b6a31f6e2b49c4bc131bdd434e2bd84a4602d7a357834e22d51ebfb94044e4f
- compare-all29/comparison_hye.json sha256 91a3c6e8c5de94eff5e22a1d98f89a724517531fc433bbfc0264907aa180840a
- compare-all29/comparison_cop.json sha256 39e923e53b3e470d703269f8e77c9bccec41d584e79e9662a582abce7225eebf
- compare-all29/comparison_chr.json sha256 538fe83f3e37e328a47486e61d661ccb8a2e22374b9e69482ef1fa7815e7724a
- compare-all29/comparison_rus.json sha256 5ad8d063c1954cc0091787b2d5361e353b956d7ba5db5f93feb80994eabe4efc
- compare-all29/comparison_mvf.json sha256 b118d400f467056d0d5442516ae3cd105ba84a3485c9006ea3f476ccb34f64d8
- compare-all29/comparison_kat.json sha256 edbaa4df5bbede036cf0f65337439c404dbd2571a389095b26c3924309b557e3
- compare-all29/comparison_ben.json sha256 83380194e6a166c7e484f4d4554b40740aaf74a9a6d355ce231b866142179bad
- compare-all29/comparison_aii.json sha256 367db0e0b8c47db75ae0f6394206d5fad712ef92b9c2209e2691268bfe23b45e
- compare-all29/comparison_guj.json sha256 e5db22e8be14dbdd883dfb96aa6a1936c6555a128e7aa1dcf0016bc4c1b81f46
- compare-all29/comparison_kan.json sha256 2f74f57498501abf793ce9c35d0d02574b8a789de05e38767f55d5886bb88449
- compare-all29/comparison_tel.json sha256 b3ec83785fbec90733e05b28f9fd8cf28d951e8e4208670644688ec35c657a04
- compare-all29/comparison_brb.json sha256 3ed27d02b5e8a3c5392969c84bc8d0b7d53562620141d0c20387dda1a0defe6b
- compare-all29/comparison_san.json sha256 c376c63fc882c589c1e33a84007a03b5edd97848561f722900b53cf75c53381d
- compare-all29/comparison_kor.json sha256 c0e562a1e35c945e2f173448fc204ec3bbf5f4e91f1482dbe117c4860ea518d8
- compare-all29/comparison_crk.json sha256 5a9c44a88e8b47787918b0812f7dfb687bd22d4b23baa7470ec6f0d9ef17a2a9
- compare-all29/comparison_ell.json sha256 4dc1d79970b2551d7b6f1b27942552d7c3fb2afe75100b529e2c74a984595df9
- compare-all29/comparison_tam.json sha256 6b1becbb0691298dbf69e1eb83a84832e511604bddc1b9cdf593ba47f6d8cfa9
- compare-all29/comparison_heb.json sha256 a71636c04190ec7f7f2b4ca3735ef4d510a6b9fa285c87ef8bbbd4714a5932f8
- compare-all29/comparison_juy.json sha256 48013b08e56b70e4d5b9d690cf41ffe5f6a2114654f9e8ed1266cae5f6f91ad8
- compare-all29/comparison_cmn.json sha256 2a00051499cb16baac684108fb695382890e78dd657926ce542e15a6a827a4b9
- compare-all29/comparison_kjg.json sha256 2dabac06eb0eb520b25bd7b2486ba3da15ad5423c3fb74edcba8254b3b65d8b3
- compare-all29/comparison_mya.json sha256 0d7c4a9fea7b8085ae41d66f19572b1dbd196179750ea696d3cd0ce4b0a81593
- compare-all29/comparison_uig.json sha256 e20c22890c3e7f17f867cc23dbdcc786f970434a27047fa251722dad16681f59
- compare-all29/comparison_nqo.json sha256 2dbb0d2b1f07f6ebab75322f43754e61455f2b3d521696aad4a99aa4319c6ff5
- compare-all29/comparison_epo.json sha256 011e2c1a2670f2be4413f27d7d1260f10c4bec0720f6fd9e1b00c0bfdc764982
