"""训练期模态无关增强（可见光 / 红外通用）。

对应 `docs/02-吊舱改造清单.md` §4.2 的 4 项训练期增强：
  1. 随机灰度化（按概率**整体**转灰度）；
  2. 红外极性反转（白热 ⇄ 黑热，概率可配）；
  3. 方向性运动模糊核（沿运动方向涂抹，模拟吊舱甩动）；
  4. 大范围随机中心偏移（模拟目标偏离搜索窗中心）。

风格对齐上游 `third_party/TaCo-Tracker/train_lib/data/transforms.py`：纯 numpy / cv2、
模块级函数 + 一个 `__call__` 组合类、**不引入 torch**（只装 numpy + cv2 就能单测）。

约定：
  * 图像 = uint8 RGB ndarray（HxWx3）；框 = `[x, y, w, h]` 像素坐标；
  * 随机量全部走 `np.random`（`np.random.seed(...)` 即可复现）；
  * 灰度 / 极性是**样本级**决策（template 与 search 共用同一决策），
    避免一对样本两帧外观域不一致；
  * 运动模糊 / 中心偏移是**crop 级**决策（每个 patch 各摇各的）。
"""

from __future__ import annotations

import cv2
import numpy as np

__all__ = [
    "ModalityAugment",
    "center_offset",
    "grayscale",
    "motion_blur",
    "polarity_flip",
]


def grayscale(image: np.ndarray) -> np.ndarray:
    """整幅图转灰度（RGB -> GRAY -> RGB，三通道值一致）。"""
    image = np.asarray(image)
    if image.ndim == 2:
        return image.copy()
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB)


def polarity_flip(image: np.ndarray) -> np.ndarray:
    """红外极性反转（白热 ⇄ 黑热）。整数图取 `max - x`，浮点图取 `1 - x`。"""
    image = np.asarray(image)
    if np.issubdtype(image.dtype, np.integer):
        return np.iinfo(image.dtype).max - image
    return 1.0 - image


