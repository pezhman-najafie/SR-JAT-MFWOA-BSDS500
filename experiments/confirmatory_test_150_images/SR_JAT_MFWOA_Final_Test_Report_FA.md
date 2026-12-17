# گزارش اجرای Final Test مستقل SR-JAT-MFWOA

## ۱. دامنه آزمون و سلامت مجموعه Test

فایل رسمی BSDS500 شامل **۲۰۰ جفت تصویر/Ground Truth در بخش Test** بود. بررسی آرشیوهای ارزیابی قبلی نشان داد که **۵۰ شناسه تصویر** قبلاً در ارزیابی Frozen Test استفاده شده‌اند. برای جلوگیری از استفاده مجدد از نمونه‌های دیده‌شده، این ۵۰ تصویر از تحلیل تأییدی جدید حذف شدند. بنابراین نتایج حاضر فقط مربوط به **۱۵۰ تصویر باقی‌مانده و قبلاً استفاده‌نشده** است؛ نباید آن را ارزیابی مستقل روی تمام ۲۰۰ تصویر نامید.

- تعداد تصاویر Test در دیتاست: ۲۰۰
- تصاویر قبلاً استفاده‌شده و کنارگذاشته‌شده: ۵۰
- تصاویر تازه در آزمون تأییدی: ۱۵۰
- تعداد نسخه‌ها: ۴
- اجرا برای هر تصویر و هر نسخه: ۵
- کل اجرای الگوریتم: **۳٬۰۰۰**
- ارزیابی تابع هدف: **۷٬۳۲۰٬۰۰۰**
- هر تصویر واحد آماری مستقل است؛ پنج اجرای تصادفی درون هر تصویر و نسخه ابتدا میانگین‌گیری شده‌اند.

## ۲. پروتکل منجمدشده

| پارامتر | مقدار |
|---|---:|
| Weak-boundary penalty | 0.09 |
| Fragmentation penalty | 0.045 |
| Otsu weight | 0.72 |
| Edge weight | 0.28 |
| Complexity weight | 0.075 |
| Class-guard weight | 0.035 |
| تعداد آستانه‌ها (k) | 2 تا 8 |
| Population | 40 |
| Iterations | 60 |
| Runs per image × arm | 5 |
| Seed base | 20261216 |

چهار بازوی آزمایش:

| نسخه | Weak-boundary | Fragmentation |
|---|---|---|
| V4 | خاموش | خاموش |
| A | روشن | خاموش |
| B | خاموش | روشن |
| V5 | روشن | روشن |

در هر تصویر و Seed، مقدار Seed و جمعیت اولیه بین چهار بازو یکسان نگه داشته شد. Ground Truth فقط برای ارزیابی خارجی استفاده شد و به تابع هدف یا بهینه‌ساز داده نشد. هیچ وزن، آستانه یا پارامتری با مشاهده نتایج Test تنظیم نشد.

## ۳. روش تحلیل آماری

- پنج اجرای تصادفی هر تصویر در هر بازو میانگین‌گیری شد.
- واحد بازنمونه‌گیری Bootstrap، تصویر بود، نه اجرای تصادفی.
- ۵۰٬۰۰۰ بازنمونه‌گیری paired image-level Bootstrap برای فاصله اطمینان ۹۵٪ انجام شد.
- آزمون Wilcoxon زوجی، دوطرفه، روی اختلاف‌های تصویرمحور اجرا شد.
- اصلاح Holm روی خانواده از پیش تعیین‌شده ۵۶ آزمون (۸ کنتراست × ۷ معیار) اعمال شد.

## ۴. عملکرد چهار نسخه

مقادیر زیر میانگین تصویرمحور هستند؛ برای هر تصویر ابتدا پنج اجرای تصادفی میانگین‌گیری شده است.

| معیار | V4 | A: Weak only | B: Fragment only | V5: Both |
|---|---:|---:|---:|---:|
| Boundary F1 (approx.) ↑ | 0.3863 | 0.3898 | 0.3965 | **0.3993** |
| PRI ↑ | 0.7628 | 0.7613 | 0.7603 | 0.7573 |
| Covering ↑ | 0.3699 | 0.3781 | 0.3834 | **0.3892** |
| VI ↓ | 3.9656 | 3.8824 | 3.7905 | **3.7238** |
| PSNR ↑ | 25.245 | 25.076 | 24.875 | 24.684 |
| SSIM ↑ | 0.7248 | 0.7195 | 0.7113 | 0.7056 |

## ۵. مقایسه تأییدی V5 با V4

| معیار | اختلاف میانگین V5 − V4 | Bootstrap 95% CI | Holm-adjusted p |
|---|---:|---:|---:|
| Boundary F1 (approx.) | +0.0130 | [0.0097, 0.0167] | 2.78e-13 |
| Covering | +0.0193 | [0.0137, 0.0252] | 1.01e-10 |
| VI | -0.2419 | [-0.2778, -0.2069] | 4.81e-21 |
| PRI | -0.0055 | [-0.0107, -0.0009] | 1.000 |
| PSNR (dB) | -0.5612 | [-0.6409, -0.4846] | 3.19e-22 |
| SSIM | -0.0192 | [-0.0220, -0.0166] | 8.00e-23 |

**تفسیر:** در این بخش Test، V5 نسبت به V4 در Boundary F1 تقریبی و Covering بهبود معنادار دارد و VI را به‌طور معنادار کاهش می‌دهد. برای PRI، آزمون Wilcoxon پس از اصلاح Holm معنادار نیست؛ بنابراین نباید بهبود یا افت قطعی PRI ادعا شود. هرچند فاصله Bootstrap میانگین PRI اندکی زیر صفر است، میانه اختلاف تقریباً صفر است و آزمون زوجی اصلاح‌شده از اثر قابل‌اتکا پشتیبانی نمی‌کند.

