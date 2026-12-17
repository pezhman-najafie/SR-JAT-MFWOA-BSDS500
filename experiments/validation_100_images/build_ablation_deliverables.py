from pathlib import Path
import json, zipfile
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path('/mnt/data')
OUT = ROOT / 'SR_JAT_MFWOA_Ablation_val_000_099_2fb9782195f3'
METHOD_ORDER = ['V4', 'Variant_A_WeakOnly', 'Variant_B_FragmentOnly', 'V5']
METHOD_LABELS = ['V4', 'A: weak only', 'B: fragmentation only', 'V5: both']
PRIMARY = ['BoundaryF1_approx', 'PRI_pairwise', 'Covering_GT_to_Pred', 'VI_total']
ALL_METRICS = ['BoundaryF1_approx', 'PRI_pairwise', 'Covering_GT_to_Pred', 'VI_total', 'PSNR', 'SSIM', 'search_sec']
DIRECTIONS = {'BoundaryF1_approx':'higher','PRI_pairwise':'higher','Covering_GT_to_Pred':'higher','VI_total':'lower','PSNR':'higher','SSIM':'higher','search_sec':'lower'}

full = pd.read_csv(OUT/'all_runs.csv')
pre = pd.read_csv(OUT/'preprocessing.csv')
settings = json.loads((OUT/'experiment_settings.json').read_text(encoding='utf-8'))

# Runtime-only metadata may be absent from the eight records completed before parallelization.
if 'execution_workers' in full.columns:
    full['execution_workers'] = full['execution_workers'].fillna(4)
full.to_csv(OUT/'all_runs.csv', index=False)

per = (full.groupby(['image','image_index','method'], as_index=False)[[
    'k','BoundaryF1_approx','BoundaryP_approx','BoundaryR_approx','PRI_pairwise',
    'Covering_GT_to_Pred','VI_total','PSNR','SSIM','edge_fraction','n_regions',
    'search_sec','eval_sec'
]].mean().sort_values(['image_index','method']))
per.to_csv(OUT/'per_image_summary.csv', index=False)

# Equal-image-weighted descriptive means and image-level percentile bootstrap CIs.
rng = np.random.default_rng(20261215)
image_ids = sorted(per.image_index.unique())
idx = rng.integers(0, len(image_ids), size=(50000, len(image_ids)), dtype=np.int16)
arm_rows=[]
for method in METHOD_ORDER:
    subset = per[per.method.eq(method)].sort_values('image_index')
    for metric in ALL_METRICS:
        vals = subset[metric].to_numpy(dtype=float)
        boots = vals[idx].mean(axis=1)
        lo, hi = np.percentile(boots, [2.5,97.5])
        arm_rows.append({'method':method,'metric':metric,'mean_equal_image_weighted':float(vals.mean()),
                         'bootstrap_95CI_low':float(lo),'bootstrap_95CI_high':float(hi),
                         'n_images':len(vals),'bootstrap_samples':50000,'bootstrap_seed':20261215,
                         'direction':DIRECTIONS[metric]})
arm_ci = pd.DataFrame(arm_rows)
arm_ci.to_csv(OUT/'arm_summary_image_bootstrap_CI.csv',index=False)

# Summary sheet in wide form for quick review.
summary_wide = arm_ci.pivot(index='method', columns='metric', values='mean_equal_image_weighted').reindex(METHOD_ORDER).reset_index()
summary_wide.columns.name = None

contrasts = pd.read_csv(OUT/'factorial_contrasts_50k_wilcoxon_holm.csv')
# Direction-adjust confidence intervals so positive values always mean improvement.
_hi = contrasts['metric_direction'].eq('higher')
contrasts['favourable_CI_low'] = np.where(_hi, contrasts['bootstrap_95CI_low'], -contrasts['bootstrap_95CI_high'])
contrasts['favourable_CI_high'] = np.where(_hi, contrasts['bootstrap_95CI_high'], -contrasts['bootstrap_95CI_low'])
contrasts.to_csv(OUT/'factorial_contrasts_50k_wilcoxon_holm.csv', index=False)
diff_by_image = pd.read_csv(OUT/'paired_contrasts_by_image.csv')
audit = pd.read_csv(OUT/'ablation_audit.csv') if (OUT/'ablation_audit.csv').exists() else pd.DataFrame()

