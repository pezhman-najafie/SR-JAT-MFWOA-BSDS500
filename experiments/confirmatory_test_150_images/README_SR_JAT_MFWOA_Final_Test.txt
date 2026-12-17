SR-JAT-MFWOA Frozen Confirmatory Final Test

The official BSDS500 Test split has 200 pairs. 50 IDs were already used in earlier frozen test archives and are excluded. This experiment evaluates the other 150 Test images only.

Run:
1. Install: pip install numpy pandas scipy matplotlib Pillow scikit-image statsmodels nbformat
2. Extract BSDS500.zip to /mnt/data/BSDS500_dataset (the current environment already has this layout).
3. Open SR_JAT_MFWOA_Final_Test.ipynb or run SR_JAT_MFWOA_Final_Test.py.
4. Keep QUICK_TEST=False and do not modify any frozen constants.
5. The script checkpoints each completed image and can resume with RESUME=True.

Expected: 150 images × 5 runs × 4 arms = 3,000 optimizer runs.
The Test set is not used for tuning. Do not make any changes to the method after examining Test results and still describe this as the same confirmatory test.
