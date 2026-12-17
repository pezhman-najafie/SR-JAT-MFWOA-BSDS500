SR-JAT-MFWOA factorial Ablation Study

Four frozen arms:
- V4: neither new penalty
- Variant A: weak-boundary penalty only
- Variant B: fragmentation penalty only
- V5: both penalties

Full validation protocol:
- BSDS500 validation split: all 100 matched image/ground-truth pairs
- 5 paired random seeds per image and arm
- population 40; iterations 60
- weak-boundary weight 0.09; fragmentation weight 0.045
- common seeds and identical initial populations across all four arms
- no ground-truth access in the optimizer; annotations used only for evaluation
- Test split is not used in this experiment

Inference:
- average the five stochastic runs within each image first
- 50,000 paired bootstrap resamples over images
- paired two-sided Wilcoxon tests
- Holm correction across 56 pre-specified tests (8 contrasts x 7 metrics)

Execution:
- Python script supports checkpoints and resume.
- Four objective arms are executed in parallel where supported; this changes execution scheduling only.
- Evaluator caches are cleared before each arm; arm order is balanced deterministically.

Run:
  pip install -r requirements_SR_JAT_MFWOA_Ablation.txt
  python SR_JAT_MFWOA_Ablation_Study.py

Dataset layout expected (archive extraction is also supported):
  images/val/*.jpg
  ground_truth/val/*.mat   (groundTruth/val/*.mat is also accepted)

Important metric limitation:
BoundaryF1_approx is the project's custom distance-tolerant many-to-one metric, not official BSDS500 ODS/OIS/AP. PRI, Covering and VI are transparent project-side calculations, not certified Berkeley benchmark output.
