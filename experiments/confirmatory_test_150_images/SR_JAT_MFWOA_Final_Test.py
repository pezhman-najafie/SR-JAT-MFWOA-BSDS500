#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
SR-JAT-MFWOA frozen confirmatory factorial evaluation on previously unexposed BSDS500 Test images.

Four frozen arms:
  V4:              neither penalty
  Variant_A:       weak-boundary penalty only
  Variant_B:       fragmentation penalty only
  V5:              both penalties

The original V4/V5 objective terms and coefficients are retained. The only
objective intervention is whether each existing penalty term is included.
All four arms use the same image/run seed and identical initial populations.

Ground-truth annotations are used only by the evaluation functions, never by
the optimizer. Only previously unexposed BSDS500 Test images are evaluated; 50 Test images used in an earlier run are excluded.

Default full protocol: all 150 previously unexposed Test images, 5 runs/image/arm,
population=40, iterations=60. Quick mode is a smoke test only and must not be
used for paper claims.
"""

from pathlib import Path
from functools import lru_cache
from time import perf_counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing as mp
import os
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import json
import tarfile
import warnings

import numpy as np
import pandas as pd
import scipy.io as sio
import scipy.ndimage as ndi
import scipy.sparse as sps
import matplotlib.pyplot as plt
from PIL import Image
from skimage import morphology, segmentation
from skimage.metrics import (
    variation_of_information,
    structural_similarity,
    peak_signal_noise_ratio,
)
from scipy.stats import wilcoxon
from statsmodels.stats.multitest import multipletests


# ========================= FROZEN PROTOCOL =========================
QUICK_TEST = False               # True = 2-image smoke test; NOT publishable
SPLIT = "test"                   # Frozen held-out test; no tuning allowed
BATCH_START = 0
BATCH_SIZE = 150                 # 150 previously unexposed Test images
RUNS = 5                         # Independent paired seeds per image and arm
POPULATION = 40
ITERATIONS = 60
SEED_BASE = 20261216             # New, pre-fixed seed family; distinct from prior Test and Validation

K_MIN, K_MAX = 2, 8
LAMBDA_K = 0.075
OTSU_WEIGHT = 0.72
EDGE_WEIGHT = 0.28
CLASS_GUARD_WEIGHT = 0.035
MIN_CLASS_FRACTION = 0.006
EDGE_F_BETA = 0.65
EDGE_PERCENTILE = 80
EDGE_MIN_GRADIENT = 8
WEAK_GRADIENT_MAX = 10
WEAK_BORDER_WEIGHT = 0.09        # Frozen original coefficient
FRAGMENT_WEIGHT = 0.045          # Frozen original coefficient
FRAGMENT_NORMALIZER = 0.10
SPATIAL_PROXY_MAX_SIDE = 128
SPATIAL_MEDIAN_SIZE = 3

BOOTSTRAP_SAMPLES = 50_000
WORKERS = min(4, os.cpu_count() or 1)  # parallel execution only; does not change the protocol
BOOTSTRAP_SEED = 20261215
ALPHA = 0.05
RESUME = True
DATASET_ROOT_OVERRIDE = None     # Optional: set this to the extracted BSDS500 root
# ==================================================================

METHODS = [
    ("V4", "v4"),
    ("Variant_A_WeakOnly", "weak_only"),
    ("Variant_B_FragmentOnly", "fragment_only"),
    ("V5", "v5"),
]
METRICS = {
    "BoundaryF1_approx": "higher",
    "PRI_pairwise": "higher",
    "Covering_GT_to_Pred": "higher",
    "VI_total": "lower",
    "PSNR": "higher",
    "SSIM": "higher",
    "search_sec": "lower",
}
PER_IMAGE_COLUMNS = [
    "k", "BoundaryF1_approx", "BoundaryP_approx", "BoundaryR_approx",
    "PRI_pairwise", "Covering_GT_to_Pred", "VI_total", "PSNR", "SSIM",
    "edge_fraction", "n_regions", "search_sec", "eval_sec",
]

if QUICK_TEST:
    N_RUNS, N_POPULATION, N_ITERATIONS, N_BATCH_SIZE = 1, 10, 10, 2
else:
    N_RUNS, N_POPULATION, N_ITERATIONS, N_BATCH_SIZE = (
        RUNS, POPULATION, ITERATIONS, BATCH_SIZE
    )

IS_KAGGLE = Path("/kaggle/input").is_dir()
if DATASET_ROOT_OVERRIDE:
    INPUT_ROOT = Path(DATASET_ROOT_OVERRIDE).expanduser().resolve()
elif IS_KAGGLE:
    INPUT_ROOT = Path("/kaggle/input")
else:
    INPUT_ROOT = Path("/mnt/data") if Path("/mnt/data").is_dir() else Path.cwd()

OUTPUT_ROOT = Path("/kaggle/working") if Path("/kaggle/working").is_dir() else Path.cwd()

PROTOCOL = {
    "split": SPLIT,
    "quick_test": QUICK_TEST,
    "batch_start": BATCH_START,
    "batch_size": N_BATCH_SIZE,
    "runs_per_image_per_arm": N_RUNS,
    "population": N_POPULATION,
    "iterations": N_ITERATIONS,
    "seed_base": SEED_BASE,
    "k_range": [K_MIN, K_MAX],
    "weights": {
        "otsu": OTSU_WEIGHT,
        "edge": EDGE_WEIGHT,
        "complexity": LAMBDA_K,
        "class_guard": CLASS_GUARD_WEIGHT,
        "weak_boundary": WEAK_BORDER_WEIGHT,
        "fragmentation": FRAGMENT_WEIGHT,
    },
    "arms": [{"method": m, "objective_kind": k} for m, k in METHODS],
    "bootstrap_samples": BOOTSTRAP_SAMPLES,
    "bootstrap_seed": BOOTSTRAP_SEED,
    "holm_family": "8 contrasts x 7 metrics = 56 two-sided paired Wilcoxon tests",
    "runtime_cache_policy": "clear evaluator caches before every arm",
    "execution_order": "balanced deterministic cyclic order across image-run pairs",
    "previously_exposed_test_ids_excluded": ['100007', '100039', '100099', '10081', '101027', '101084', '102062', '103006', '103029', '103078', '104010', '104055', '105027', '106005', '106047', '107014', '107045', '107072', '108004', '108036', '108069', '109055', '112056', '112090', '117025', '118015', '118031', '118072', '120003', '120093', '123057', '128035', '130014', '130066', '134049', '134067', '140006', '140088', '14085', '14092', '141012', '141048', '145059', '145079', '146074', '147077', '147080', '15011', '15062', '156054'],
    "confirmatory_test_images": 150,
}
PROTOCOL_HASH = hashlib.sha256(
    json.dumps(PROTOCOL, sort_keys=True).encode("utf-8")
).hexdigest()[:12]
IDENTITY = (
    f"SR_JAT_MFWOA_FinalTest_{SPLIT}_SMOKE_{PROTOCOL_HASH}"
    if QUICK_TEST
    else f"SR_JAT_MFWOA_FinalTest_{SPLIT}_unexposed150_{PROTOCOL_HASH}"
)
OUTPUT = OUTPUT_ROOT / IDENTITY
OUTPUT.mkdir(parents=True, exist_ok=True)

print(
    f"Final Test | split={SPLIT} | quick={QUICK_TEST} | "
    f"runs/image/arm={N_RUNS} | population={N_POPULATION} | iterations={N_ITERATIONS}"
)


class ImageEvaluator:
    """Cache Otsu/edge proxy features using intensity histogram and 2D adjacency."""

    def __init__(self, image):
        self.image = image
        tic = perf_counter()
        hist = np.bincount(image.ravel(), minlength=256).astype(np.float64)
        p = hist / hist.sum()
        self.levels = np.flatnonzero(hist).astype(np.int32)
        self.allowed = self.levels[1:]
        if len(self.allowed) < K_MIN:
            raise ValueError("Too few occupied intensities")
        self.max_k = min(K_MAX, len(self.allowed))
        self.C = np.r_[0., np.cumsum(p)]
        self.M = np.r_[0., np.cumsum(p * np.arange(256))]
        self.mean = float((p * np.arange(256)).sum())
        self.var = max(float((p * (np.arange(256) - self.mean) ** 2).sum()), 1e-12)
        self.hist_preprocess_sec = perf_counter() - tic

        tic = perf_counter()
        a = np.concatenate((image[:, :-1].ravel(), image[:-1, :].ravel())).astype(np.int32)
        b = np.concatenate((image[:, 1:].ravel(), image[1:, :].ravel())).astype(np.int32)
        d = np.abs(a - b)
        nz = d[d > 0]
        cutoff = max(
            float(EDGE_MIN_GRADIENT),
            float(np.percentile(nz, EDGE_PERCENTILE)) if nz.size else 256.,
        )
        strong = d >= cutoff
        self.strong_total = float(strong.sum())
        self.pair_total = float(len(d))
        codes = a * 256 + b
        mat_all = np.bincount(codes, minlength=65536).reshape(256, 256)
        mat_strong = np.bincount(codes[strong], minlength=65536).reshape(256, 256)
        self.Iall = np.pad(
            mat_all.cumsum(axis=0).cumsum(axis=1), ((1, 0), (1, 0))
        ).astype(np.float64)
        self.Istrong = np.pad(
            mat_strong.cumsum(axis=0).cumsum(axis=1), ((1, 0), (1, 0))
        ).astype(np.float64)
        mat_weak = np.bincount(
            codes[d <= WEAK_GRADIENT_MAX], minlength=65536
        ).reshape(256, 256)
        self.Iweak = np.pad(
            mat_weak.cumsum(axis=0).cumsum(axis=1), ((1, 0), (1, 0))
        ).astype(np.float64)

        h, w = image.shape
        scale = min(1., SPATIAL_PROXY_MAX_SIDE / max(h, w))
        tw, th = max(16, int(round(w * scale))), max(16, int(round(h * scale)))
        self.spatial_proxy = np.asarray(
            Image.fromarray(image).resize((tw, th), Image.Resampling.BILINEAR),
            dtype=np.uint8,
        )
        self.edge_preprocess_sec = perf_counter() - tic

    def project(self, raw):
        """Map thresholds to k DISTINCT observed levels, yielding k+1 nonempty classes."""
        v = np.sort(np.asarray(raw, dtype=float).reshape(-1))
        k = len(v)
        n = len(self.allowed)
        if not (K_MIN <= k <= self.max_k):
            raise ValueError(f"Impossible k={k}")
        r = np.searchsorted(self.allowed, np.clip(v, 0, 255))
        right = np.minimum(r, n - 1)
        left = np.maximum(r - 1, 0)
        ix = np.where(
            abs(self.allowed[left] - v) <= abs(self.allowed[right] - v),
            left,
            right,
        )
        for j in range(k):
            ix[j] = max(int(ix[j]), j, int(ix[j - 1]) + 1 if j else 0)
        for j in range(k - 1, -1, -1):
            ix[j] = min(
                int(ix[j]), n - (k - j), int(ix[j + 1]) - 1 if j < k - 1 else n - 1
            )
        t = self.allowed[ix].astype(np.int32)
        if len(np.unique(t)) != k:
            raise AssertionError("Non-distinct projected thresholds")
        return t

    @staticmethod
    def _same_class_count(I, borders):
        lo, hi = borders[:-1], borders[1:]
        return float(np.sum(I[hi, hi] - I[lo, hi] - I[hi, lo] + I[lo, lo]))

    @lru_cache(maxsize=90000)
    def otsu(self, key):
        borders = np.r_[0, np.asarray(key, dtype=np.int32), 256]
        masses = np.diff(self.C[borders])
        if np.any(masses <= 0):
            raise AssertionError("Empty class")
        means = np.diff(self.M[borders]) / masses
        val = float(np.dot(masses, (means - self.mean) ** 2) / self.var)
        return float(np.clip(val, 0, 1)), float(masses.min())

    @lru_cache(maxsize=90000)
    def features(self, key):
        t = np.array(key, dtype=np.int32)
        borders = np.r_[0, t, 256]
        otsu, minmass = self.otsu(key)
        same_all = self._same_class_count(self.Iall, borders)
        same_strong = self._same_class_count(self.Istrong, borders)
        segmented_borders = max(0., self.pair_total - same_all)
        true_positive_proxy = max(0., self.strong_total - same_strong)
        b2 = EDGE_F_BETA ** 2
        denominator = b2 * self.strong_total + segmented_borders
        raw = (
            (1 + b2) * true_positive_proxy / denominator
            if denominator > 1e-12 else 0.
        )
        p = self.strong_total / max(self.pair_total, 1.)
        q = segmented_borders / max(self.pair_total, 1.)
        chance = (
            (1 + b2) * p * q / (b2 * p + q)
            if (b2 * p + q) > 1e-12 else 0.
        )
        adjusted = float(np.clip((raw - chance) / max(1 - chance, 1e-12), 0, 1))
        return otsu, adjusted, float(raw), minmass

    @lru_cache(maxsize=80000)
    def weak_and_fragment(self, key):
        t = np.array(key, dtype=np.int32)
        borders = np.r_[0, t, 256]
        predicted = max(
            0., self.pair_total - self._same_class_count(self.Iall, borders)
        )
        weak_pred = max(
            0., float(self.Iweak[-1, -1]) - self._same_class_count(self.Iweak, borders)
        )
        weak_ratio = float(weak_pred / max(predicted, 1.))
        local = np.searchsorted(t, self.spatial_proxy, side="right").astype(np.uint8)
        smooth = ndi.median_filter(local, size=3, mode="nearest")
        noise = float(np.mean(local != smooth))
        fragment = float(np.clip(noise / max(FRAGMENT_NORMALIZER, 1e-8), 0., 1.))
        return weak_ratio, fragment, noise

    def objective(self, thresholds, kind="v5", lam=LAMBDA_K):
        """
        Factorial ablation objective.
        v4=(0,0), weak_only=(1,0), fragment_only=(0,1), v5=(1,1).
        v5_no_fragment is retained as a backward-compatible alias for weak_only.
        """
        key = tuple(map(int, thresholds))
        k = len(key)
        otsu, minmass = self.otsu(key)
        if kind == "fixed_otsu":
            return float(otsu)

        _, edge, _, _ = self.features(key)
        guard = (
            CLASS_GUARD_WEIGHT
            * max(0., MIN_CLASS_FRACTION - minmass)
            / MIN_CLASS_FRACTION
        )
        complexity = ((k - K_MIN) / max(1, K_MAX - K_MIN)) ** 1.2
        base = OTSU_WEIGHT * otsu + EDGE_WEIGHT * edge - guard - lam * complexity

        if kind == "v5_no_fragment":
            kind = "weak_only"
        modes = {
            "v4": (False, False),
            "weak_only": (True, False),
            "fragment_only": (False, True),
            "v5": (True, True),
        }
        if kind not in modes:
            raise ValueError("Unrecognized objective kind " + str(kind))
        use_weak, use_fragment = modes[kind]
        if not use_weak and not use_fragment:
            return float(base)

        weak, fragment, _ = self.weak_and_fragment(key)
        weak_term = WEAK_BORDER_WEIGHT * weak if use_weak else 0.0
        fragment_term = FRAGMENT_WEIGHT * fragment if use_fragment else 0.0
        return float(base - weak_term - fragment_term)


def quantiles(ev, k):
    v = [np.searchsorted(ev.C[1:], q) + 1 for q in np.arange(1, k + 1) / (k + 1)]
    return ev.project(v)


def count_center(k):
    return 256.0 * (k - K_MIN + 0.5) / (K_MAX - K_MIN + 1)


def genome_k(ev, genome):
    k = K_MIN + int(
        np.floor(np.clip(genome[0], 0., 255.) / 256. * (K_MAX - K_MIN + 1))
    )
    return min(max(k, K_MIN), ev.max_k)


def decode(ev, genome):
    k = genome_k(ev, genome)
    return ev.project(genome[1:1 + k])


def initial_joint(ev, rng, population):
    pop = np.empty((population, K_MAX + 1), dtype=float)
    for i in range(population):
        k = K_MIN + (i % (ev.max_k - K_MIN + 1))
        pop[i, 0] = count_center(k)
        raw = rng.uniform(0., 255., K_MAX)
        if i < (ev.max_k - K_MIN + 1):
            raw[:k] = quantiles(ev, k)
        else:
            raw[:k] = np.sort(rng.choice(ev.allowed, size=k, replace=False))
        pop[i, 1:] = raw
    rng.shuffle(pop, axis=0)
    return pop


def joint_mfwoa(ev, seed, population, iterations, kind="v5", mutation=True):
    """Joint (k, thresholds) MFO/WOA with bounded integer-k moves and elitism."""
    rng = np.random.default_rng(seed)
    pop = initial_joint(ev, rng, population)

    def evaluate(g):
        return ev.objective(decode(ev, g), kind=kind)

    scores = np.array([evaluate(g) for g in pop])
    j = int(np.argmax(scores))
    best = pop[j].copy()
    best_score = float(scores[j])

    flames = pop.copy()
    flame_scores = scores.copy()
    stagnant = 0

    for it in range(iterations):
        a = 2 * (1 - it / max(iterations, 1))
        candidates = np.vstack((flames, pop))
        cs = np.r_[flame_scores, scores]
        keep = np.argsort(-cs, kind="stable")[:population]
        flames = candidates[keep].copy()
        flame_scores = cs[keep].copy()
        n_flames = max(1, round(population - it * (population - 1) / max(iterations, 1)))
        ranks = np.empty(population, dtype=int)
        ranks[np.argsort(-scores, kind="stable")] = np.arange(population)
        new = np.empty_like(pop)

        for i, x in enumerate(pop):
            A = a * (2 * rng.random(K_MAX + 1) - 1)
            C = 2 * rng.random(K_MAX + 1)
            if rng.random() < 0.5:
                if np.max(np.abs(A)) < 1:
                    y = best - A * np.abs(C * best - x)
                else:
                    flame = flames[min(int(ranks[i]), n_flames - 1)]
                    y = flame - A * np.abs(C * flame - x)
            else:
                ell = rng.uniform(-1, 1)
                guide = best if rng.random() < 0.65 else flames[min(int(ranks[i]), n_flames - 1)]
                y = guide + np.abs(guide - x) * np.exp(ell) * np.cos(2 * np.pi * ell)

            if mutation:
                if rng.random() < 0.28:
                    new_k = int(np.clip(
                        len(decode(ev, x)) + rng.choice(
                            [-2, -1, 1, 2], p=[0.1, 0.4, 0.4, 0.1]
                        ),
                        K_MIN, ev.max_k,
                    ))
                    y[0] = count_center(new_k) + rng.normal(0, 3)
                if rng.random() < 0.38:
                    which = int(rng.integers(1, K_MAX + 1))
                    y[which] += rng.normal(0, 17 * (1 - it / max(iterations, 1)) + 0.8)
                if stagnant >= max(6, iterations // 8) and rng.random() < 0.1:
                    y = np.r_[
                        count_center(int(rng.integers(K_MIN, ev.max_k + 1))),
                        rng.uniform(0, 255, K_MAX),
                    ]
            new[i] = np.clip(y, 0., 255.)

        pop = new
        scores = np.array([evaluate(g) for g in pop])
        j = int(np.argmax(scores))
        if float(scores[j]) > best_score + 1e-12:
            best = pop[j].copy()
            best_score = float(scores[j])
            stagnant = 0
        else:
            stagnant += 1
        worst = int(np.argmin(scores))
        pop[worst] = best.copy()
        scores[worst] = best_score

    return decode(ev, best), best_score


def valid_pairs(root, split):
    images, gts = {}, {}
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        parts = p.parts
        if len(parts) < 3 or parts[-2] != split:
            continue
        if parts[-3] == "images" and p.suffix.lower() in {".jpg", ".jpeg", ".png"}:
            images[p.stem] = p
        elif parts[-3].lower().replace("_", "") == "groundtruth" and p.suffix.lower() == ".mat":
            gts[p.stem] = p
    return [(images[k], gts[k]) for k in sorted(images.keys() & gts.keys())]


def discover_pairs():
    pairs = valid_pairs(INPUT_ROOT, SPLIT)
    if pairs:
        return pairs

    archives = sorted(
        (
            p for p in INPUT_ROOT.rglob("*")
            if p.is_file()
            and p.name.lower().endswith((".tgz", ".tar", ".tar.gz", ".zip"))
            and ("bsds" in p.name.lower() or "bsr" in p.name.lower())
        ),
        key=lambda p: p.stat().st_size,
    )
    if archives:
        arc = archives[0]
        dst = OUTPUT / "_unpacked"
        dst.mkdir(exist_ok=True)
        print("Extracting dataset:", arc)
        if arc.name.lower().endswith(".zip"):
            with ZipFile(arc) as zf:
                for item in zf.infolist():
                    if not (dst / item.filename).resolve().is_relative_to(dst.resolve()):
                        raise ValueError("Unsafe ZIP entry")
                    zf.extract(item, dst)
        else:
            with tarfile.open(arc, "r:*") as tf:
                for item in tf.getmembers():
                    if (
                        not (dst / item.name).resolve().is_relative_to(dst.resolve())
                        or item.issym()
                        or item.islnk()
                    ):
                        raise ValueError("Unsafe TAR entry")
                    if item.isfile() or item.isdir():
                        tf.extract(item, dst)
        pairs = valid_pairs(dst, SPLIT)
    return pairs


def read_gt(path, expected_shape):
    d = sio.loadmat(path, squeeze_me=True, struct_as_record=False)
    g = d.get("groundTruth")
    if g is None:
        raise ValueError(f"Missing groundTruth in {path}")
    annots = np.asarray(g, dtype=object).reshape(-1)
    if not len(annots):
        raise ValueError(f"No human annotations in {path}")
    out = []
    for annot in annots:
        if isinstance(annot, np.ndarray) and annot.size == 1:
            annot = annot.item()
        try:
            labels = np.asarray(getattr(annot, "Segmentation"))
            bounds = np.asarray(getattr(annot, "Boundaries"))
        except AttributeError as exc:
            raise ValueError(f"Unrecognized BSDS500 groundTruth structure in {path}") from exc
        if labels.shape != expected_shape or bounds.shape != expected_shape:
            raise ValueError(
                f"Annotation shape {labels.shape}/{bounds.shape} != image "
                f"{expected_shape}: {path}"
            )
        if not np.issubdtype(labels.dtype, np.number):
            raise ValueError("Non-numeric human labels")
        out.append((labels.astype(np.int32), bounds > 0))
    return out


def labels_by_thresholds(img, thresholds):
    return np.searchsorted(np.asarray(thresholds, dtype=np.int32), img, side="right").astype(np.int16)


def smooth_labels(raw_labels):
    return ndi.median_filter(
        raw_labels, size=SPATIAL_MEDIAN_SIZE, mode="nearest"
    ).astype(np.int16)


def spatial_components(classes):
    """Every 4-connected piece is a separate region for region-based metrics."""
    ids = np.zeros(classes.shape, dtype=np.int32)
    offset = 0
    for label in np.unique(classes):
        components, num = ndi.label(
            classes == label, structure=ndi.generate_binary_structure(2, 1)
        )
        active = components > 0
        ids[active] = components[active] + offset
        offset += num
    return ids


def class_reconstruction(img, classes):
    vals = classes.astype(np.int32)
    binc = np.bincount(vals.ravel(), minlength=int(vals.max()) + 1)
    total = np.bincount(
        vals.ravel(), weights=img.ravel(), minlength=len(binc)
    )
    levels = np.zeros(len(binc), dtype=np.float64)
    ok = binc > 0
    levels[ok] = total[ok] / binc[ok]
    return np.clip(np.rint(levels[vals]), 0, 255).astype(np.uint8)


def contingency_metrics(reference, proposed):
    """Transparent Python formulas for unadjusted Rand index and directional covering."""
    nr, ref_id = np.unique(np.asarray(reference).ravel(), return_inverse=True)
    npred, pred_id = np.unique(np.asarray(proposed).ravel(), return_inverse=True)
    R, P = len(nr), len(npred)
    n = len(ref_id)
    c = sps.coo_matrix(
        (np.ones(n, dtype=np.int32), (ref_id, pred_id)), shape=(R, P)
    ).tocsr()
    ref_counts = np.asarray(c.sum(axis=1)).ravel().astype(np.float64)
    pred_counts = np.asarray(c.sum(axis=0)).ravel().astype(np.float64)
    v = c.data.astype(np.float64)
    choose2 = lambda x: np.sum(x * (x - 1.) * 0.5)
    tp = choose2(v)
    gt_same = choose2(ref_counts)
    pred_same = choose2(pred_counts)
    pair_total = n * (n - 1) * 0.5
    rand_index = 1.0 - (gt_same + pred_same - 2 * tp) / max(pair_total, 1.)
    coo = c.tocoo()
    denom = ref_counts[coo.row] + pred_counts[coo.col] - coo.data
    iou = coo.data / np.maximum(denom, 1.)
    best_iou = np.zeros(R, dtype=np.float64)
    np.maximum.at(best_iou, coo.row, iou)
    gt_cover = float(np.dot(ref_counts, best_iou) / n)
    return float(np.clip(rand_index, 0, 1)), gt_cover


def evaluate_output(image, classes, human):
    """External evaluation only; ground truth is not passed to any optimizer."""
    cc = spatial_components(classes)
    pred_edge = morphology.thin(segmentation.find_boundaries(cc, mode="thick"))
    rec = class_reconstruction(image, classes)
    pred_dt = ndi.distance_transform_edt(~pred_edge)
    diag_tolerance = 0.0075 * np.hypot(*image.shape)
    values = []
    for ref_labels, ref_bnd, ref_dt in human:
        if np.any(pred_edge):
            prec = float(np.mean(ref_dt[pred_edge] <= diag_tolerance))
        else:
            prec = 0.
        if np.any(ref_bnd):
            recall = float(np.mean(pred_dt[ref_bnd] <= diag_tolerance))
        else:
            recall = 0.
        bf = 2 * prec * recall / (prec + recall) if prec + recall else 0.
        pri, cover = contingency_metrics(ref_labels, cc)
        h_a, h_b = variation_of_information(ref_labels, cc)
        values.append((prec, recall, bf, pri, cover, h_a + h_b))
    v = np.mean(values, axis=0)
    metrics = dict(
        BoundaryF1_approx=float(v[2]),
        BoundaryP_approx=float(v[0]),
        BoundaryR_approx=float(v[1]),
        PRI_pairwise=float(v[3]),
        Covering_GT_to_Pred=float(v[4]),
        VI_total=float(v[5]),
        PSNR=float(peak_signal_noise_ratio(image, rec, data_range=255)),
        SSIM=float(structural_similarity(image, rec, data_range=255)),
        edge_fraction=float(pred_edge.mean()),
        n_regions=int(cc.max()),
        n_humans=len(human),
    )
    return metrics, rec, pred_edge


def image_human(path, shape):
    annotations = read_gt(path, shape)
    return [
        (labels, bounds, ndi.distance_transform_edt(~bounds))
        for labels, bounds in annotations
    ]


def clear_evaluator_caches():
    """Give every ablation arm a cold evaluator cache for fair runtime measurement."""
    ImageEvaluator.otsu.cache_clear()
    ImageEvaluator.features.cache_clear()
    ImageEvaluator.weak_and_fragment.cache_clear()


def write_checkpoint(records, preprocessing):
    pd.DataFrame(records).to_csv(OUTPUT / "all_runs.csv", index=False)
    pd.DataFrame(preprocessing).to_csv(OUTPUT / "preprocessing.csv", index=False)


def paired_contrasts(per_image):
    """Eight pre-specified contrasts from the 2x2 weak-boundary × fragmentation design."""
    pivots = {
        metric: per_image.pivot(index="image_index", columns="method", values=metric).sort_index()
        for metric in METRICS
    }
    contrast_rows = []
    difference_rows = []

    contrast_names = [
        "A_weak_only_minus_V4",
        "B_fragment_only_minus_V4",
        "V5_minus_A_weak_only",
        "V5_minus_B_fragment_only",
        "V5_minus_V4_combined",
        "Weak_main_effect",
        "Fragmentation_main_effect",
        "Weak_x_Fragmentation_interaction",
    ]

    n_images = per_image["image_index"].nunique()
    if n_images < 2:
        raise ValueError("At least two images are required for paired inference.")

    rng = np.random.default_rng(BOOTSTRAP_SEED)
    bootstrap_indices = rng.integers(
        0, n_images, size=(BOOTSTRAP_SAMPLES, n_images), dtype=np.int16
    )

    raw_p_values = []
    for metric, direction in METRICS.items():
        wide = pivots[metric]
        required = ["V4", "Variant_A_WeakOnly", "Variant_B_FragmentOnly", "V5"]
        if any(col not in wide.columns for col in required):
            raise ValueError(f"Missing ablation arm for {metric}.")
        v4 = wide["V4"].to_numpy(dtype=float)
        a = wide["Variant_A_WeakOnly"].to_numpy(dtype=float)
        b = wide["Variant_B_FragmentOnly"].to_numpy(dtype=float)
        v5 = wide["V5"].to_numpy(dtype=float)

        contrasts = {
            "A_weak_only_minus_V4": a - v4,
            "B_fragment_only_minus_V4": b - v4,
            "V5_minus_A_weak_only": v5 - a,
            "V5_minus_B_fragment_only": v5 - b,
            "V5_minus_V4_combined": v5 - v4,
            "Weak_main_effect": ((a - v4) + (v5 - b)) / 2.0,
            "Fragmentation_main_effect": ((b - v4) + (v5 - a)) / 2.0,
            "Weak_x_Fragmentation_interaction": v5 - a - b + v4,
        }

        for contrast_name in contrast_names:
            values = np.asarray(contrasts[contrast_name], dtype=float)
            boot_means = values[bootstrap_indices].mean(axis=1)
            ci_low, ci_high = np.percentile(boot_means, [2.5, 97.5])

            if np.allclose(values, 0.0, rtol=0.0, atol=0.0):
                statistic, p_value = 0.0, 1.0
            else:
                test = wilcoxon(
                    values,
                    zero_method="wilcox",
                    alternative="two-sided",
                    method="auto",
                )
                statistic, p_value = float(test.statistic), float(test.pvalue)

            contrast_type = (
                "interaction" if contrast_name.endswith("interaction")
                else "factorial_main_effect" if contrast_name.endswith("effect")
                else "pairwise"
            )
            contrast_rows.append({
                "contrast": contrast_name,
                "contrast_type": contrast_type,
                "metric": metric,
                "n_images": n_images,
                "mean_difference": float(values.mean()),
                "median_difference": float(np.median(values)),
                "bootstrap_95CI_low": float(ci_low),
                "bootstrap_95CI_high": float(ci_high),
                "bootstrap_samples": BOOTSTRAP_SAMPLES,
                "bootstrap_seed": BOOTSTRAP_SEED,
                "metric_direction": direction,
                "wilcoxon_W": statistic,
                "wilcoxon_p_raw": p_value,
            })
            raw_p_values.append(p_value)

            for image_index, value in zip(wide.index.tolist(), values):
                image_name = (
                    per_image.loc[
                        per_image["image_index"] == image_index, "image"
                    ].iloc[0]
                )
                difference_rows.append({
                    "contrast": contrast_name,
                    "metric": metric,
                    "image_index": int(image_index),
                    "image": str(image_name),
                    "difference": float(value),
                })

    contrast_df = pd.DataFrame(contrast_rows)
    # One family-wide Holm correction: 8 pre-specified contrasts × 7 metrics = 56 tests.
    contrast_df["wilcoxon_p_holm_56_tests"] = multipletests(
        contrast_df["wilcoxon_p_raw"].to_numpy(),
        alpha=ALPHA,
        method="holm",
    )[1]
    contrast_df["holm_significant_at_0_05"] = (
        contrast_df["wilcoxon_p_holm_56_tests"] < ALPHA
    )
    contrast_df["favourable_mean_effect"] = np.where(
        contrast_df["metric_direction"].eq("higher"),
        contrast_df["mean_difference"],
        -contrast_df["mean_difference"],
    )
    contrast_df["interpretation_note"] = np.where(
        contrast_df["contrast_type"].eq("interaction"),
        "Interaction: positive indicates synergy for higher-is-better metrics; negative indicates synergy for lower-is-better metrics.",
        "Positive favourable_mean_effect indicates improvement in the stated metric direction.",
    )
    return contrast_df, pd.DataFrame(difference_rows)



# Per-process image context for deterministic parallel execution of the four arms.
_WORKER_IMAGE = None
_WORKER_HUMANS = None
_WORKER_EVALUATOR = None
_WORKER_NAME = None
_WORKER_IMAGE_INDEX = None

def _initialize_ablation_worker(image_path, gt_path, image_name, image_index):
    global _WORKER_IMAGE, _WORKER_HUMANS, _WORKER_EVALUATOR, _WORKER_NAME, _WORKER_IMAGE_INDEX
    _WORKER_IMAGE = np.asarray(Image.open(image_path).convert("L"), dtype=np.uint8)
    _WORKER_HUMANS = image_human(gt_path, _WORKER_IMAGE.shape)
    _WORKER_EVALUATOR = ImageEvaluator(_WORKER_IMAGE)
    _WORKER_NAME = image_name
    _WORKER_IMAGE_INDEX = int(image_index)

def _run_ablation_arm_task(task):
    rep, seed, init_hash, method_name, objective_kind, execution_position = task
    ev = _WORKER_EVALUATOR
    image = _WORKER_IMAGE
    humans = _WORKER_HUMANS
    clear_evaluator_caches()
    start = perf_counter()
    thresholds, fitness = joint_mfwoa(
        ev, seed, N_POPULATION, N_ITERATIONS, kind=objective_kind, mutation=True
    )
    search_time = perf_counter() - start

    classes = smooth_labels(labels_by_thresholds(image, thresholds))
    tic = perf_counter()
    metrics, reconstruction, boundary = evaluate_output(image, classes, humans)
    eval_time = perf_counter() - tic

    weak_proxy, fragment_proxy, fragmentation_noise = ev.weak_and_fragment(
        tuple(map(int, thresholds))
    )
    base_objective = ev.objective(thresholds, kind="v4")
    return {
        "image": _WORKER_NAME,
        "image_index": _WORKER_IMAGE_INDEX,
        "split": SPLIT,
        "run": int(rep),
        "seed": int(seed),
        "method": method_name,
        "objective_kind": objective_kind,
        "execution_order_position": int(execution_position),
        "k": len(thresholds),
        "thresholds": " ".join(map(str, thresholds)),
        "fitness": float(fitness),
        "objective_base_v4": float(base_objective),
        "weak_proxy": float(weak_proxy),
        "fragment_proxy": float(fragment_proxy),
        "fragmentation_noise": float(fragmentation_noise),
        "weak_penalty_active": objective_kind in ("weak_only", "v5"),
        "fragment_penalty_active": objective_kind in ("fragment_only", "v5"),
        "weak_penalty_value": float(WEAK_BORDER_WEIGHT * weak_proxy),
        "fragment_penalty_value": float(FRAGMENT_WEIGHT * fragment_proxy),
        "initial_population_sha256": init_hash,
        "search_sec": search_time,
        "eval_sec": eval_time,
        "fitness_evaluations": N_POPULATION * (N_ITERATIONS + 1),
        "protocol_hash": PROTOCOL_HASH,
        "execution_workers": WORKERS,
        **metrics,
    }

def run_experiment():
    all_test_pairs = discover_pairs()
    if not all_test_pairs:
        raise FileNotFoundError(
            "BSDS500 Test files not found. Ensure images/test/*.jpg and "
            "ground_truth/test/*.mat are under DATASET_ROOT_OVERRIDE."
        )
    all_test_pairs.sort(key=lambda pair: pair[0].stem)
    previously_exposed = set(PROTOCOL["previously_exposed_test_ids_excluded"])
    found_exposed = sorted({p[0].stem for p in all_test_pairs} & previously_exposed)
    if not QUICK_TEST:
        if len(all_test_pairs) != 200:
            raise RuntimeError(
                f"Expected all 200 official BSDS500 Test image/GT pairs; found {len(all_test_pairs)}."
            )
        if len(found_exposed) != 50:
            raise RuntimeError(
                f"Expected to identify the 50 previously exposed Test images; found {len(found_exposed)}."
            )
    all_pairs = [pair for pair in all_test_pairs if pair[0].stem not in previously_exposed]
    all_pairs.sort(key=lambda pair: pair[0].stem)
    if not QUICK_TEST and len(all_pairs) != 150:
        raise RuntimeError(
            f"Expected 150 previously unexposed Test image/GT pairs; found {len(all_pairs)}."
        )

    pairs = all_pairs[BATCH_START:BATCH_START + N_BATCH_SIZE]
    if QUICK_TEST:
        pairs = pairs[:2]
    if not pairs:
        raise RuntimeError("No validation images selected.")

    print(
        f"Official Test set: {len(all_test_pairs)} matched pairs; "
        f"previously exposed and excluded: {len(found_exposed)}; "
        f"fresh confirmatory set: {len(all_pairs)} | "
        f"this run: {len(pairs)} | first={pairs[0][0].stem} | last={pairs[-1][0].stem}"
    )

    settings_path = OUTPUT / "experiment_settings.json"
    if settings_path.exists():
        previous = json.loads(settings_path.read_text(encoding="utf-8"))
        if previous.get("protocol_hash") != PROTOCOL_HASH:
            raise RuntimeError(
                "Output directory contains a different protocol. Use a new output "
                "directory or remove the old one; do not mix configurations."
            )
    settings = dict(
        protocol=PROTOCOL,
        protocol_hash=PROTOCOL_HASH,
        image_ids=[p[0].stem for p in pairs],
        dataset_total_test_pairs=len(all_test_pairs),
        previously_exposed_test_ids_excluded=sorted(previously_exposed),
        previously_exposed_test_ids_found=found_exposed,
        confirmatory_test_image_ids=[p[0].stem for p in all_pairs],
        confirmatory_test_image_count=len(all_pairs),
        optimizer_ground_truth_access=False,
        ground_truth_used_for="external evaluation only",
        common_random_numbers=True,
        initial_population_same_across_arms=True,
        execution_workers=WORKERS,
        execution_note="Parallel workers; deterministic seeds and objective are unchanged.",
        boundary_metric="BoundaryF1_approx is custom many-to-one distance tolerant, not official BSDS500 ODS/OIS/AP.",
        inference_scope="Confirmatory evaluation on 150 Test images not present in the three earlier frozen Test batches; the other 50 previously exposed Test images are excluded.",
    )
    settings_path.write_text(
        json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    records = []
    preprocessing = []
    all_runs_path = OUTPUT / "all_runs.csv"
    preprocessing_path = OUTPUT / "preprocessing.csv"

    if RESUME and all_runs_path.exists():
        old = pd.read_csv(all_runs_path)
        if "protocol_hash" not in old.columns or not old["protocol_hash"].eq(PROTOCOL_HASH).all():
            raise RuntimeError("Existing checkpoint protocol hash mismatch; refusing to resume.")
        records = old.to_dict("records")
        print(f"Resume enabled: loaded {len(records)} completed method-run records.")
    if RESUME and preprocessing_path.exists():
        preprocessing = pd.read_csv(preprocessing_path).to_dict("records")

    completed = {
        (int(row["image_index"]), int(row["run"]), str(row["method"]))
        for row in records
    }

    for img_index, (ipath, gpath) in enumerate(pairs, start=BATCH_START):
        name = ipath.stem
        expected_keys = {
            (img_index, rep, method_name)
            for rep in range(1, N_RUNS + 1)
            for method_name, _ in METHODS
        }
        if expected_keys.issubset(completed):
            print(f"Skipping completed image {name} ({img_index + 1}/{len(all_pairs)}).")
            continue

        image = np.asarray(Image.open(ipath).convert("L"), dtype=np.uint8)
        tic = perf_counter()
        humans = image_human(gpath, image.shape)
        ev = ImageEvaluator(image)
        prep_time = perf_counter() - tic

        if not any(row.get("image") == name for row in preprocessing):
            preprocessing.append({
                "image": name,
                "image_index": img_index,
                "split": SPLIT,
                "preprocess_sec": prep_time,
                "n_annotations": len(humans),
            })

        print(
            f"IMAGE {name} ({img_index + 1}/{len(all_pairs)}) "
            f"shape={image.shape} human_annotations={len(humans)}",
            flush=True,
        )

        tasks = []
        for rep in range(1, N_RUNS + 1):
            base_seed = SEED_BASE + img_index * 100000 + rep * 1000
            initial = initial_joint(ev, np.random.default_rng(base_seed), N_POPULATION)
            init_hash = hashlib.sha256(
                np.asarray(initial, dtype=np.float64).tobytes()
            ).hexdigest()
            shift = (img_index * N_RUNS + rep - 1) % len(METHODS)
            ordered_methods = METHODS[shift:] + METHODS[:shift]
            for execution_position, (method_name, objective_kind) in enumerate(ordered_methods, start=1):
                key = (img_index, rep, method_name)
                if key not in completed:
                    tasks.append((rep, base_seed, init_hash, method_name, objective_kind, execution_position))

        if tasks:
            print(f"  dispatching {len(tasks)} remaining arm-runs across {WORKERS} workers", flush=True)
            # Linux/Kaggle uses fork so worker functions and imported scientific libraries
            # remain available in notebook and script execution. Seeds make outputs deterministic.
            start_method = "fork" if "fork" in mp.get_all_start_methods() else None
            context = mp.get_context(start_method) if start_method else mp.get_context()
            with ProcessPoolExecutor(
                max_workers=WORKERS,
                mp_context=context,
                initializer=_initialize_ablation_worker,
                initargs=(str(ipath), str(gpath), name, img_index),
            ) as executor:
                future_map = {executor.submit(_run_ablation_arm_task, task): task for task in tasks}
                finished = 0
                for future in as_completed(future_map):
                    row = future.result()
                    records.append(row)
                    completed.add((int(row["image_index"]), int(row["run"]), str(row["method"])))
                    finished += 1
                    write_checkpoint(records, preprocessing)
                    print(
                        f"  completed {finished}/{len(tasks)} pending arms | "
                        f"image={name} run={row['run']} arm={row['method']}",
                        flush=True,
                    )
        else:
            print(f"  all runs already complete for image {name}", flush=True)

    full = pd.DataFrame(records)
    # Normalize numeric-looking image IDs to strings; CSV reloads may infer them as ints.
    full["image"] = full["image"].astype(str)
    # Preserve accurate runtime metadata for the eight rows created by the initial
    # sequential checkpoint; all later rows were executed with the parallel worker pool.
    if "execution_workers" in full.columns:
        missing_runtime = full["execution_workers"].isna()
        sequential_checkpoint = (full["image_index"].eq(BATCH_START) & full["run"].le(2))
        full.loc[missing_runtime & sequential_checkpoint, "execution_workers"] = 1
        full.loc[missing_runtime & ~sequential_checkpoint, "execution_workers"] = WORKERS
    expected_total = len(pairs) * N_RUNS * len(METHODS)
    if len(full) != expected_total:
        raise RuntimeError(
            f"Incomplete run: expected {expected_total} records for selected images, "
            f"found {len(full)}. Checkpoint is saved; resume after resolving the issue."
        )
    if full.duplicated(["image_index", "run", "method"]).any():
        raise RuntimeError("Duplicate image/run/method rows detected.")
    if full.groupby(["image_index", "run"])["initial_population_sha256"].nunique().max() != 1:
        raise RuntimeError("Initial population mismatch across paired ablation arms.")
    if full.groupby(["image_index", "run"])["seed"].nunique().max() != 1:
        raise RuntimeError("Seed mismatch across paired ablation arms.")

    summary_metrics = (
        full.groupby(["image", "image_index", "method"], as_index=False)[PER_IMAGE_COLUMNS]
        .mean()
        .sort_values(["image_index", "method"])
        .reset_index(drop=True)
    )
    summary = summary_metrics.groupby("method", as_index=False)[PER_IMAGE_COLUMNS].mean()
    summary.insert(1, "images", summary_metrics.groupby("method")["image"].nunique().values)
    summary.insert(2, "observations", full.groupby("method").size().reindex(summary["method"]).values)

    full.to_csv(all_runs_path, index=False)
    pd.DataFrame(preprocessing).to_csv(preprocessing_path, index=False)
    summary_metrics.to_csv(OUTPUT / "per_image_summary.csv", index=False)
    summary.to_csv(OUTPUT / "method_summary_equal_image_weighted.csv", index=False)

    if QUICK_TEST:
        (OUTPUT / "QUICK_TEST_ONLY.txt").write_text(
            "This is a 2-image smoke test with reduced optimizer settings. "
            "Do NOT report its metrics or p-values as scientific results. "
            "Set QUICK_TEST=False and rerun on all 150 previously unexposed Test images.\n",
            encoding="utf-8",
        )
        print("\nQuick test finished. Inferential statistics intentionally skipped.")
        print(summary.to_string(index=False))
        return

    contrast_df, differences_df = paired_contrasts(summary_metrics)
    contrast_df.to_csv(OUTPUT / "factorial_contrasts_50k_wilcoxon_holm.csv", index=False)
    differences_df.to_csv(OUTPUT / "paired_contrasts_by_image.csv", index=False)

    # Diagnostic audit: each image/run has four arms and common random numbers.
    audit = pd.DataFrame([
        {"check": "all 150 previously unexposed Test images", "value": int(full["image"].nunique()), "pass": full["image"].nunique() == 150},
        {"check": "expected records", "value": int(len(full)), "pass": len(full) == 150 * N_RUNS * 4},
        {"check": "methods", "value": sorted(full["method"].unique().tolist()), "pass": set(full["method"].unique()) == {m for m, _ in METHODS}},
        {"check": "duplicate image-run-method rows", "value": int(full.duplicated(["image_index", "run", "method"]).sum()), "pass": not full.duplicated(["image_index", "run", "method"]).any()},
        {"check": "same seed within paired arms", "value": int(full.groupby(["image_index", "run"])["seed"].nunique().max()), "pass": full.groupby(["image_index", "run"])["seed"].nunique().max() == 1},
        {"check": "same initial population within paired arms", "value": int(full.groupby(["image_index", "run"])["initial_population_sha256"].nunique().max()), "pass": full.groupby(["image_index", "run"])["initial_population_sha256"].nunique().max() == 1},
        {"check": "previously exposed Test IDs excluded", "value": sorted(set(full["image"].astype(str)) & set(PROTOCOL["previously_exposed_test_ids_excluded"])), "pass": not (set(full["image"].astype(str)) & set(PROTOCOL["previously_exposed_test_ids_excluded"]))},
        {"check": "exact confirmatory Test image set", "value": int(full["image"].nunique()), "pass": set(full["image"].astype(str)) == set(settings["confirmatory_test_image_ids"])},
        {"check": "all numeric metrics finite", "value": bool(np.isfinite(full.select_dtypes(include=[np.number]).to_numpy(dtype=float)).all()), "pass": bool(np.isfinite(full.select_dtypes(include=[np.number]).to_numpy(dtype=float)).all())},
    ])
    audit.to_csv(OUTPUT / "final_test_audit.csv", index=False)
    if not audit["pass"].all():
        raise RuntimeError("Ablation audit failed; inspect ablation_audit.csv.")

    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    for ax, metric in zip(axes, ["BoundaryF1_approx", "Covering_GT_to_Pred", "VI_total"]):
        means = summary.set_index("method")[metric].reindex([m for m, _ in METHODS])
        ax.bar(means.index.to_list(), means.values)
        ax.set_title(metric + (" (lower is better)" if metric == "VI_total" else " (higher is better)"))
        ax.tick_params(axis="x", labelrotation=25)
    fig.tight_layout()
    fig.savefig(OUTPUT / "final_test_summary.png", dpi=160)
    plt.close(fig)

    readme = """SR-JAT-MFWOA frozen confirmatory Final Test — BSDS500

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
"""
    (OUTPUT / "README_FINAL_TEST.txt").write_text(readme, encoding="utf-8")
    (OUTPUT / "experiment_settings.json").write_text(
        json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    archive = OUTPUT_ROOT / (IDENTITY + "_Results.zip")
    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=6) as zf:
        for path in OUTPUT.rglob("*"):
            if path.is_file() and "_unpacked" not in path.parts:
                zf.write(path, arcname=path.relative_to(OUTPUT))

    print("\nFINAL TEST FINISHED")
    print(summary.to_string(index=False))
    print("\nFINAL TEST FACTORIAL CONTRASTS")
    print(contrast_df.to_string(index=False))
    print("Output directory:", OUTPUT)
    print("ZIP archive:", archive)


if __name__ == "__main__":
    run_experiment()
