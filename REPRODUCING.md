# Reproducing the SR-JAT-MFWOA experiments

This guide describes how to inspect and reproduce the experiments published in this repository.

## 1. Repository layout

- `experiments/validation_100_images/`: four-arm ablation on 100 BSDS500 Validation images.
- `experiments/confirmatory_test_150_images/`: frozen confirmatory evaluation on 150 previously unexposed BSDS500 Test images.
- `notebooks/` and `figures/`: earlier project materials and visual outputs.
- `results/`: previously published result materials.

Keep the Validation and confirmatory Test studies separate. Do not combine their observations as if they were one evaluation set.

## 2. Software environment

Use Python 3.10 or a compatible version supported by the installed scientific Python packages.

Create and activate a virtual environment, then install the repository dependencies:

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
```

The dependency list is intentionally shared at repository level. For the confirmatory Test package, the package-specific requirements file is also retained in `experiments/confirmatory_test_150_images/`.

For stronger environment reproducibility, record the exact Python and package versions used on the machine that performs the rerun (for example, with `python --version` and `pip freeze`). The current requirements file lists packages but does not pin exact versions.

## 3. Dataset

The experiments use BSDS500. The dataset is not redistributed in this repository. Obtain it from the official source and follow its terms:

https://www2.eecs.berkeley.edu/Research/Projects/CS/vision/grouping/segbench/

Extract the dataset locally. The confirmatory Test package README documents the expected path used by its original execution environment:

`/mnt/data/BSDS500_dataset`

If running on Windows or another local environment, inspect the dataset-root setting in the relevant Python script or notebook and update only the path needed to locate the extracted dataset. Do not change the frozen algorithm, optimizer, threshold, penalty, seed, or evaluation settings.

## 4. Validation ablation (100 images)

Open:

`experiments/validation_100_images/SR_JAT_MFWOA_Ablation_Study.ipynb`

or inspect/run the corresponding Python script:

`experiments/validation_100_images/SR_JAT_MFWOA_Ablation_Study.py`

Read the experiment README, protocol JSON, and settings file before execution. The full design is 100 images × 4 configurations × 5 stochastic runs = 2,000 optimizer runs. Quick/smoke-test modes are not scientific results and must not replace the full protocol.

The four configurations are the joint-search baseline, weak-boundary-only, fragmentation-only, and combined spatial penalties. The Validation set is development/ablation evidence and must remain distinct from the confirmatory Test results.

## 5. Frozen confirmatory Test (150 images)

Read:

`experiments/confirmatory_test_150_images/README_SR_JAT_MFWOA_Final_Test.txt`

Then inspect:

- `SR_JAT_MFWOA_Final_Test.py`
- `SR_JAT_MFWOA_Final_Test.ipynb`
- `SR_JAT_MFWOA_Final_Test_Protocol.json`
- `SR_JAT_MFWOA_Final_Test_Execution_Status.txt`

The documented full design is 150 images × 4 configurations × 5 stochastic runs = 3,000 optimizer runs. The 50 Test image identifiers used in earlier exploratory batches are excluded. The 150-image subset is therefore partial and nonrandom; it is not the complete 200-image BSDS500 Test split.

Keep `QUICK_TEST=False` for the full run. Do not tune parameters or change frozen settings after examining confirmatory Test results. Any changed method or new parameter search requires a new, untouched evaluation set to support a new confirmatory claim.

## 6. Outputs and audit

Use the supplied run-level CSVs, image-level summaries, paired contrasts, bootstrap/Wilcoxon-Holm outputs, image-ID manifests, audit files, logs, and figures as the published reference outputs.

The image is the unit of inference: five stochastic runs are averaged within each image before paired inference. Do not treat the 2,000 Validation runs or 3,000 Test runs as independent image observations.

Review the audit and protocol files before interpreting any rerun. A successful script execution alone does not establish that the outputs match the published experiment.

## 7. Metric caveats

`BoundaryF1_approx` is a custom distance-tolerant many-to-one boundary measure. It is not the official Berkeley one-to-one boundary evaluation and must not be reported as ODS, OIS, or AP. Official Berkeley boundary claims require a separate evaluation with the canonical Berkeley matching routines.

The region covering measure is directional (reference-to-prediction); pairwise Rand is unadjusted; PSNR and SSIM measure grayscale reconstruction rather than human region agreement. Consult the repository README and experiment reports for the full limitations.

## 8. Dataset and manuscript materials

The BSDS500 images and annotations are not included. Do not upload third-party dataset files unless their terms explicitly permit redistribution. Manuscript files and private submission correspondence are not part of this public reproduction package.