def motion_blur(
    image: np.ndarray,
    kernel_size: int = 15,
    angle: float | None = None,
) -> np.ndarray:
    """方向性运动模糊：沿线状核沿 `angle`（度，0 = 水平）方向涂抹。

    `angle=None` 时在 [0, 180) 内随机取方向；核大小取奇数（偶数自动 +1）；
    `kernel_size <= 1` 时原样返回（不模糊）。
    """
    kernel_size = int(kernel_size)
    if kernel_size <= 1:
        return image
    if kernel_size % 2 == 0:
        kernel_size += 1
    if angle is None:
        angle = float(np.random.uniform(0.0, 180.0))

    kernel = np.zeros((kernel_size, kernel_size), dtype=np.float32)
    cv2.line(kernel, (0, kernel_size // 2), (kernel_size - 1, kernel_size // 2), 1.0, 1)
    center = (kernel_size / 2 - 0.5, kernel_size / 2 - 0.5)
    matrix = cv2.getRotationMatrix2D(center, float(angle), 1.0)
    kernel = cv2.warpAffine(kernel, matrix, (kernel_size, kernel_size))
    total = float(kernel.sum())
    if total <= 0.0:
        return image
    kernel /= total
    return cv2.filter2D(image, -1, kernel)


def center_offset(
    box: np.ndarray,
    image_shape: tuple[int, int],
    max_offset: float | tuple[float, float],
) -> tuple[np.ndarray, tuple[float, float]]:
    """把目标框在 patch 内随机平移（模拟目标偏离搜索窗中心）。

    `max_offset` = 请求的偏移上限（像素；标量或 `(dx, dy)`）。实际偏移被
    **裁剪到「框仍完全落在 patch 内」的区间** ⇒ 再大的偏移也不会把目标甩出
    搜索窗（小目标的可用余量更小 ⇒ 偏移自动收缩）。

    返回 `(新框, (dx, dy))`。
    """
    box = np.asarray(box, dtype=np.float64)
    height, width = int(image_shape[0]), int(image_shape[1])
    if np.isscalar(max_offset):
        max_dx = max_dy = float(max_offset)
    else:
        max_dx, max_dy = float(max_offset[0]), float(max_offset[1])

    dx = float(np.random.uniform(-max_dx, max_dx)) if max_dx > 0 else 0.0
    dy = float(np.random.uniform(-max_dy, max_dy)) if max_dy > 0 else 0.0

    x, y, w, h = (float(v) for v in box[:4])
    dx = float(np.clip(dx, -x, width - x - w))
    dy = float(np.clip(dy, -y, height - y - h))
    return np.array([x + dx, y + dy, w, h], dtype=np.float64), (dx, dy)


class ModalityAugment:
    """模态无关增强集合（训练期）。

    Args:
        grayscale_prob: 灰度化概率（样本级）。
        polarity_prob: 红外极性翻转概率（样本级）。
        motion_blur_prob: 方向性运动模糊概率（crop 级）。
        motion_blur_kernel: 运动模糊核大小（偶数自动 +1）。
        motion_blur_angle: 模糊方向（度，0 = 水平）；`None` = 随机。
        center_offset_prob: 大范围随机中心偏移概率（crop 级）。
        center_offset_ratio: 偏移上限系数，**同上游 `jitter_box` 口径**：
            实际偏移 = ±(`center_offset_ratio` / 2)·√(w·h)。
            上游 TaCo 搜索裁剪 `center_jitter: 3`（见 `configs/taco_t.yaml`）
            ⇒ 有效偏移 ±1.5·√(w·h)；默认 5.0 ⇒ ±2.5·√(w·h)，**上限更大**。
            实际取值仍受「框完整落在 patch 内」的硬约束裁剪。
    """

    def __init__(
        self,
        grayscale_prob: float = 0.5,
        polarity_prob: float = 0.5,
        motion_blur_prob: float = 0.5,
        motion_blur_kernel: int = 15,
        motion_blur_angle: float | None = None,
        center_offset_prob: float = 0.5,
        center_offset_ratio: float = 5.0,
    ) -> None:
        self.grayscale_prob = float(grayscale_prob)
        self.polarity_prob = float(polarity_prob)
        self.motion_blur_prob = float(motion_blur_prob)
        self.motion_blur_kernel = int(motion_blur_kernel)
        self.motion_blur_angle = motion_blur_angle
        self.center_offset_prob = float(center_offset_prob)
        self.center_offset_ratio = float(center_offset_ratio)

    def roll_modality(self) -> tuple[bool, bool]:
        """摇一次**样本级**模态决策 `(灰度, 极性)`，template 与 search 共用。"""
        gray = bool(np.random.rand() < self.grayscale_prob)
        polarity = bool(np.random.rand() < self.polarity_prob)
        return gray, polarity

    def augment_image(
        self,
        image: np.ndarray,
        modality: tuple[bool, bool] | None = None,
    ) -> np.ndarray:
        """按给定（或现摇的）模态决策 + 运动模糊增强一幅图。"""
        if modality is None:
            modality = self.roll_modality()
        gray, polarity = modality
        if gray:
            image = grayscale(image)
        if polarity:
            image = polarity_flip(image)
        if np.random.rand() < self.motion_blur_prob:
            image = motion_blur(image, self.motion_blur_kernel, self.motion_blur_angle)
        return image

    def augment_box(
        self,
        box: np.ndarray,
        image_shape: tuple[int, int],
    ) -> tuple[np.ndarray, tuple[float, float]]:
        """大范围随机中心偏移（框仍完整落在 patch 内）。"""
        box = np.asarray(box, dtype=np.float64)
        if np.random.rand() >= self.center_offset_prob:
            return box, (0.0, 0.0)
        w, h = float(box[2]), float(box[3])
        max_offset = self.center_offset_ratio * np.sqrt(max(w * h, 0.0)) / 2.0
        return center_offset(box, image_shape, max_offset)

    def __call__(
        self,
        image: np.ndarray,
        box: np.ndarray | None = None,
        modality: tuple[bool, bool] | None = None,
    ) -> tuple[np.ndarray, np.ndarray | None]:
        """增强一幅（patch, 框）；返回 `(图像, 框)`，框为 `None` 时原样返回 `None`。"""
        image = self.augment_image(image, modality=modality)
        if box is None:
            return image, None
        box, _ = self.augment_box(box, image.shape[:2])
        return image, box