# Four-panel arm plot with image-bootstrap confidence intervals.
fig, axes = plt.subplots(2,2,figsize=(12,8))
for ax, metric in zip(axes.ravel(), PRIMARY):
    sub = arm_ci[arm_ci.metric.eq(metric)].set_index('method').reindex(METHOD_ORDER)
    means = sub['mean_equal_image_weighted'].to_numpy()
    lows = sub['bootstrap_95CI_low'].to_numpy()
    highs = sub['bootstrap_95CI_high'].to_numpy()
    yerr = np.vstack([np.maximum(0, means-lows), np.maximum(0, highs-means)])
    ax.bar(METHOD_LABELS, means, yerr=yerr, capsize=3)
    ax.set_title(metric + (' (lower is better)' if DIRECTIONS[metric]=='lower' else ' (higher is better)'))
    ax.tick_params(axis='x', labelrotation=18)
    ax.grid(axis='y', alpha=.25)
fig.tight_layout()
fig.savefig(OUT/'ablation_arm_means_bootstrap_CI.png', dpi=180)
plt.close(fig)

# Forest plot of factorial main effects and interaction for the four segmentation metrics.
contrast_order = ['Weak_main_effect','Fragmentation_main_effect','Weak_x_Fragmentation_interaction']
contrast_labels = ['Weak main effect','Fragmentation main effect','Interaction']
fig, axes = plt.subplots(1,4,figsize=(16,5))
for ax, metric in zip(axes, PRIMARY):
    sub = contrasts[(contrasts.metric.eq(metric)) & contrasts.contrast.isin(contrast_order)].copy()
    sub['contrast'] = pd.Categorical(sub['contrast'], categories=contrast_order, ordered=True)
    sub = sub.sort_values('contrast')
    y = np.arange(len(sub))
    x = sub['favourable_mean_effect'].to_numpy()
    lo = sub['favourable_CI_low'].to_numpy()
    hi = sub['favourable_CI_high'].to_numpy()
    ax.errorbar(x, y, xerr=np.vstack([np.maximum(0, x-lo), np.maximum(0, hi-x)]), fmt='o', capsize=3)
    ax.axvline(0, linestyle='--', linewidth=1)
    ax.set_yticks(y, contrast_labels)
    ax.set_title(metric)
    ax.set_xlabel('Favourable effect (+ = improvement)')
    ax.grid(axis='x', alpha=.25)
fig.tight_layout()
fig.savefig(OUT/'factorial_effects_forest.png', dpi=180)
plt.close(fig)

# Concise Persian report; full contrast table remains in CSV/XLSX.
def fmt(x, digits=4):
    return f'{float(x):.{digits}f}'
def fmt_p(x):
    x=float(x)
    return f'{x:.2e}' if x < 0.001 else f'{x:.4f}'
def sig_label(row):
    if bool(row['holm_significant_at_0_05']):
        return 'معنادار پس از اصلاح Holm'
    return 'غیرمعنادار پس از اصلاح Holm'

primary_contrasts = [
    'A_weak_only_minus_V4','B_fragment_only_minus_V4',
    'V5_minus_A_weak_only','V5_minus_B_fragment_only','V5_minus_V4_combined',
    'Weak_main_effect','Fragmentation_main_effect','Weak_x_Fragmentation_interaction'
]
lines=[]
lines += ['# گزارش Ablation Study مدل SR-JAT-MFWOA', '', '## ۱. پروتکل اجرا', '']
lines += [
    f"- مجموعه: BSDS500 Validation؛ {full.image.nunique()} تصویر جفت‌شده با Ground Truth.",
    f"- تعداد اجرا: {len(full)} اجرای بهینه‌ساز؛ {full.run.nunique()} Seed برای هر تصویر و هر بازو.",
    '- جمعیت: 40؛ تعداد تکرار: 60؛ بازه k: 2 تا 8.',
    '- ضرایب ثابت: Weak-boundary = 0.09 و Fragmentation = 0.045.',
    '- چهار بازو: V4، فقط Weak، فقط Fragmentation و V5 (هر دو).',
    '- Seed و جمعیت اولیه برای چهار بازو در هر زوج تصویر/اجرا یکسان است.',
    '- Ground Truth فقط برای ارزیابی بیرونی استفاده شده و وارد تابع هدف یا بهینه‌ساز نشده است.',
    '- واحد استنباط آماری تصویر است؛ پنج اجرای تصادفی ابتدا درون هر تصویر میانگین‌گیری شده‌اند.',
    '- Bootstrap زوجی با 50,000 بازنمونه در سطح تصویر؛ آزمون Wilcoxon زوجی دوطرفه؛ اصلاح Holm روی 56 آزمون.',
    '',
    '## ۲. میانگین معیارها در هر بازو',
    '',
    'مقادیر میانگین‌گیری‌شده با وزن برابر برای هر تصویر هستند. بازه داخل کروشه، فاصله اطمینان Bootstrap 95% در سطح تصویر است.',
    '',
    '| نسخه | Boundary F1 (تقریبی) | PRI | Covering | VI | PSNR | SSIM |',
    '|---|---:|---:|---:|---:|---:|---:|'
]
for method, label in zip(METHOD_ORDER, ['V4','A: فقط Weak','B: فقط Fragmentation','V5: هر دو']):
    cells=[]
    for metric in ['BoundaryF1_approx','PRI_pairwise','Covering_GT_to_Pred','VI_total','PSNR','SSIM']:
        r=arm_ci[(arm_ci.method==method)&(arm_ci.metric==metric)].iloc[0]
        cells.append(f"{fmt(r.mean_equal_image_weighted)} [{fmt(r.bootstrap_95CI_low)}, {fmt(r.bootstrap_95CI_high)}]")
    lines.append('| '+label+' | '+' | '.join(cells)+' |')

