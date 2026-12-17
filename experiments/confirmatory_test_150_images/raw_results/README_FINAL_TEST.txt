SR-JAT-MFWOA frozen confirmatory Final Test — BSDS500

This is a confirmatory evaluation, not a tuning run.

Dataset accounting:
- Official BSDS500 Test split: 200 image/ground-truth pairs.
- 50 Test images were present in three earlier frozen-evaluation result archives.
- Those 50 previously exposed images are excluded from this confirmatory analysis.
- The confirmatory set is the remaining 150 Test images, identified in experiment_settings.json.

Frozen design:
- V4: neither weak-boundary nor fragmentation penalty.
- Variant A: weak-boundary penalty only.
- Variant B: fragmentation penalty only.
- V5: both penalties.
- Weak penalty=0.09; fragmentation penalty=0.045.
- Otsu=0.72; edge=0.28; complexity=0.075; class guard=0.035.
- k range=2..8; population=40; iterations=60; 5 runs per image per arm.
- Seed base=20261216. All arms share each image/run seed and initial population.
- The Test ground truth is used only for external evaluation, never by the optimizer.
- No parameters, thresholds, or method choices are tuned using these Test results.

Inference:
- Runs are averaged within image; image is the statistical unit.
- 50,000 image-level paired bootstrap resamples.
- Two-sided paired Wilcoxon tests; Holm correction across 56 tests (8 contrasts x 7 metrics).
- The first 50 previously exposed Test images are not included in any reported confirmatory estimate.

Important metric limitation:
- BoundaryF1_approx is the project's custom distance-tolerant many-to-one metric, not official Berkeley ODS/OIS/AP.
- PRI, Covering and VI are the project's Python implementations; do not describe them as outputs of the official Berkeley evaluation code.

Primary outputs:
- all_runs.csv: all 3,000 run-level results.
- per_image_summary.csv: average of 5 runs within each image and arm.
- method_summary_equal_image_weighted.csv: image-weighted arm summaries.
- factorial_contrasts_50k_wilcoxon_holm.csv: paired contrasts, bootstrap CIs and Holm-adjusted p-values.
- paired_contrasts_by_image.csv: per-image paired differences.
- final_test_audit.csv: completeness, pairing, seed and finite-value checks.
- experiment_settings.json: exact frozen protocol, excluded IDs and included Test IDs.
- final_test_summary.png: descriptive comparison plot.
