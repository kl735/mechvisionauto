"""控件截图与基线图的 SSIM 相似度比较。"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def _to_gray(image: Image.Image) -> np.ndarray:
    """转换为灰度数组，保留截图原始像素信息。"""
    rgb = np.asarray(image.convert("RGB"))
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)


def structural_similarity(
    actual: Image.Image,
    baseline: Image.Image,
) -> tuple[float, Image.Image]:
    """计算两张图片的灰度 SSIM，并返回便于诊断的绝对差异图。

    实机控件截图统一缩放到基线尺寸，避免 DPI 渲染导致的尺寸差异。
    """
    expected_gray = _to_gray(baseline)
    actual_gray = _to_gray(actual)
    height, width = expected_gray.shape
    if actual_gray.shape != expected_gray.shape:
        actual_gray = cv2.resize(
            actual_gray,
            (width, height),
            interpolation=cv2.INTER_AREA,
        )

    actual_float = actual_gray.astype(np.float64)
    expected_float = expected_gray.astype(np.float64)
    mean_actual = cv2.GaussianBlur(actual_float, (11, 11), 1.5)
    mean_expected = cv2.GaussianBlur(expected_float, (11, 11), 1.5)
    variance_actual = cv2.GaussianBlur(actual_float**2, (11, 11), 1.5) - mean_actual**2
    variance_expected = (
        cv2.GaussianBlur(expected_float**2, (11, 11), 1.5) - mean_expected**2
    )
    covariance = (
        cv2.GaussianBlur(actual_float * expected_float, (11, 11), 1.5)
        - mean_actual * mean_expected
    )

    c1 = 6.5025
    c2 = 58.5225
    score_map = (
        (2 * mean_actual * mean_expected + c1) * (2 * covariance + c2)
    ) / (
        (mean_actual**2 + mean_expected**2 + c1)
        * (variance_actual + variance_expected + c2)
    )
    difference = cv2.absdiff(actual_gray, expected_gray)
    return float(np.mean(score_map)), Image.fromarray(difference)


def save_mismatch_artifacts(
    actual: Image.Image,
    difference: Image.Image,
    output_dir: str | Path,
    baseline_name: str,
) -> tuple[Path, Path]:
    """保存 SSIM 失败时的实机截图和差异图。"""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    stem = Path(baseline_name).stem
    actual_path = directory / f"{stem}_actual.png"
    difference_path = directory / f"{stem}_difference.png"
    actual.save(actual_path)
    difference.save(difference_path)
    return actual_path, difference_path
