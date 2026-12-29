# تثبيت وحدة الرمز في مخطوط فوينيتش: كل الطرق، أرقامها، وسبب النتيجة

المقياس في كل الجداول: مطابقة تامة بين الوحدة ومستطيل الإيد في `prepared/manual.csv` عند IoU ≥ الحد، على ١٬٨٩٣ مستطيلاً في ٥٠ سطراً على ٦ صفحات (f2r, f17r, f78r, f100r, f103r, f111r). خط الأساس القديم (تقطيع `prepared/component_annotations.csv`) هو ٧٤/١٨٩٣ = ٣٫٩٪.

## الجدول الكبير

| # | الطريقة | التطابق | وحدة/حرف | الزائد | النتيجة والسبب |
|---|---|---|---|---|---|
| ٠ | التقطيع القديم (خط الأساس) | ٧٤ (٣٫٩٪) | ٦٫٨ | ٧٠٧ | مكوّنات مش حروف |
| ١ | التعريف المباشر: حبر سوفولا + مكوّن متصل + إغلاق ١px + تقسيم العريض | **٩٨٨ (٥٢٫٢٪)** | ٣٫١٢ | ٤٬٧٨١ | أفضل تعريف ثابت؛ الرقم بيتحقق من مكان الحبر مش من تقطيع الحرف |
| ٢ | فلتر نصي (ارتفاع/عرض نسبي) | ٦٤٥ (٣٤٪) | — | ١٬١٦٥ | بيقلل الزائد لكن بيخسر ٣٤٣ مستطيل |
| ٣ | دمج بفجوة أفقية ٤–١٠px | ٨٤٢ (٤٤٫٥٪) | ٢٫٧٠ | ٤٬٢١٨ | الصندوق المدموج أكبر من المستطيل |
| ٤ | تقسيم أشد (نسبة ١٫٤–١٫٠) | ١٬٠٠٠ (٥٢٫٨٪) | ٣٫١٨ | ٤٬٨٧٠ | كسب ١٥ مستطيلاً فقط |
| ٥ | تقسيم عند كل قاع حبر عميق | ٨٧٧ (٤٦٫٣٪) | ١٫٦٦ | ٢٬٢٥٥ | نزّل الوحدات لكن قطع الحروف نفسها |
| ٦ | نصف قطر إغلاق ٢ | ١٬٠٤٥ (٥٥٫٢٪) | ٣٫٠٥ | ٤٬٥٨٤ | أحسن رقم، لكن لسه ٣ وحدات لكل حرف |
| ٧ | نصف قطر إغلاق ٣ | ٧٨٧ (٤١٫٦٪) | ٣٫١٧ | ٥٬٠٦٥ | بينهار |
| ٨ | فصل الرسم بالحبر (سماكة + عتمة) | ٩٤٦ (٥٠٫٠٪) | — | ٤٬٩٠٣ | مش بيفصل: وسيط سماكة الخط ٤–٦px على كل الصفحات |
| ٩ | قيد بمناطق التقطيع القديم | — | ٤–٦× | — | الكلمات انهارت لـ٣٣٤ بدل ٣٬١٧١ |
| ١٠ | قاعدة متعلَّمة على بروفايل العمود (leave-one-page-out) | ٩٧٢ (٥١٫٣٪) | **١٫٠٤** | ١٬١٨٩ | نجاح جزئي: وحدة لكل حرف وزيادة أقل ٤×؛ لكن مدى الصفحات ٠٫٥٩–١٫٩٣ |
| ١١ | عتبة من توزيع عرض الفجوات (حبر خام) | — | — | — | ٥ من ٦ صفحات غير قابلة للمعايرة (قمة واحدة)؛ f78r ٠٫٤٢ وحدة/حرف |
| ١٢ | نفسها بعد دمج الشظايا ≤٢px | — | — | — | ٥ من ٦ غير قابلة؛ f78r ١٢ وحدة من ٣٣٧ |
| ١٣ | مخزون الأشكال بمقياس القديم (chamfer ٠٫٠٤) | — | — | — | ٢٨٦ شكلاً مقابل ١٥٩؛ الأشكال الجديدة على صفحة محجوبة ٤٫٧–٥٥٫٣٪ |

## تصنيف الـ٧٨٠ حرفاً التي لم تجد وحدة

| الفئة | العدد | النسبة |
|---|---|---|
| اتدمج مع جاره في وحدة أكبر | ٤٢٩ | ٥٥٪ |
| حبر موجود بلا وحدة مطابقة | ٢٦٣ | ٣٤٪ |
| مستطيل على فراغ (لا حبر داكن) | ٨٨ | ١١٪ |
| حبر فاتح شالته العتبة | ٠ | ٠٪ |

## الحد النهائي

حد الحرف ليس في بنية الحبر التي قيست هنا: الاتصال، الفجوة، السماكة، العتمة، بروفايل العمود. أعلى رقم ثابت ٥٢٫٢٪ (و٥٥٫٢٪ عند إغلاق ٢)، وأقرب عدد وحدات لكل حرف ١٫٠٤ بقاعدة متعلَّمة لكنها غير مستقرة بين الصفحات. الأرقام المنشورة في `results/words/` (٣٥٤٤ كلمة، ٢٢٣٩ مختلفة، ١١٦ عابرة للأقسام، ١٥٩ شكلاً) تبقى المرجع، ولم يُبنَ معجم جديد.

## إعادة التوليد

`bash run_all.sh` يعيد كل الأرقام في `numbers/` من الصور في `data/units/` ومن `prepared/`. ما لا يُعاد: تقرير PDF (يُبنى من HTML عبر كروم)، وقرارات التصنيف اليدوية.

---

# English summary

Every table above measures exact-box agreement between a segmented unit and a hand-drawn glyph box (IoU threshold) over 1,893 boxes in 50 lines on six pages. The old component pipeline scores 3.9%.

A fixed definition (Sauvola ink, 8-connected component, 1px closing, split wide blobs at the ink minimum) reaches 52.2% (55.2% with a 2px closing radius) but produces 3.12 units per glyph: it verifies ink *location*, not glyph *segmentation*.

A learned column-profile boundary model (leave-one-page-out) reaches 51.3% with 1.04 units per glyph and 4x fewer spurious units, but its per-page range (0.59-1.93 units/glyph) is too wide to support a lexicon.

Gap-width distributions, ink-thickness/darkness separation, merge rules, and minimum-based splitting all fail, with numbers in the table. The shape inventory under the old chamfer 0.04 metric gives 286 shapes (vs 159) with 4.7-55.3% novel shapes on a held-out page.

**Conclusion:** the glyph boundary is not recoverable from ink geometry by these methods on this material. The published lexicon (3,544 / 2,239 / 116) remains the reference; no new lexicon was produced.
