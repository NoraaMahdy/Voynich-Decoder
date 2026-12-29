# وحدة الرمز — حزمة نتائج (٢٩ ديسمبر ٢٠٢٦)

## إيه اللي اتعمل / What was done
قياس تثبيت وحدة الرمز في مخطوط فوينيتش على ٦ صفحات مصوّرة، بمقارنة كل تعريف تقطيع بمستطيلات الإيد (١٬٨٩٣ مستطيلاً في ٥٠ سطراً).
Twelve segmentation approaches were measured against 1,893 hand-drawn glyph boxes on six photographed pages.

## إيه اللي اتقاس / What was measured
- التعريف المباشر: ٩٨٨/١٨٩٣ = ٥٢٫٢٪ مقابل ٣٫٩٪ للقديم، بـ٣٫١٢ وحدة لكل حرف.
- قاعدة متعلَّمة: ٩٧٢/١٨٩٣ = ٥١٫٣٪ بـ١٫٠٤ وحدة لكل حرف.
- مخزون الأشكال بمقياس القديم (chamfer ٠٫٠٤): ٢٨٦ شكلاً مقابل ١٥٩.
- كل الأرقام في `numbers/`، والجدول الكامل في `REPORT.md`.

## إيه اللي مش متحل / What is not solved
حد الحرف مش في بنية الحبر (الاتصال، الفجوة، السماكة، العتمة، بروفايل العمود). المدى بين الصفحات للقاعدة المتعلَّمة ٠٫٥٩–١٫٩٣ وحدة لكل حرف، فمش أساس سليم لمعجم.
The glyph boundary is not recoverable from ink geometry by these methods. No new lexicon was produced; the published 3,544 / 2,239 / 116 remains the reference.

## الأمر الواحد / One command
```
bash run_all.sh          # يعيد numbers/ من الصور و prepared/
```
**مش بيتعاد / Not reproducible:** REPORT.pdf (يُبنى من HTML عبر كروم)، وقرارات تصنيف الـ٧٨٠ (تعتمد على حدود IoU المذكورة في الكود).

## المحتويات / Contents
- `STATE.md` — حالة العمل والمفتوح.
- `REPORT.md` / `REPORT.pdf` — التقرير الكامل بجدول كل الطرق.
- `scripts/` — سكربتات إنتاج الأرقام.
- `numbers/` — مخرجات JSON النهائية.