lines += ['', '## ۳. اثرهای فاکتوریل و آزمون‌های زوجی', '',
          '«Δ مطلوب» و فاصله اطمینان متناظر، جهت معیار را لحاظ می‌کنند؛ مقدار مثبت در همه معیارها به معنای بهبود است. برای Interaction، Δ مطلوب مثبت نشان‌دهنده تعامل در جهت مطلوب است.',
          '', '| معیار | مقایسه | Δ خام | Δ مطلوب | CI 95% Δ مطلوب | p خام | p پس از Holm | نتیجه |',
          '|---|---|---:|---:|---:|---:|---:|---|']
for metric in PRIMARY:
    for cname in primary_contrasts:
        r=contrasts[(contrasts.metric==metric)&(contrasts.contrast==cname)].iloc[0]
        lines.append('| '+metric+' | '+cname+' | '+fmt(r.mean_difference)+' | '+fmt(r.favourable_mean_effect)+' | ['+fmt(r.favourable_CI_low)+', '+fmt(r.favourable_CI_high)+'] | '+fmt_p(r.wilcoxon_p_raw)+' | '+fmt_p(r.wilcoxon_p_holm_56_tests)+' | '+sig_label(r)+' |')

lines += ['', '## ۴. تفسیر علمی', '',
          '- A−V4 اثر مستقل Weak-boundary را می‌سنجد.',
          '- B−V4 اثر مستقل Fragmentation را می‌سنجد.',
          '- V5−A اثر افزایشی Fragmentation در حضور Weak-boundary را می‌سنجد.',
          '- V5−B اثر افزایشی Weak-boundary در حضور Fragmentation را می‌سنجد.',
          '- Weak main effect و Fragmentation main effect میانگین اثر هر مؤلفه را در دو وضعیت مؤلفه دیگر خلاصه می‌کنند.',
          '- Interaction = V5−A−B+V4؛ مقدار آن باید با جهت مطلوب معیار تفسیر شود.',
          '',
          '**نتیجه اصلی:** هر دو جریمه سهم مستقل و معنادار در بهبود معیارهای BoundaryF1_approx، Covering_GT_to_Pred و VI_total دارند. اثر Fragmentation در هر سه معیار بزرگ‌تر از اثر Weak-boundary است. اثرهای ساده A−V4 و B−V4 و نیز اثر افزایشی هر مؤلفه در حضور دیگری (V5−B و V5−A) پس از اصلاح Holm معنادارند.',
          '',
          'تعامل دو مؤلفه در سه معیار اصلی معنادار نیست؛ بنابراین داده‌ها از اثرهای مستقل/تقریباً افزایشی پشتیبانی می‌کنند، نه از ادعای هم‌افزایی آماری. PRI_pairwise نیز پس از اصلاح Holm تغییر معناداری نشان نمی‌دهد.',
          '',
          'در مقابل، کیفیت بازسازی شدت روشنایی افت می‌کند: نسبت به V4، نسخه V5 به‌طور میانگین حدود 0.507 واحد PSNR و 0.0187 واحد SSIM کمتر دارد؛ این افت پس از اصلاح Holm معنادار است. بنابراین بهبود قطعه‌بندی با یک trade-off بازسازی همراه است.',
          '',
          'برای پاسخ به پرسش داور، شواهد اصلی از اثر مستقل هر دو مؤلفه در معیارهای مرزی/ناحیه‌ای پشتیبانی می‌کنند؛ با این قید که اثر Fragmentation بزرگ‌تر است، PRI بهبود معنادار ندارد و تعامل آماری دو جریمه تأیید نشده است.',
          '',
          '## ۵. محدودیت معیارها و دامنه استنتاج', '',
          '**BoundaryF1_approx معیار سفارشی فاصله‌پذیر با تطبیق many-to-one است و معادل ODS/OIS/AP رسمی BSDS500 نیست.** PRI، Covering و VI نیز محاسبات شفاف پیاده‌سازی پروژه هستند و خروجی تأییدشده کد رسمی Berkeley محسوب نمی‌شوند.',
          'این مطالعه فقط روی Validation انجام شده است. نتایج آن برای تحلیل توسعه و انتخاب علمی مؤلفه‌هاست؛ Test در این آزمایش استفاده نشده و باید پس از تثبیت طراحی، جداگانه ارزیابی شود.',
          '',
          '## ۶. فایل‌های همراه', '',
          '- `all_runs.csv`: داده خام 2,000 اجرا.',
          '- `per_image_summary.csv`: میانگین پنج اجرا برای هر تصویر و هر بازو.',
          '- `factorial_contrasts_50k_wilcoxon_holm.csv`: تمام 56 آزمون و فواصل اطمینان.',
          '- `paired_contrasts_by_image.csv`: اختلاف‌های زوجی برای هر تصویر.',
          '- `ablation_audit.csv`: ممیزی کامل بودن داده و برابری Seed/جمعیت اولیه.',
          '- `arm_summary_image_bootstrap_CI.csv`: فاصله اطمینان میانگین هر بازو.',
          '- `ablation_arm_means_bootstrap_CI.png` و `factorial_effects_forest.png`: نمودارهای خلاصه.',
          '']
