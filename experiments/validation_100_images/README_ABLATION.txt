SR-JAT-MFWOA factorial Ablation Study — BSDS500 validation split

Design:
- V4: neither weak-boundary nor fragmentation penalty.
- Variant A: weak-boundary penalty only.
- Variant B: fragmentation penalty only.
- V5: both penalties.
- Original penalty coefficients are frozen: weak=0.09, fragmentation=0.045.
- All arms share the same per-image/per-run seed and initial population.
- Evaluator caches are cleared before each arm; execution order is balanced by a deterministic rotation for runtime fairness.
- Full protocol: all 100 validation images, 5 runs/image/arm, population=40,
  iterations=60. The Test split is never read.
- Ground truth is used only in evaluation, never in the optimization objective.

Primary outputs:
- all_runs.csv: complete run-level results and penalty diagnostics.
- method_summary_equal_image_weighted.csv: primary descriptive summary.
- per_image_summary.csv: average of stochastic runs within each image and arm.
- factorial_contrasts_50k_wilcoxon_holm.csv: 50,000 paired image-level bootstrap
  intervals, paired Wilcoxon p-values, and Holm correction across 56 tests
  (8 contrasts x 7 metrics).
- paired_contrasts_by_image.csv: per-image contrast values.
- ablation_audit.csv: pairing, completeness and reproducibility checks.
- experiment_settings.json: exact protocol and configuration hash.
- ablation_summary.png: descriptive figure.
- preprocessing.csv: per-image preprocessing timing and annotation counts.

Pre-specified contrasts:
1. A - V4: weak-boundary penalty alone.
2. B - V4: fragmentation penalty alone.
3. V5 - A: incremental fragmentation penalty when weak penalty is active.
4. V5 - B: incremental weak-boundary penalty when fragmentation penalty is active.
5. V5 - V4: combined effect.
6. Weak main effect = ((A - V4) + (V5 - B)) / 2.
7. Fragmentation main effect = ((B - V4) + (V5 - A)) / 2.
8. Interaction = V5 - A - B + V4.

Inference:
- Resampling unit is the image, not the stochastic run.
- Runs are averaged within image before paired inference.
- Percentile bootstrap intervals are not multiplicity-adjusted.
- Holm correction is applied to the family of 56 two-sided paired Wilcoxon tests.
- Interaction sign must be interpreted relative to metric direction.

Limitations:
- BoundaryF1_approx is the existing custom distance-tolerant many-to-one metric,
  not official Berkeley ODS/OIS/AP.
- PRI, Covering and VI are the project's transparent Python calculations, not
  certified Berkeley benchmark outputs.
- The study is a validation/development analysis. Freeze all design choices
  after this study and run the held-out Test set only once.
- Quick mode is a smoke test only and is not suitable for scientific reporting.
