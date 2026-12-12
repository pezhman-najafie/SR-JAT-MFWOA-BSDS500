# SR-JAT-MFWOA-BSDS500
Code and reproducibility resources for Spatially Regularized Joint Adaptive Moth-Flame–Whale Optimization for Multilevel Image Thresholding.

# SR-JAT-MFWOA-BSDS500

**Spatially Regularized Joint Adaptive Moth-Flame–Whale Optimization for Multilevel Image Thresholding**

Code and reproducibility resources for the proposed SR-JAT-MFWOA algorithm, evaluated on a 50-image subset of the BSDS500 test dataset.

## 1. Overview

This repository provides the experimental implementation of SR-JAT-MFWOA, a spatially regularized metaheuristic approach to multilevel image thresholding and segmentation.

Unlike conventional fixed-count thresholding methods, the proposed algorithm jointly optimizes:

- The number of intensity thresholds.
- The positions of the selected thresholds.
- Inter-class intensity separation.
- Image-gradient boundary agreement.
- Weak-boundary penalties.
- Spatial fragmentation penalties.

A 3 × 3 median filter is applied to ordinal segmentation labels as a final spatial regularization step.

## 2. Compared Methods

Three implementations are evaluated:

| Code identifier | Method |
|---|---|
| V5 | SR-JAT-MFWOA (Proposed method) |
| V4 | JAT-MFWOA (Previous joint-search variant) |
| MFWOA_same_k | Fixed-count MFWOA (matched-k baseline) |

**Important:** MFWOA_same_k inherits its threshold count from the proposed V5 method. It is a conditional matched-count comparison, not an independent adaptive threshold-count method.

## 3. Dataset

The experiments use the Berkeley Segmentation Dataset and Benchmark (BSDS500).

- Dataset split: Test
- Evaluated images: First 50 test images
- Total available test images: 200
- Human annotations: Used exclusively for external evaluation.
- Ground-truth annotations are not used in the optimization objective.

The dataset is not included in this repository and must be obtained separately.

Expected dataset folders:

```text
images/
└── test/

ground_truth/
└── test/
```

## 4. Experimental Configuration

The frozen experimental configuration is:

| Parameter | Value |
|---|---:|
| Population size | 40 |
| Iterations | 60 |
| Threshold count range | 2–8 |
| Random seed base | 20261023 |
| Total evaluated images | 50 |
| Compared methods | 3 |

### Test batches

| Batch | Image indices | Images | Runs per image |
|---|---|---:|---:|
| 1 | 0–9 | 10 | 30 |
| 2 | 10–19 | 10 | 30 |
| 3 | 20–49 | 30 | 5 |
| Total | 0–49 | 50 | 750 image-runs per method |

The complete experiment contains 2,250 method-run records across the three methods.

## 5. Evaluation Metrics

The implementation reports:

- Approximate Boundary Precision, Recall and F1.
- Pairwise Rand Index (PRI).
- Directional Region Covering.
- Variation of Information (VI).
- Peak Signal-to-Noise Ratio (PSNR).
- Structural Similarity Index (SSIM).
- Selected threshold count.
- Search runtime.

**Evaluation limitation:** `BoundaryF1_approx` is a custom approximate boundary-matching metric. It is not equivalent to the official Berkeley BSDS500 ODS, OIS or AP benchmark scores.

The results concern the evaluated 50-image subset and should not be interpreted as a full 200-image BSDS500 benchmark evaluation.

## 6. Repository Structure

```text
SR-JAT-MFWOA-BSDS500/
│
├── README.md
├── LICENSE
│
└── notebooks/
    └── adaptive-multi-level-image_GitHub_READY.ipynb
```

The three frozen test batches generate separate result archives.

Expected archive names:

```text
MTIS_V5_FrozenEval_test_000_009.zip
MTIS_V5_FrozenEval_test_010_019.zip
MTIS_V5_FrozenEval_test_020_049.zip
```

Each archive contains available experimental records, per-image summaries, bootstrap confidence intervals, experiment settings, summary figures and exported boundary predictions.

The three batch CSV files must be combined appropriately for a complete 50-image analysis. The notebook does not automatically merge the three batches.

## 7. Installation and Requirements

The implementation uses Python and the following scientific libraries:

```bash
pip install numpy pandas scipy matplotlib pillow scikit-image
```

The notebook is designed for execution in a Kaggle Notebook environment with the BSDS500 dataset attached as an input.

For local execution, configure `DATASET_ROOT_OVERRIDE` to point to the dataset directory.

## 8. Reproducibility

To reproduce the frozen experiment:

1. Obtain and attach the BSDS500 dataset.
2. Open the notebook in a compatible Python environment.
3. Verify that the expected image and ground-truth folders are available.
4. Execute the three test-batch cells in their original order.
5. Keep the frozen experimental parameters unchanged.
6. Collect the three generated ZIP archives.
7. Combine the batch-level CSV files before calculating aggregate 50-image summaries.

The saved experiment settings and per-image records support independent inspection of the experimental configuration and results.

## 9. License

This project is distributed under the MIT License. See the `LICENSE` file for details.