در مقابل، PSNR و SSIM در V5 به‌طور معنادار پایین‌ترند. بنابراین بهبود معیارهای قطعه‌بندی با هزینه‌ای در وفاداری بازسازی شدت روشنایی همراه است.

## ۶. سهم مستقل دو مؤلفه

اثر اصلی در طرح فاکتوریل، میانگین اثر هر مؤلفه در دو سطح مؤلفه دیگر است.

| اثر اصلی | Boundary F1 | Covering | بهبود VI |
|---|---:|---:|---:|
| Weak-boundary | +0.0032 | +0.0070 | +0.0750 |
| Fragmentation | +0.0098 | +0.0123 | +0.1669 |

هر شش اثر اصلی در سه معیار اصلی قطعه‌بندی پس از اصلاح Holm معنادارند. اثر Fragmentation در هر سه معیار بزرگ‌تر از اثر Weak-boundary است.

تعامل Weak-boundary × Fragmentation در سه معیار اصلی معنادار نیست. بنابراین شواهدی برای هم‌افزایی آماری فراتر از اثرهای مستقل دو مؤلفه وجود ندارد. ادعای مناسب این است که هر دو مؤلفه اثر مستقل دارند و Fragmentation سهم بزرگ‌تری دارد؛ نه اینکه دو مؤلفه الزاماً هم‌افزایی دارند.

نکته جزئی: در Boundary F1، مقایسه V5 با Variant B (یعنی افزودن Weak-boundary در حضور Fragmentation) پس از Holm معنادار نیست؛ با این حال اثر اصلی Weak-boundary در تحلیل فاکتوریل معنادار است. این تفاوت باید در تفسیر دقیق حفظ شود.

## ۷. هزینه محاسباتی

| نسخه | میانگین زمان جست‌وجو (ثانیه) |
|---|---:|
| V4 | 0.764 |
| A: Weak only | 4.093 |
| B: Fragment only | 4.116 |
| V5 | 4.078 |

زمان جست‌وجوی V5 حدود **5.33 برابر V4** است. این اعداد مربوط به پیاده‌سازی فعلی هستند؛ تابع Proxy مشترک هر دو جریمه را محاسبه می‌کند، بنابراین نباید زمان‌ها را هزینه مستقل و بهینه‌شده هر مؤلفه تعبیر کرد.

## ۸. نتیجه علمی و توصیه برای مقاله

این آزمون تأییدی روی ۱۵۰ تصویر قبلاً استفاده‌نشده، از نتیجه اصلی در سه معیار قطعه‌بندی پشتیبانی می‌کند: V5 نسبت به V4 Boundary F1 تقریبی و Covering بالاتری دارد و VI کمتری تولید می‌کند. هر دو جریمه اثر اصلی مستقل و معنادار دارند و Fragmentation اثر بزرگ‌تری نشان می‌دهد. با این حال، PRI بهبود معناداری نشان نمی‌دهد و PSNR/SSIM کاهش معنادار دارند. بنابراین ادعای مقاله باید به «بهبود در معیارهای مشخص قطعه‌بندی با trade-off در کیفیت بازسازی و هزینه محاسباتی» محدود شود.

**محدودیت مهم معیار:** `BoundaryF1_approx` معیار سفارشی فاصله‌پذیر پروژه است و معادل ODS/OIS/AP رسمی Berkeley نیست. PRI، Covering و VI نیز پیاده‌سازی‌های پروژه هستند؛ در مقاله نباید آن‌ها را خروجی رسمی کد ارزیابی Berkeley معرفی کرد.

## ۹. متن پیشنهادی برای بخش Results مقاله (English)

To assess generalization without reusing previously inspected test cases, we conducted a frozen confirmatory evaluation on 150 previously unexposed images from the BSDS500 Test split; the 50 images included in earlier frozen-evaluation batches were excluded. The four configurations (V4, weak-boundary only, fragmentation only, and the combined V5 model) were evaluated using the validation-frozen coefficients, a population size of 40, 60 iterations, and five paired random seeds per image and configuration. Ground-truth annotations were used exclusively for external evaluation and were not accessed by the optimizer. The five stochastic runs were averaged within each image, which served as the statistical unit. We estimated 95% confidence intervals using 50,000 paired image-level bootstrap resamples and applied Holm correction to 56 pre-specified two-sided paired Wilcoxon tests.

On the previously unexposed Test subset, V5 improved the approximate boundary F1 score over V4 by 0.0130 (95% bootstrap CI: [0.0097, 0.0167], Holm-adjusted p = 2.78 × 10⁻¹³) and region covering by 0.0193 (95% CI: [0.0137, 0.0252], p = 1.01 × 10⁻¹⁰), while reducing variation of information by 0.2419 (95% CI for V5 − V4: [−0.2778, −0.2069], p = 4.81 × 10⁻²¹). The paired Wilcoxon test did not indicate a significant difference in PRI after Holm correction. These segmentation gains were accompanied by reductions in PSNR (−0.5612 dB, p = 3.19 × 10⁻²²) and SSIM (−0.0192, p = 8.00 × 10⁻²³). Factorial contrasts showed significant main effects of both penalties on approximate boundary F1, covering, and VI, with a larger contribution from the fragmentation penalty. No significant interaction was detected for these three segmentation metrics. Accordingly, the results support independent contributions from both penalties, but do not establish a synergistic interaction.

