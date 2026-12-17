# SR-JAT-MFWOA-BSDS500

**Spatially Regularized Joint Adaptive Moth-Flame–Whale Optimization for Multilevel Image Thresholding**

Research code and reproducibility materials for SR-JAT-MFWOA, a method that jointly searches for the number and locations of grayscale thresholds and augments an intensity-based objective with image-derived spatial penalties.

Repository: https://github.com/pezhman-najafie/SR-JAT-MFWOA-BSDS500

## Research overview

SR-JAT-MFWOA represents threshold count and threshold locations jointly in one optimizer population. Its objective combines normalized between-class variance, an image-gradient edge proxy, a threshold-complexity term, weak-boundary and fragmentation penalties. A 3 × 3 median filter is applied to the ordinal label map as a post-search spatial regularization step.

The method is intended for unsupervised multilevel grayscale thresholding. It is not presented as a universal semantic image-segmentation system.

## Evaluation design

The study contains three separate evaluation components. They must not be pooled or described as one complete BSDS500 Test benchmark.

| Component | Images | Purpose | Runs |
|---|---:|---|---:|
| Earlier exploratory Test subset | 50 Test images | Exploratory comparison, including a conditional matched-count MFWOA reimplementation | Historical exploratory runs |
| Validation ablation | 100 Validation images | Four-arm factorial ablation of the spatial penalties | 2,000 optimizer runs |
| Frozen confirmatory Test subset | 150 previously unexposed Test images | Confirmatory evaluation with the frozen four-arm design | 3,000 optimizer runs |

The official BSDS500 Test split contains 200 images. The 50 Test images examined in earlier exploratory batches were excluded from the confirmatory analysis. Therefore, the confirmatory results cover 150 previously unexposed Test images, not the complete 200-image Test split. The 100-image Validation analysis is development-set evidence and is reported separately.

### Four-arm ablation

The Validation and confirmatory Test studies use the same four configurations:

1. **Joint-search baseline:** neither spatial penalty.
2. **Weak-boundary-only configuration:** weak-boundary penalty enabled.
3. **Fragmentation-only configuration:** fragmentation penalty enabled.
4. **Combined spatial-penalty configuration:** both penalties enabled.

The frozen penalty coefficients are 0.09 for the weak-boundary term and 0.045 for the fragmentation term. Each image/configuration uses five paired stochastic runs, a population of 40 agents and 60 iterations. Within each image/run block, the arms share the same random seed and initial population. Ground-truth annotations are used only for external evaluation, never in the optimization objective.

The Validation study contains 100 × 4 × 5 = 2,000 optimizer runs. The confirmatory Test study contains 150 × 4 × 5 = 3,000 optimizer runs.

## Statistical analysis

The image is the unit of inference. Five stochastic runs are averaged within each image before paired contrasts are formed. Each four-arm analysis uses 50,000 paired image-level bootstrap resamples, two-sided paired Wilcoxon signed-rank tests, and Holm correction across 56 prespecified tests (eight contrasts across seven metrics).

The audit records check image/method/run completeness, duplicate records, paired seeds, shared initial-population hashes and finite numeric outputs. The published protocol files and audit reports should be consulted before attempting replication.

## Main findings and interpretation

On the 150-image confirmatory Test subset, the combined spatial-penalty configuration, compared with the joint-search baseline, showed:

- Approximate boundary F1 difference: +0.0130.
- Reference-to-prediction region covering difference: +0.0193.
- Variation of information difference: −0.2419.

The three corresponding paired Wilcoxon comparisons remained significant after Holm correction. These gains were accompanied by lower PSNR and SSIM and approximately 5.33 times the search-only runtime of the joint-search baseline. The evidence therefore supports a qualified trade-off in the measured region-oriented criteria, not uniform improvement across all metrics.

## Metrics and important limitations

The study reports approximate boundary F1, pairwise Rand index, directional reference-to-prediction region covering, variation of information (VI), peak signal-to-noise ratio (PSNR), structural similarity index measure (SSIM), selected threshold count and search runtime.

- `BoundaryF1_approx` is a custom distance-tolerant many-to-one boundary matcher. It is **not** the official Berkeley one-to-one boundary evaluation and must not be described as ODS, OIS or AP.
- Pairwise Rand is unadjusted.
- Region covering is directional (reference-to-prediction).
- PRI, covering and VI are project-side implementations, not certified outputs of the official Berkeley evaluation code.
- PSNR and SSIM quantify grayscale reconstruction and should not be treated as direct measures of human region agreement.
- The confirmatory Test subset is partial and nonrandom; it is not the complete 200-image Test benchmark.
- The MFWOA comparison is an independent Otsu-based reimplementation with its threshold count supplied by SR-JAT-MFWOA. It is a conditional matched-count comparison, not an end-to-end comparison of two independently adaptive methods.
- The spatial penalties increase computation and are associated with lower PSNR/SSIM in the reported comparison.

For official Berkeley boundary claims, exported boundary maps must be rescored with the canonical Berkeley one-to-one matching routines and the software version, matching settings and operating point must be documented. Such results must be reported separately from `BoundaryF1_approx`.

## Dataset

The experiments use the Berkeley Segmentation Dataset and Benchmark (BSDS500) and its existing human annotations. The dataset is not redistributed in this repository. Obtain it from the official dataset source and comply with its terms:

- BSDS500: https://www2.eecs.berkeley.edu/Research/Projects/CS/vision/grouping/segbench/

No new human participants were recruited and no new human data were collected. Human annotations are reserved for external evaluation.

## Reproducibility materials

The project is being organized so that the following can be inspected independently:

- Frozen experiment protocols and settings.
- Run-level and image-level CSV records.
- Prespecified paired contrasts, bootstrap intervals and Holm-adjusted tests.
- Included and excluded image-identifier manifests.
- Audit reports and execution logs.
- Python implementation and Jupyter notebooks.
- Summary tables, figures and supplementary reports.

The exploratory, Validation-ablation and confirmatory Test materials are distinct. Use the protocol and manifest belonging to the relevant component; do not combine result files across components unless a stated analysis explicitly requires it.

## Software requirements

The experiments use Python and common scientific-computing packages, including NumPy, pandas, SciPy, Matplotlib, Pillow and scikit-image. Exact environment and protocol details should be taken from the requirements and experiment-settings files accompanying each experiment package.

A typical environment can be prepared with:

```bash
pip install numpy pandas scipy matplotlib pillow scikit-image
```

The original notebook was designed for a Kaggle Notebook environment with BSDS500 attached as an input. For local execution, configure the dataset root according to the notebook's instructions.

## Citation

If you use this code or the experimental materials, please cite the repository:

```text
Najafi, P., Salehnia, T., Fathi, A., & Shiravand, S.
SR-JAT-MFWOA-BSDS500: Spatially Regularized Joint Adaptive
Moth-Flame–Whale Optimization for Multilevel Image Thresholding.
GitHub repository.
https://github.com/pezhman-najafie/SR-JAT-MFWOA-BSDS500
```

A machine-readable citation file is provided as `CITATION.cff`.

## License

This project is distributed under the MIT License. See [LICENSE](LICENSE) for details.
