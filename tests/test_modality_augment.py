"""`lib/train/augment.py` 单测：4 项模态无关增强 + 覆盖约束。

跑法（本机 venv 带 numpy / cv2 / pytest）：
    ../.venv-iqa/bin/python -m pytest tests/test_modality_augment.py -q

上游对照口径：TaCo `configs/taco_t.yaml` 的搜索裁剪 `center_jitter: 3`
⇒ 框中心的有效抖动上限 = ±(3/2)·√(w·h)；本模块默认 `center_offset_ratio=5.0`
⇒ 请求上限 ±(5/2)·√(w·h) ⇒ **严格大于上游中心抖动**，同时受
「框完整落在 patch 内」的硬约束裁剪 ⇒ 小目标仍被搜索窗覆盖。
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.train.augment import (
    ModalityAugment,
    center_offset,
    grayscale,
    motion_blur,
    polarity_flip,
)


def _rgb_image(height: int = 32, width: int = 48, seed: int = 0) -> np.ndarray:
    rng = np.random.RandomState(seed)
    return rng.randint(0, 256, size=(height, width, 3), dtype=np.uint8)


def _dot_image(size: int = 21) -> np.ndarray:
    image = np.zeros((size, size, 3), dtype=np.uint8)
    image[size // 2, size // 2] = 255
    return image


def _bright_span(
    image: np.ndarray, threshold: float = 1.0
) -> tuple[int, int, int, int]:
    """返回亮像素的 (row_min, row_max, col_min, col_max)。"""
    mask = image.max(axis=2) > threshold
    rows = np.where(mask.any(axis=1))[0]
    cols = np.where(mask.any(axis=0))[0]
    return int(rows[0]), int(rows[-1]), int(cols[0]), int(cols[-1])


def test_grayscale_equalizes_channels() -> None:
    image = _rgb_image()
    gray = grayscale(image)
    assert gray.shape == image.shape
    assert np.array_equal(gray[..., 0], gray[..., 1])
    assert np.array_equal(gray[..., 1], gray[..., 2])


def test_polarity_flip_inverts_and_is_self_inverse() -> None:
    image = _rgb_image(seed=1)
    flipped = polarity_flip(image)
    assert np.array_equal(flipped, 255 - image)
    assert np.array_equal(polarity_flip(flipped), image)


def test_motion_blur_spreads_along_horizontal_direction() -> None:
    blurred = motion_blur(_dot_image(), kernel_size=7, angle=0.0)
    row_min, row_max, col_min, col_max = _bright_span(blurred)
    assert col_max - col_min > row_max - row_min
    assert blurred.max() < 255
    assert abs(int(blurred.sum()) - 3 * 255) <= 15  # 三通道能量守恒（uint8 取整误差内）


def test_motion_blur_spreads_along_vertical_direction() -> None:
    blurred = motion_blur(_dot_image(), kernel_size=7, angle=90.0)
    row_min, row_max, col_min, col_max = _bright_span(blurred)
    assert row_max - row_min > col_max - col_min
    assert blurred.max() < 255
    assert abs(int(blurred.sum()) - 3 * 255) <= 15


def test_motion_blur_kernel_size_one_is_identity() -> None:
    image = _rgb_image(seed=2)
    assert np.array_equal(motion_blur(image, kernel_size=1), image)


def test_center_offset_keeps_box_inside_patch() -> None:
    patch = (256, 256)
    for box in (
        [0.0, 0.0, 8.0, 8.0],
        [124.0, 124.0, 8.0, 8.0],
        [248.0, 248.0, 8.0, 8.0],
    ):
        for _ in range(50):
            new_box, _ = center_offset(box, patch, max_offset=1000.0)
            assert new_box[0] >= 0.0
            assert new_box[1] >= 0.0
            assert new_box[0] + new_box[2] <= patch[1]
            assert new_box[1] + new_box[3] <= patch[0]


def test_center_offset_bound_exceeds_upstream_center_jitter() -> None:
    """默认 ratio=5 > 上游 TaCo 搜索 center_jitter=3 ⇒ 偏移上限更大。"""
    aug = ModalityAugment(
        grayscale_prob=0.0,
        polarity_prob=0.0,
        motion_blur_prob=0.0,
        center_offset_prob=1.0,
    )
    box = np.array([112.0, 112.0, 32.0, 32.0])
    baseline = 0.5 * 3.0 * np.sqrt(32.0 * 32.0)  # 上游 center_jitter=3 ⇒ ±1.5·√(w·h)
    best = 0.0
    for _ in range(200):
        _, (dx, dy) = aug.augment_box(box, (256, 256))
        best = max(best, abs(dx), abs(dy))
    assert best > baseline


def test_center_offset_is_bounded_by_target_size() -> None:
    """小目标的偏移绝对量按目标尺寸收缩 ⇒ 小目标仍被搜索窗覆盖。"""
    aug = ModalityAugment(center_offset_prob=1.0)
    box = np.array([124.0, 124.0, 8.0, 8.0])
    bound = 0.5 * 5.0 * np.sqrt(8.0 * 8.0)  # ratio=5 ⇒ ±2.5·√(w·h) = ±20 px
    for _ in range(200):
        new_box, (dx, dy) = aug.augment_box(box, (256, 256))
        assert abs(dx) <= bound + 1e-9
        assert abs(dy) <= bound + 1e-9
        assert new_box[0] >= 0.0 and new_box[1] >= 0.0
        assert new_box[0] + new_box[2] <= 256.0 and new_box[1] + new_box[3] <= 256.0


def test_center_offset_of_full_patch_target_is_zero() -> None:
    """目标与 patch 同尺寸 ⇒ 没有任何可用余量 ⇒ 偏移必须为 0。"""
    new_box, (dx, dy) = center_offset(
        [0.0, 0.0, 64.0, 64.0], (64, 64), max_offset=1000.0
    )
    assert abs(dx) < 1e-9 and abs(dy) < 1e-9
    assert np.allclose(new_box, [0.0, 0.0, 64.0, 64.0])


def test_modality_augment_with_zero_probability_is_identity() -> None:
    aug = ModalityAugment(
        grayscale_prob=0.0,
        polarity_prob=0.0,
        motion_blur_prob=0.0,
        center_offset_prob=0.0,
    )
    image = _rgb_image(seed=3)
    box = np.array([10.0, 12.0, 20.0, 20.0])
    out_image, out_box = aug(image, box)
    assert np.array_equal(out_image, image)
    assert np.allclose(out_box, box)


def test_modality_augment_with_full_probability_applies_gray_and_polarity() -> None:
    aug = ModalityAugment(
        grayscale_prob=1.0,
        polarity_prob=1.0,
        motion_blur_prob=0.0,
        center_offset_prob=0.0,
    )
    image = _rgb_image(seed=4)
    out_image, _ = aug(image)
    assert out_image.shape == image.shape
    assert np.array_equal(out_image[..., 0], out_image[..., 1])
    assert np.array_equal(out_image[..., 1], out_image[..., 2])
    assert np.array_equal(out_image, 255 - grayscale(image))


def test_motion_blur_applied_when_enabled() -> None:
    aug = ModalityAugment(
        grayscale_prob=0.0,
        polarity_prob=0.0,
        motion_blur_prob=1.0,
        motion_blur_kernel=7,
        motion_blur_angle=0.0,
        center_offset_prob=0.0,
    )
    image = _rgb_image(seed=5)
    out_image, _ = aug(image)
    assert not np.array_equal(out_image, image)


def test_roll_modality_is_shared_between_template_and_search() -> None:
    """灰度 / 极性是样本级决策：template 与 search 必须用同一决策。"""
    aug = ModalityAugment(
        grayscale_prob=1.0,
        polarity_prob=1.0,
        motion_blur_prob=0.0,
        center_offset_prob=0.0,
    )
    modality = aug.roll_modality()
    template = _rgb_image(seed=6)
    search = _rgb_image(seed=7)
    template_out, _ = aug(template, modality=modality)
    search_out, _ = aug(search, modality=modality)
    assert np.array_equal(template_out, 255 - grayscale(template))
    assert np.array_equal(search_out, 255 - grayscale(search))