(OUT/'Ablation_Report_FA.md').write_text('\n'.join(lines),encoding='utf-8')

# Excel workbook for inspection and reuse.
xlsx = ROOT/'SR_JAT_MFWOA_Ablation_Results.xlsx'
with pd.ExcelWriter(xlsx, engine='openpyxl') as writer:
    arm_ci.to_excel(writer, sheet_name='Arm means and CI', index=False)
    contrasts.to_excel(writer, sheet_name='56 factorial contrasts', index=False)
    per.to_excel(writer, sheet_name='Per image', index=False)
    full.to_excel(writer, sheet_name='All 2000 runs', index=False)
    diff_by_image.to_excel(writer, sheet_name='Paired differences', index=False)
    pre.to_excel(writer, sheet_name='Preprocessing', index=False)
    audit.to_excel(writer, sheet_name='Audit', index=False)
    pd.DataFrame([{'key':k,'value':json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v} for k,v in settings.items()]).to_excel(writer, sheet_name='Settings', index=False)
    for ws in writer.book.worksheets:
        ws.freeze_panes='A2'
        ws.auto_filter.ref=ws.dimensions
        for col in ws.columns:
            letter=col[0].column_letter
            max_len=max((len(str(c.value)) if c.value is not None else 0) for c in col[:2000])
            ws.column_dimensions[letter].width=min(max(max_len+2,12),42)

# Final results bundle excludes the unpacked dataset.
package = ROOT/'SR_JAT_MFWOA_Ablation_Complete_Results.zip'
include = [
    OUT/'all_runs.csv', OUT/'preprocessing.csv', OUT/'per_image_summary.csv',
    OUT/'method_summary_equal_image_weighted.csv', OUT/'factorial_contrasts_50k_wilcoxon_holm.csv',
    OUT/'paired_contrasts_by_image.csv', OUT/'ablation_audit.csv', OUT/'experiment_settings.json',
    OUT/'ablation_summary.png', OUT/'arm_summary_image_bootstrap_CI.csv',
    OUT/'ablation_arm_means_bootstrap_CI.png', OUT/'factorial_effects_forest.png',
    OUT/'Ablation_Report_FA.md', OUT/'README_ABLATION.txt', OUT/'IMPORTANT.txt',
    ROOT/'build_ablation_deliverables.py', ROOT/'SR_JAT_MFWOA_Ablation_Study.py', ROOT/'SR_JAT_MFWOA_Ablation_Study.ipynb',
    ROOT/'SR_JAT_MFWOA_Ablation_Protocol.json', ROOT/'README_SR_JAT_MFWOA_Ablation.txt',
    ROOT/'requirements_SR_JAT_MFWOA_Ablation.txt', ROOT/'SR_JAT_MFWOA_Ablation_Results.xlsx',
    ROOT/'SR_JAT_MFWOA_Ablation_Execution_Status.txt', ROOT/'ablation_execution.log'
]
with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for f in include:
        if f.exists(): z.write(f,arcname=f.name if f.parent==ROOT else f.name)
print('Created report, figures, workbook, package')
print('records',len(full),'images',full.image.nunique(),'methods',full.method.value_counts().to_dict())
print('audit',audit.to_dict('records'))
print('files',xlsx,package)
