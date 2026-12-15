#!/usr/bin/env python3
"""吊舱 harness：在**不改上游 repo、不改网络前向**的前提下，给开源 SOT 权重套一层带状态的外围控制环。

四道防线（口径与门限见 ``docs/07-吊舱harness规格与判据.md``）：
  1. GMC 搜索窗前馈（稀疏光流 + RANSAC 相似变换；**原始帧、裁剪之前**；只改中心不改尺度）
  2. 惯性系卡尔曼门控 + 双峰竞争冻结（响应图乘高斯运动权重；``p2/p1 > thr`` 判双峰）
  3. 尺度变化率硬限幅 + 低分冻结宽高
  4. 双阈值迟滞状态机（TRACK / HOLD / REDETECT）+ 局部重检 + 事件驱动的模板重建

🔴 判据取数：状态机与冻结**只用位置归一化分数** ``norm_score = score_prob[peak]``
（= ``best_score / window[peak]``），**绝不用裸 ``best_score``**（被 Hann 窗位置污染，角格比中心低 862×）。

本模块只依赖 numpy / cv2 / torch，并且**只调用上游 tracker 的公开内部件**
（``preprocessor`` / ``network.forward`` / ``box_head.cal_bbox`` / ``output_window`` / ``z_dict1``），
不改上游任何文件（``memory/rules.md`` 〇之二）。
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field, asdict
from typing import Dict, Optional, Tuple

import cv2
import numpy as np
import torch


# --------------------------------------------------------------------------- #
# 第十一波：跟踪器级 TTA（多模板 / 翻转响应融合）—— 常量**预先固定、不扫**（规格 docs/26 §2）
# --------------------------------------------------------------------------- #
TTA_CALIB_START = 30          # 标定窗口起点（含）：frame_idx 30
TTA_CALIB_END = 60            # T1 首次参与前向的帧号；候选窗口 = [30, 59)，冻结在第 59 帧（docs/26 §3.1）
TTA_REFRESH_MARGIN = 0.05     # dual_refresh：新帧 tta_s0 需高出 z2_src_score 的余量
TTA_MODES = ("none", "dual_static", "dual_refresh", "flip", "dual_flip",
             "flip_aligned", "dual_flip_aligned", "dual_gated")
# ---- 第十二波（规格 docs/28）：翻转对齐修复 + 一致性门控双模板融合；常量**预先固定、不扫** ----
TTA_FLIP_ALIGN_SHIFT = 1     # 翻回后 score/size/offset 三图沿宽度维 roll +1 格（第十一波自检 r≈0.99）
TTA_GATE_IOU = 0.5           # dual_gated：两路解码框 IoU ≥ 该值才做响应图平均


def flip_back_aligned(score_map, size_map, offset_map, shift: int = TTA_FLIP_ALIGN_SHIFT):
    """第十二波（docs/28 §2.1）：把「模板+搜索都翻转」前向的三张图翻回原坐标并做 x 方向 roll 对齐。

    依据（第十一波自检）：``sf ≈ roll(flip(s0), +1)`` ⇒ ``flip(sf) ≈ roll(s0, -1)``
    ⇒ ``roll(flip(sf), +1) ≈ s0``。offset 通道 0 = x 偏移，翻回后取负（与第十一波 flip 路径一致）；
    roll 把 (cell, offset) 对一起搬移，offset 语义不变。
    """
    sf = torch.roll(score_map.flip(-1), shifts=shift, dims=-1)
    szf = torch.roll(size_map.flip(-1), shifts=shift, dims=-1)
    offf = torch.roll(offset_map.flip(-1), shifts=shift, dims=-1).clone()
    offf[:, 0] = -offf[:, 0]
    return sf, szf, offf


def _iou_xywh(b0, b1) -> float:
    """两个 (cx, cy, w, h) 框（Python float 列表，同一坐标系）的 IoU。"""
    ax0, ay0 = b0[0] - 0.5 * b0[2], b0[1] - 0.5 * b0[3]
    ax1, ay1 = b0[0] + 0.5 * b0[2], b0[1] + 0.5 * b0[3]
    bx0, by0 = b1[0] - 0.5 * b1[2], b1[1] - 0.5 * b1[3]
    bx1, by1 = b1[0] + 0.5 * b1[2], b1[1] + 0.5 * b1[3]
    inter = max(min(ax1, bx1) - max(ax0, bx0), 0.0) * max(min(ay1, by1) - max(ay0, by0), 0.0)
    union = b0[2] * b0[3] + b1[2] * b1[3] - inter
    return inter / union if union > 1e-12 else 0.0


def _map_corr(a, b) -> float:
    """两张响应图的逐元素 Pearson 相关（仅诊断用）。"""
    x = a.detach().flatten().float().cpu().numpy().astype(np.float64)
    y = b.detach().flatten().float().cpu().numpy().astype(np.float64)
    if x.std() < 1e-12 or y.std() < 1e-12:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


# --------------------------------------------------------------------------- #
# 配置
# --------------------------------------------------------------------------- #
@dataclass
class HarnessConfig:
    """所有门限都是 🟡（需验证集扫描标定），默认值出处见 docs/07 §1.2。"""

    # 防线 1：GMC
    gmc: bool = False
    gmc_max_corners: int = 400
    gmc_quality: float = 0.01
    gmc_min_distance: int = 8
    gmc_ransac_thr: float = 3.0
    gmc_min_inliers: int = 12
    gmc_downscale: int = 1               # >1 时在缩小后的灰度图上估计（省时延；平移按倍数还原）
    # ---- GMC 置信门控（2026-12-10 决策 1：内点率 + 背景覆盖度 + RANSAC 残差硬门控）----
    # 不达标 ⇒ **退化为零位移**（宁可不补偿也绝不把搜索窗推偏）；🟡 三个门限都需扫描标定
    gmc_conf_gate: bool = False
    gmc_min_inlier_ratio: float = 0.35   # 🟡 内点率 = RANSAC 内点 / 有效光流点
    gmc_cover_grid: int = 4              # 背景覆盖度：把（缩小后）画面分成 G×G 格
    gmc_min_cover_cells: int = 6         # 🟡 至少多少格有内点（前景主导 ⇒ 不达标）
    gmc_max_residual_px: float = 2.0     # 🟡 内点平均重投影残差上限（估计尺度下的像素）
    gmc_target_size: tuple = ()          # 例如 (160, 90)：端侧预算用的**固定**光流输入尺寸；空 = 用 gmc_downscale
    # ---- GMC 目标框排除（2026-12-10 机理修复：前景运动不得被当成背景运动）----
    # 估计 H_{t-1→t} 时**剔除上一帧目标框内**的角点（外扩 margin），只用背景角点；
    # 剔除后角点不足 ⇒ 退化为零位移（reject=8）。🟡 margin 需扫描标定。
    gmc_exclude_target: bool = False
    gmc_exclude_margin: float = 0.15     # 目标框外扩比例（相对框宽高）
    # ---- GMC 失败回退（2026-12-10 第六波机理修复）----
    # 证据：Surfing04 在**所有** GMC 臂上都掉（A1 54.85 / A3 53.56 / 最优 55.09，A0 62.90），
    # 且 GMC「自信地算错」（gmc_valid=157/158、位移 p50 5.7 px、置信统计全部过关）⇒ 统计门控抓不住。
    # 机理：本帧 GMC 补偿后的最高 norm_score 若**显著低于上一帧**，额外在**未补偿**中心再跑一次 search，
    # 取分数更高者（等价于「这一帧不信 GMC」）。代价 = 这些帧多一次 search 图前向。
    gmc_fallback_on_score_drop: bool = False
    gmc_fallback_ratio: float = 0.60     # 本帧 norm_score < ratio × 上一帧 norm_score ⇒ 触发回退
    # ---- GMC 仅在跟踪不健康时启用（2026-12-10 第六波机理修复）----
    # 证据：Surfing04 上 A0（无 GMC）62.90、A1（恒开 GMC）54.85，**所有** GMC 变体都掉；
    # 该序列全程 TRACK、norm_score p50≈0.59、GMC「自信地算错」（波浪背景运动被当成相机运动）。
    # 机理：上一帧 norm_score ≥ thr（本帧跟踪健康）⇒ **本帧不跑 GMC**（零位移，reject 码 9），
    # 只在分数掉下来 / HOLD / REDETECT 时才补偿。代价 = 省掉健康帧的 GMC 时延。
    gmc_only_when_low_score: bool = False
    gmc_low_score_thr: float = 0.45      # 上一帧 norm_score ≥ thr ⇒ 本帧跳过 GMC
    # ---- 两段式 GMC（2026-12-14 第十波 B）：粗（downscale=2）+ 全分辨率残差；**默认关闭** ----
    # 规格见 docs/23-第十波B-两段式GMC.md（跑前落盘）。⛔ 不改现有单级 GMC 在 gmc_two_stage=False 时的行为。
    gmc_two_stage: bool = False
    gmc_two_stage_reject_policy: str = "fullres"   # fullres：第一段被拒 ⇒ 回退现有全分辨率单级 GMC；none：不做 GMC
    gmc_two_stage_max_residual_px: float = 4.0     # 第二段残差位移 |d2| 上限（超过 ⇒ 丢弃第二段）
    gmc_two_stage_win: int = 15                    # 第二段 LK 窗口（单级为 21，收紧）
    gmc_two_stage_max_level: int = 1               # 第二段 LK 金字塔层数（单级为 3，收紧）
    zoom_event_thr: float = 0.03          # |alpha-1| > thr ⇒ 变焦事件

    # 防线 2：惯性系卡尔曼 + 运动门控 + 双峰
    kalman: bool = False
    motion_gate: bool = False
    gate_sigma_cells: float = 4.0          # 高斯 sigma（特征格，feat_sz=16）
    bimodal_thr: float = 0.75              # p2/p1 > thr ⇒ 双峰竞争
    bimodal_max_freeze: int = 3            # 连续冻结上限（超过后重新接受量测）
    kalman_process_var: float = 1.0
    kalman_meas_var: float = 4.0

    # 防线 3：尺度
    scale_guard: bool = False
    scale_rate: float = 0.12               # 单帧宽高变化率限幅（再乘 GMC 的 alpha）
    low_score_freeze_thr: float = 0.45     # norm_score < thr ⇒ 冻结宽高
    # ---- 尺度冻结上限 / 非 TRACK 尺寸松弛（2026-12-10 第六波机理修复）----
    # 证据：Animal2 上 A3 的 size_frozen=60/149 帧、W7 的 size_frozen=65 且 REDETECT 56 帧 0 重捕
    # （A2 仅 7 帧冻结、AUC 50.34 vs A3 27.61）⇒ 目标尺寸变化时「无限期冻结 / 强制锚点尺寸」把框锁死。
    scale_freeze_max_frames: int = 0        # TRACK 态连续「低分冻结宽高」上限；0 = 不限（当前行为）
    nontrack_size_relax: float = 0.0        # 非 TRACK 态允许候选尺寸偏离锚点的比例；0 = 强制锚点尺寸（当前行为）

    # 防线 4：迟滞状态机
    state_machine: bool = False
    hold_in_thr: float = 0.30
    hold_in_frames: int = 2
    hold_out_thr: float = 0.50
    hold_out_frames: int = 2
    redetect_out_thr: float = 0.50       # REDETECT → TRACK 的门限（可低于 hold_out_thr）
    global_out_thr: float = 0.75          # **全局（滑窗/检测器）**重捕门限：必须显著高于局部门限
    redetect_in_thr: float = 0.15
    redetect_in_frames: int = 2
    hold_max_frames: int = 5
    hold_factor: float = 5.0
    redetect_factor: float = 6.0
    redetect_factors: tuple = (6.0, 4.0)   # REDETECT 多尺度：每个 factor 跑一次 search 图（+1 次 search）
    redetect_global_after: int = 5         # REDETECT 连续 N 帧未重捕 ⇒ 启动全局重检
    redetect_global_mode: str = "grid"     # none | grid（大尺度滑窗）| detector（外部检测器）
    # ---- 路径 C：外部检测器重捕获（**只推理**；A6 臂与 A3 只差 redetect_global_mode 这一个变量）----
    detector_weights: str = "/mnt/data/siping/code/yolopreweights/yolov8s.pt"
    detector_python: str = "/home/huangzhe/anaconda3/envs/uav/bin/python"
    detector_worker: str = "/mnt/data/siping/gimbal_sot/code/gimbal_detector_worker.py"
    detector_device: str = "cuda:0"          # 子进程继承父进程 CUDA_VISIBLE_DEVICES ⇒ 与臂同卡
    detector_conf_thr: float = 0.25          # 🟡 检测置信度门限（待标定）
    detector_max_cands: int = 8              # 🟡 每帧最多验证的候选数（每个候选 = 1 次 search 图）
    detector_imgsz: int = 640
    detector_scale_clamp: tuple = (0.5, 2.0)  # 候选尺度夹在锚点尺度的 [lo, hi] 倍内（防分布漂移）
    detector_motion_gate_px: float = 600.0   # 🟡 运动一致性：候选中心距惯性卡尔曼预测 ≤ 该值
    detector_class_filter: str = ""          # 逗号分隔 COCO 类名；空 = 不过滤
    # ---- 重捕外观校验（2026-12-10 决策 1/4）----
    # 候选框与**初始冻结模板 Z0** 的余弦相似度不达标 ⇒ **不重捕**（宁可保持 LOST）
    recapture_z0_gate: bool = False
    recapture_z0_sim_thr: float = 0.50       # 🟡 待标定
    # 决策 4① 类别一致性锁：只有**业务检测器**可用；空 = 不锁（DTB70 无类别标注 ⇒ 默认空）
    recapture_class_lock: str = ""
    grid_max_tiles: int = 9                # 全局滑窗最多 tile 数（= search 图次数）
    global_recapture_dist: float = 1e9     # 全局重捕不做距离门限（默认放开）
    anchor_follow_thr: float = 0.15        # 非 TRACK 态：候选 norm_score ≥ thr 时更新裁剪锚点（防锚点僵死）
    anchor_follow_in_hold: bool = True
    recapture_dist: float = 48.0
    template_rebuild_min_interval: int = 30   # 两次模板重建的最小帧间隔（事件驱动，禁止高频）
    retrack_cooldown: int = 3            # 回到 TRACK 后抑制「再进 HOLD」的帧数（防抖）
    edge_margin_frac: float = 0.5          # 中心距画面边界 < frac × crop_sz ⇒ 触边
    edge_trigger: bool = False           # 触边是否**触发** HOLD（默认只做诊断：docs/04 §2.1 语义 3 要求单独计一类失败）
    output_policy: str = "always"          # always | coast | none
    coast_mode: str = "anchor"             # anchor（GMC 映射的最近 TRACK 框）| kalman（惯性外推）
    template_rebuild_on_recapture: bool = False   # 🔴 默认**不重建**：重建会把「锁到干扰物」固化进模板
    template_rebuild_global: bool = False          # 全局重捕**绝不**重建模板

    # 倍率（🔴 TRACK 态默认恒 4.0；动态倍率是实验臂）
    track_factor: float = 4.0
    dynamic_factor_on_zoom: bool = False
    zoom_factor: float = 5.5

    # 调试 / 回归
    passthrough: bool = False              # True = 直接调上游 track()（不重实现裁剪/解码）
    second_peak_exclude: int = 2           # 唯一性比：排除最佳峰邻域半径（格）
    # ---- 第十一波：跟踪器级 TTA（响应图级融合；规格 docs/26；默认 none = 与改动前逐字等价）----
    tta_mode: str = "none"                 # ∈ {none, dual_static, dual_refresh, flip, dual_flip, flip_aligned, dual_flip_aligned, dual_gated}
    tta_gate_iou: float = TTA_GATE_IOU     # 第十二波 dual_gated：两路解码框 IoU ≥ 该值才融合（固定，不扫；docs/28 §1）

    def to_dict(self) -> Dict:
        return asdict(self)


ARMS: Dict[str, Dict] = {
    # A0：baseline（上游原样）
    "A0": dict(passthrough=True),
    # A0h：harness 自建裁剪/解码路径，但四道防线全关（用于 R1「不改模型」回归门）
    "A0h": dict(),
    # A1：只开 GMC
    "A1": dict(gmc=True),
    # A2：GMC + 迟滞状态机（coast 输出，保持锚点密度）
    "A2": dict(gmc=True, state_machine=True, output_policy="coast"),
    # A3：A2 + 卡尔曼门控 + 双峰冻结 + 尺度守卫
    "A3": dict(gmc=True, state_machine=True, kalman=True, motion_gate=True,
               scale_guard=True, output_policy="coast"),
    # A4：A3 + 变焦动态倍率（🔴 推理端单边放大 = 分布漂移，实验臂）
    "A4": dict(gmc=True, state_machine=True, kalman=True, motion_gate=True,
               scale_guard=True, output_policy="coast",
               dynamic_factor_on_zoom=True, zoom_factor=5.5),
    # A5：A3 但 HOLD/REDETECT 期间**不出框**（改变覆盖率，必须与 A3 一起报）
    "A5": dict(gmc=True, state_machine=True, kalman=True, motion_gate=True,
               scale_guard=True, output_policy="none"),
    # A6：A3 + 路径 C 检测器重捕获（🔴 只推理；与 A3 **只差 redetect_global_mode** 这一个变量）
    "A6": dict(gmc=True, state_machine=True, kalman=True, motion_gate=True,
               scale_guard=True, output_policy="coast",
               redetect_global_mode="detector"),
    # 🔴 A6 **不进交付**（2026-12-10 决策 4）：通用 COCO yolov8s 域失配 —— 非调参 66 序列上低于 A3，
    #    v13_rider 零 person 候选、0 重捕。替换方案必须是**业务自训检测器** + 类别一致性锁 + Z0 相似度门。
    # A7：A3 + GMC 置信门控（决策 1：内点率/背景覆盖度/残差硬门控，不达标退化为零位移）
    "A7": dict(gmc=True, state_machine=True, kalman=True, motion_gate=True,
               scale_guard=True, output_policy="coast", gmc_conf_gate=True),
    # A8：A3 + 重捕 Z0 外观校验（决策 1/4：候选与初始冻结模板余弦相似度不达标 ⇒ 不重捕）
    "A8": dict(gmc=True, state_machine=True, kalman=True, motion_gate=True,
               scale_guard=True, output_policy="coast", recapture_z0_gate=True),
    # A9：A3 + GMC 置信门控 + 重捕 Z0 校验（**候选交付形态**；仍须 R4 < 3 条 + 业务门）
    "A9": dict(gmc=True, state_machine=True, kalman=True, motion_gate=True,
               scale_guard=True, output_policy="coast",
               gmc_conf_gate=True, recapture_z0_gate=True),
    # A10：A9 + 光流输入固定 160×90（决策 2 端侧预算：外挂控制环 ≤ 5 ms 的**代理实验**；板端未测）
    "A10": dict(gmc=True, state_machine=True, kalman=True, motion_gate=True,
                scale_guard=True, output_policy="coast",
                gmc_conf_gate=True, recapture_z0_gate=True, gmc_target_size=(160, 90)),
    # A11：A3 + GMC 目标框排除（机理修复，**不改任何门限**；与 A3 只差 gmc_exclude_target 这一个变量）
    "A11": dict(gmc=True, state_machine=True, kalman=True, motion_gate=True,
                scale_guard=True, output_policy="coast", gmc_exclude_target=True),
    # A12：A3 + GMC 目标框排除 + 置信门控 + 重捕 Z0 校验（候选交付形态 v2；仍须 R4 < 3 条 + 业务门）
    "A12": dict(gmc=True, state_machine=True, kalman=True, motion_gate=True,
                scale_guard=True, output_policy="coast",
                gmc_exclude_target=True, gmc_conf_gate=True, recapture_z0_gate=True),
}


def make_config(arm: str, overrides: Optional[Dict] = None) -> HarnessConfig:
    if arm not in ARMS:
        raise SystemExit(f"unknown arm {arm}; available: {sorted(ARMS)}")
    cfg = HarnessConfig(**ARMS[arm])
    if overrides:
        for k, v in overrides.items():
            if not hasattr(cfg, k):
                raise SystemExit(f"unknown config key: {k}")
            setattr(cfg, k, v)
    if cfg.tta_mode not in TTA_MODES:
        raise SystemExit(f"unknown tta_mode {cfg.tta_mode!r}; available: {list(TTA_MODES)}")
    return cfg


# --------------------------------------------------------------------------- #
# 防线 1：GMC
# --------------------------------------------------------------------------- #
class GlobalMotionCompensator:
    """稀疏光流 + RANSAC 相似变换，估计 H_{t-1→t}。在**原始帧**上做，不在裁剪 patch 上做。"""

    def __init__(self, max_corners=400, quality=0.01, min_distance=8, ransac_thr=3.0, min_inliers=12,
                 conf_gate=False, min_inlier_ratio=0.35, cover_grid=4, min_cover_cells=6,
                 max_residual_px=2.0, target_size=(), exclude_target=False, exclude_margin=0.15):
        self.max_corners = max_corners
        self.quality = quality
        self.min_distance = min_distance
        self.ransac_thr = ransac_thr
        self.min_inliers = min_inliers
        self.downscale = 1
        # ---- 置信门控（2026-12-10 决策 1）----
        self.conf_gate = bool(conf_gate)
        self.min_inlier_ratio = float(min_inlier_ratio)
        self.cover_grid = max(1, int(cover_grid))
        self.min_cover_cells = int(min_cover_cells)
        self.max_residual_px = float(max_residual_px)
        self.target_size = tuple(int(v) for v in target_size) if target_size else ()
        self.exclude_target = bool(exclude_target)
        self.exclude_margin = float(exclude_margin)

    def estimate(self, prev_rgb: np.ndarray, cur_rgb: np.ndarray, exclude_box=None, *,
                 win_size=(21, 21), max_level=3):
        """返回 (M[2x3] 或 None, inliers, valid, stats)。

        valid=False ⇒ 调用方必须回退单位变换（**零位移**，宁可不补偿也绝不把搜索窗推偏）。
        stats['reject'] 编码：0 通过 / 1 角点不足 / 2 光流有效点不足 / 3 RANSAC 失败 /
        4 内点率不足 / 5 背景覆盖度不足 / 6 内点残差过大 / 7 内点数不足 /
        8 目标框排除后角点不足。

        exclude_box=(x, y, w, h)（**原始帧坐标**，上一帧目标框）：
        exclude_target=True 时剔除落在该框（外扩 exclude_margin）内的角点 ⇒ 前景运动不参与背景估计。

        win_size / max_level：LK 光流窗口与金字塔层数（**默认与既有行为完全一致**；仅两段式 GMC 的第二段会收紧）。
        """
        stats = {"n_pts": 0, "n_good": 0, "inlier_ratio": float("nan"),
                 "cover_cells": 0, "residual": float("nan"), "reject": 0, "n_excl": 0}
        g0 = cv2.cvtColor(prev_rgb, cv2.COLOR_RGB2GRAY)
        g1 = cv2.cvtColor(cur_rgb, cv2.COLOR_RGB2GRAY)
        h0, w0 = g0.shape[:2]
        sx = sy = 1.0
        if self.target_size:
            tw, th = int(self.target_size[0]), int(self.target_size[1])
            sx, sy = float(w0) / float(tw), float(h0) / float(th)
            g0 = cv2.resize(g0, (tw, th), interpolation=cv2.INTER_AREA)
            g1 = cv2.resize(g1, (tw, th), interpolation=cv2.INTER_AREA)
        else:
            ds = max(1, int(self.downscale))
            if ds > 1:
                sx = sy = float(ds)
                g0 = cv2.resize(g0, (g0.shape[1] // ds, g0.shape[0] // ds), interpolation=cv2.INTER_AREA)
                g1 = cv2.resize(g1, (g1.shape[1] // ds, g1.shape[0] // ds), interpolation=cv2.INTER_AREA)
        hh, ww = g0.shape[:2]
        p0 = cv2.goodFeaturesToTrack(g0, maxCorners=self.max_corners,
                                     qualityLevel=self.quality, minDistance=self.min_distance)
        if self.exclude_target and exclude_box is not None and p0 is not None and len(p0) > 0:
            bx, by, bw, bh = [float(v) for v in exclude_box]
            mx, my = bw * self.exclude_margin, bh * self.exclude_margin
            x0, x1 = (bx - mx) / sx, (bx + bw + mx) / sx
            y0, y1 = (by - my) / sy, (by + bh + my) / sy
            pts = p0.reshape(-1, 2)
            inside = ((pts[:, 0] >= x0) & (pts[:, 0] <= x1) &
                      (pts[:, 1] >= y0) & (pts[:, 1] <= y1))
            stats["n_excl"] = int(inside.sum())
            pts = pts[~inside]
            p0 = pts.reshape(-1, 1, 2).astype(np.float32)
        if p0 is None or len(p0) < self.min_inliers:
            stats["n_pts"] = 0 if p0 is None else int(len(p0))
            stats["reject"] = 8 if (self.exclude_target and exclude_box is not None) else 1
            return None, 0, False, stats
        stats["n_pts"] = int(len(p0))
        p1, st, _err = cv2.calcOpticalFlowPyrLK(g0, g1, p0, None, winSize=tuple(win_size), maxLevel=int(max_level))
        if p1 is None or st is None:
            stats["reject"] = 2
            return None, 0, False, stats
        good = st.reshape(-1) == 1
        stats["n_good"] = int(good.sum())
        if int(good.sum()) < self.min_inliers:
            stats["reject"] = 2
            return None, int(good.sum()), False, stats
        a0 = p0[good].reshape(-1, 2)
        a1 = p1[good].reshape(-1, 2)
        M, inl = cv2.estimateAffinePartial2D(a0, a1, method=cv2.RANSAC,
                                             ransacReprojThreshold=self.ransac_thr)
        if M is None or inl is None:
            stats["reject"] = 3
            return None, 0, False, stats
        inl_mask = inl.reshape(-1) == 1
        n_inl = int(inl_mask.sum())
        stats["inlier_ratio"] = float(n_inl) / float(max(len(a0), 1))
        M = M.astype(np.float64)
        # ---- 背景覆盖度：内点落在 G×G 网格的多少格里（前景主导 ⇒ 集中 ⇒ 不达标）----
        if n_inl > 0:
            G = self.cover_grid
            xi = np.clip((a0[inl_mask, 0] / max(ww, 1) * G).astype(int), 0, G - 1)
            yi = np.clip((a0[inl_mask, 1] / max(hh, 1) * G).astype(int), 0, G - 1)
            stats["cover_cells"] = int(len(set(zip(xi.tolist(), yi.tolist()))))
            # ---- 内点平均重投影残差（估计尺度下的像素）----
            pred = (a0[inl_mask] @ M[:, :2].T) + M[:, 2]
            stats["residual"] = float(np.mean(np.linalg.norm(pred - a1[inl_mask], axis=1)))
        if n_inl < self.min_inliers:
            stats["reject"] = 7
            return None, n_inl, False, stats
        if self.conf_gate:
            if not (stats["inlier_ratio"] >= self.min_inlier_ratio):
                stats["reject"] = 4
                return None, n_inl, False, stats
            if stats["cover_cells"] < self.min_cover_cells:
                stats["reject"] = 5
                return None, n_inl, False, stats
            if not (stats["residual"] <= self.max_residual_px):
                stats["reject"] = 6
                return None, n_inl, False, stats
        if sx != 1.0 or sy != 1.0:
            M = M.copy()
            M[0, 2] *= sx            # 平移按缩小倍数还原；线性部分（缩放/旋转）不变
            M[1, 2] *= sy
        return M, n_inl, True, stats


def apply_affine(M: np.ndarray, pt: Tuple[float, float]) -> Tuple[float, float]:
    x, y = pt
    return (M[0, 0] * x + M[0, 1] * y + M[0, 2], M[1, 0] * x + M[1, 1] * y + M[1, 2])


def invert_affine(M: np.ndarray) -> np.ndarray:
    A = M[:, :2]
    t = M[:, 2]
    A_inv = np.linalg.inv(A)
    t_inv = -A_inv @ t
    return np.hstack([A_inv, t_inv.reshape(2, 1)])


def affine_scale(M: np.ndarray) -> float:
    return float(math.sqrt(M[0, 0] ** 2 + M[1, 0] ** 2))


# --------------------------------------------------------------------------- #
# 防线 2：惯性系卡尔曼 + 运动门控
# --------------------------------------------------------------------------- #
class InertialKalman:
    """常速度卡尔曼，状态 [cx, cy, vx, vy]。

    「惯性系」实现方式：滤波器状态始终表达在**上一帧坐标系**里；
    每步用 GMC 的 H_{t-1→t} 把预测映射到当前帧去裁图，量测再经 H^{-1} 映回上一帧坐标系做更新，
    更新后用 H 的线性部分把状态（位置 + 速度）前推到当前帧坐标系，供下一帧使用。
    """

    def __init__(self, process_var=1.0, meas_var=4.0):
        self.q = float(process_var)
        self.r = float(meas_var)
        self.x = np.zeros(4, dtype=np.float64)
        self.P = np.diag([10.0, 10.0, 100.0, 100.0]).astype(np.float64)

    def init(self, cx, cy):
        self.x = np.array([cx, cy, 0.0, 0.0], dtype=np.float64)
        self.P = np.diag([10.0, 10.0, 100.0, 100.0]).astype(np.float64)

    def predict(self, dt=1.0):
        F = np.array([[1, 0, dt, 0], [0, 1, 0, dt], [0, 0, 1, 0], [0, 0, 0, 1]], dtype=np.float64)
        self.x = F @ self.x
        self.P = F @ self.P @ F.T + self.q * np.eye(4)
        return self.x[:2].copy()

    def update(self, cx, cy):
        H = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], dtype=np.float64)
        z = np.array([cx, cy], dtype=np.float64)
        y = z - H @ self.x
        S = H @ self.P @ H.T + self.r * np.eye(2)
        K = self.P @ H.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        self.P = (np.eye(4) - K @ H) @ self.P
        return self.x[:2].copy()

    def push_forward(self, M: Optional[np.ndarray]):
        """把状态从「上一帧坐标系」前推到「当前帧坐标系」（位置 + 速度都过线性部分）。"""
        if M is None:
            return
        A = M[:, :2]
        t = M[:, 2]
        self.x[0:2] = A @ self.x[0:2] + t
        self.x[2:4] = A @ self.x[2:4]

    @property
    def pos(self):
        return float(self.x[0]), float(self.x[1])

    @property
    def vel(self):
        return float(self.x[2]), float(self.x[3])


def gaussian_gate(feat_sz: int, cx_cell: float, cy_cell: float, sigma_cells: float, device) -> torch.Tensor:
    yy, xx = np.mgrid[0:feat_sz, 0:feat_sz].astype(np.float32)
    g = np.exp(-((xx - cx_cell) ** 2 + (yy - cy_cell) ** 2) / (2.0 * sigma_cells ** 2))
    return torch.from_numpy(g).to(device).view(1, 1, feat_sz, feat_sz)


def second_peak(resp: torch.Tensor, exclude: int = 2) -> Tuple[float, float]:
    """返回 (p1, p2)：p1 = 全图最大；p2 = 排除最佳峰 (2*exclude+1)^2 邻域后的最大。"""
    flat = resp.flatten()
    n = int(flat.numel())
    side = int(round(math.sqrt(n)))
    idx1 = int(torch.argmax(flat))
    p1 = float(flat[idx1])
    grid = resp.view(side, side).clone()
    iy, ix = divmod(idx1, side)
    y0, y1 = max(0, iy - exclude), min(side, iy + exclude + 1)
    x0, x1 = max(0, ix - exclude), min(side, ix + exclude + 1)
    grid[y0:y1, x0:x1] = -1.0
    p2 = float(grid.max())
    return p1, max(p2, 0.0)


# --------------------------------------------------------------------------- #
# 防线 3：尺度守卫
# --------------------------------------------------------------------------- #
def scale_guard(prev_box, new_box, norm_score: float, alpha: float, rate: float, freeze_thr: float):
    """单帧宽高变化率限幅（±rate，再乘 GMC 的 alpha）；低分冻结宽高。返回 (box, info)。"""
    px, py, pw, ph = prev_box
    nx, ny, nw, nh = new_box
    info = {"scale_clipped_w": False, "scale_clipped_h": False, "size_frozen": False}
    if norm_score < freeze_thr:
        info["size_frozen"] = True
        ncx, ncy = nx + nw / 2.0, ny + nh / 2.0
        nw, nh = pw, ph
        nx, ny = ncx - nw / 2.0, ncy - nh / 2.0
        return [nx, ny, nw, nh], info
    a = alpha if alpha and alpha > 1e-6 else 1.0
    lo_w, hi_w = pw * a * (1.0 - rate), pw * a * (1.0 + rate)
    lo_h, hi_h = ph * a * (1.0 - rate), ph * a * (1.0 + rate)
    cw = min(max(nw, lo_w), hi_w)
    ch = min(max(nh, lo_h), hi_h)
    if abs(cw - nw) > 1e-9:
        info["scale_clipped_w"] = True
    if abs(ch - nh) > 1e-9:
        info["scale_clipped_h"] = True
    ncx, ncy = nx + nw / 2.0, ny + nh / 2.0
    return [ncx - cw / 2.0, ncy - ch / 2.0, cw, ch], info


# --------------------------------------------------------------------------- #
# 防线 4：迟滞状态机
# --------------------------------------------------------------------------- #
TRACK, HOLD, REDETECT = "TRACK", "HOLD", "REDETECT"


class HysteresisStateMachine:
    def __init__(self, cfg: HarnessConfig):
        self.cfg = cfg
        self.state = TRACK
        self.low_count = 0
        self.very_low_count = 0
        self.high_count = 0
        self.frames_in_state = 0
        self.events = []

    def reset(self):
        self.state = TRACK
        self.low_count = self.very_low_count = self.high_count = 0
        self.frames_in_state = 0
        self.cooldown = 0
        self.events = []

    def update(self, norm_score: float, edge: bool, dist_ok: bool = True,
               out_thr: Optional[float] = None, veto: bool = False) -> Tuple[str, bool]:
        """返回 (新状态, 是否发生「重捕」事件)。

        veto=True ⇒ **本帧禁止重捕**（2026-12-10 决策 1/4：候选与初始冻结模板 Z0 的
        余弦相似度不达标 ⇒ 宁可保持 LOST，也不锁到干扰物）。HOLD→REDETECT 的超时路径不受影响。
        """
        c = self.cfg
        prev = self.state
        recaptured = False

        self.low_count = self.low_count + 1 if norm_score < c.hold_in_thr else 0
        self.very_low_count = self.very_low_count + 1 if norm_score < c.redetect_in_thr else 0
        self.high_count = self.high_count + 1 if norm_score >= c.hold_out_thr else 0

        if self.state == TRACK:
            if self.cooldown > 0:
                self.cooldown -= 1
            elif self.very_low_count >= c.redetect_in_frames:
                self.state = REDETECT
            elif self.low_count >= c.hold_in_frames or (edge and c.edge_trigger):
                self.state = HOLD
        elif self.state == HOLD:
            if self.high_count >= c.hold_out_frames and dist_ok and not veto:
                self.state = TRACK
                recaptured = True
            elif self.frames_in_state + 1 >= c.hold_max_frames:
                self.state = REDETECT
        else:  # REDETECT
            thr = out_thr if out_thr is not None else c.redetect_out_thr
            if self.high_count >= c.hold_out_frames and norm_score >= thr and dist_ok and not veto:
                self.state = TRACK
                recaptured = True

        if self.state != prev:
            self.events.append((prev, self.state))
            self.frames_in_state = 0
            if self.state == TRACK:
                self.low_count = self.very_low_count = 0
                self.cooldown = c.retrack_cooldown
        else:
            self.frames_in_state += 1
        return self.state, recaptured


# --------------------------------------------------------------------------- #
# Wrapper
# --------------------------------------------------------------------------- #
class DetectorClient:
    """持久化检测器子进程（JSON lines over stdin/stdout）。

    检测器（ultralytics yolov8s）**不在 track env 里**，所以用子进程而不是 import；
    只做**推理**。任何错误都直接抛 —— **不许静默降级回 grid**（否则 A6 与 A3 的差别会被悄悄抹掉）。
    """

    def __init__(self, cfg: HarnessConfig):
        self.cfg = cfg
        self.proc = None
        self.tmpdir = None
        self.calls = 0

    def _ensure(self):
        if self.proc is not None and self.proc.poll() is None:
            return
        import subprocess
        import tempfile
        for path, what in ((self.cfg.detector_worker, "worker"),
                           (self.cfg.detector_python, "python"),
                           (self.cfg.detector_weights, "权重")):
            if not os.path.isfile(path):
                raise RuntimeError(f"检测器 {what} 不存在: {path}")
        self.tmpdir = tempfile.mkdtemp(prefix="gimbal_det_")
        cmd = [self.cfg.detector_python, self.cfg.detector_worker,
               "--weights", self.cfg.detector_weights,
               "--device", str(self.cfg.detector_device),
               "--imgsz", str(int(self.cfg.detector_imgsz))]
        env = dict(os.environ)                      # 继承 CUDA_VISIBLE_DEVICES ⇒ 与臂同卡
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, bufsize=1, env=env)
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("检测器 worker 启动失败（无 ready 行）")
        msg = json.loads(line)
        if not msg.get("ready"):
            raise RuntimeError(f"检测器 worker 未就绪: {msg}")

    def detect(self, image, conf, max_cands, class_filter):
        self._ensure()
        path = os.path.join(self.tmpdir, f"f{self.calls:06d}.jpg")
        self.calls += 1
        cv2.imwrite(path, image, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        req = {"image": path, "conf": float(conf), "max": int(max_cands),
               "classes": [c.strip() for c in (class_filter or "").split(",") if c.strip()]}
        self.proc.stdin.write(json.dumps(req) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        try:
            os.remove(path)
        except OSError:
            pass
        if not line:
            raise RuntimeError("检测器 worker 无响应（可能已退出）")
        msg = json.loads(line)
        if not msg.get("ok"):
            raise RuntimeError(f"检测器推理失败: {msg.get('error')}")
        return msg["boxes"]

    def close(self):
        try:
            if self.proc is not None and self.proc.poll() is None:
                self.proc.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
                self.proc.stdin.flush()
                self.proc.wait(timeout=10)
        except Exception:
            pass


class GimbalTrackerWrapper:
    """把上游 tracker（ORTrack / AVTrack 系）包成带状态的外层控制环。

    只调用上游的 ``preprocessor`` / ``network.forward`` / ``box_head.cal_bbox`` / ``output_window`` /
    ``z_dict1`` / ``params``，**不改上游文件、不改网络前向**。
    """

    def __init__(self, tracker, cfg: HarnessConfig):
        self.t = tracker
        self.cfg = cfg
        self.gmc = GlobalMotionCompensator(cfg.gmc_max_corners, cfg.gmc_quality,
                                          cfg.gmc_min_distance, cfg.gmc_ransac_thr, cfg.gmc_min_inliers,
                                          conf_gate=cfg.gmc_conf_gate,
                                          min_inlier_ratio=cfg.gmc_min_inlier_ratio,
                                          cover_grid=cfg.gmc_cover_grid,
                                          min_cover_cells=cfg.gmc_min_cover_cells,
                                          max_residual_px=cfg.gmc_max_residual_px,
                                          target_size=cfg.gmc_target_size,
                                          exclude_target=cfg.gmc_exclude_target,
                                          exclude_margin=cfg.gmc_exclude_margin)
        self.gmc.downscale = max(1, int(cfg.gmc_downscale))
        self.gmc2 = None                         # 两段式 GMC 的第二段估计器（惰性创建；仅 gmc_two_stage=True 时用）
        self.kf = InertialKalman(cfg.kalman_process_var, cfg.kalman_meas_var)
        self.sm = HysteresisStateMachine(cfg)
        self.state = None
        self.anchor = None                      # 最近一次 TRACK 态的框（HOLD/REDETECT 期间的裁剪锚点）
        self.prev_image = None
        self.frame_idx = 0
        self.ambiguous_streak = 0
        self.frozen_streak = 0
        self.last_norm_score = float("nan")
        self.last_size = None
        self.last_rebuild_frame = -10 ** 9
        self.det = None                         # DetectorClient（惰性创建；只有 detector 模式才会起子进程）
        self.z0_tensors = None                  # **初始冻结模板 Z0**（决策 1/4：重捕外观校验的基准）
        self.z0_reject_streak = 0
        # ---- 第十一波：第二模板 T1 的模板库（规格 docs/26 §3.1）----
        self.z2_tensors = None                  # T1 模板张量（None = 尚未建立 ⇒ 本帧只有 T0 一路）
        self.z2_src_frame = -1                  # T1 来源帧号
        self.z2_src_score = float("nan")        # T1 来源帧的 tta_s0
        self.z2_pending = None                  # 标定窗口内的候选 (tensors, frame, score)

    # ---- 上游 import（延迟到实例化后，避免 import 副作用） ----
    def _imports(self):
        from lib.train.data.processing_utils import sample_target  # noqa: WPS433
        from lib.utils.box_ops import clip_box  # noqa: WPS433
        return sample_target, clip_box

    def initialize(self, image, init_bbox):
        sample_target, clip_box = self._imports()
        bbox = [float(v) for v in init_bbox]
        self.t.initialize(image, {"init_bbox": bbox})
        if self.cfg.recapture_z0_gate:
            # 🔴 抓一份**初始**模板张量：模板重建（默认关）也不会改掉这份基准
            self.z0_tensors = self.t.z_dict1.tensors.clone()
        self.state = list(bbox)
        self.anchor = list(bbox)
        self.last_size = (bbox[2], bbox[3])
        self.prev_image = image.copy() if self.cfg.gmc else None
        cx, cy = bbox[0] + bbox[2] / 2.0, bbox[1] + bbox[3] / 2.0
        self.kf.init(cx, cy)
        self.sm.reset()
        self.frame_idx = 0
        self.ambiguous_streak = 0
        self.z2_tensors = None
        self.z2_src_frame = -1
        self.z2_src_score = float("nan")
        self.z2_pending = None
        return {"target_bbox": list(bbox), "diag": self._diag_stub()}

    def _diag_stub(self):
        return {
            "frame": 0, "state": TRACK, "output": 1, "factor": self.cfg.track_factor,
            "gmc_valid": 0, "gmc_inliers": 0, "gmc_dx": 0.0, "gmc_dy": 0.0, "alpha": 1.0,
            "gmc_inlier_ratio": float("nan"), "gmc_cover_cells": 0,
            "gmc_residual": float("nan"), "gmc_reject": 0,
            "gmc_excl": 0,
            "norm_score": float("nan"), "best_score": float("nan"), "window_at_peak": float("nan"),
            "prob_max": float("nan"), "p1": float("nan"), "p2": float("nan"), "uniqueness": float("nan"),
            "ambiguous": 0, "size_frozen": 0, "scale_clipped_w": 0, "scale_clipped_h": 0,
            "freeze_streak": 0, "size_relaxed": 0, "gmc_fallback": 0, "gmc_skip": 0,
            "edge": 0, "recaptured": 0, "template_rebuilt": 0, "kf_cx": float("nan"), "kf_cy": float("nan"),
            "crop_cx": float("nan"), "crop_cy": float("nan"), "crop_sz": float("nan"),
            "dist_to_pred": float("nan"), "dist_ok": 1,
            "scales_tried": 1,
            "global_search": 0, "grid_tiles": 0, "is_global_candidate": 0,
            "state_used": TRACK,
            "det_ran": 0, "det_boxes": 0, "det_used": 0, "det_rejected": 0,
            "det_conf": float("nan"), "det_cls": "",
            "z0_sim": float("nan"), "z0_veto": 0,
            # ---- 两段式 GMC（第十波 B）逐段诊断；单级路径恒为 0 ----
            "gmc_two_stage": int(bool(self.cfg.gmc_two_stage)),
            "gmc_s1_valid": 0, "gmc_s1_reject": 0, "gmc_s1_dx": 0.0, "gmc_s1_dy": 0.0,
            "gmc_s2_ran": 0, "gmc_s2_valid": 0, "gmc_s2_reject": 0,
            "gmc_s2_dx": 0.0, "gmc_s2_dy": 0.0, "gmc_s2_used": 0, "gmc_ts_fallback": 0,
            # ---- 第十一波 TTA 诊断（tta_mode=none 时为常量）----
            "tta_mode": str(self.cfg.tta_mode), "tta_paths": 1,
            "tta_s0": float("nan"), "tta_s1": float("nan"), "tta_sf": float("nan"),
            "tta_peak_s0": float("nan"), "tta_peak_fused": float("nan"),
            "tta_z2_frame": -1, "tta_z2_score": float("nan"), "tta_z2_set": 0,
            "tta_iou01": float("nan"), "tta_fused": 0, "tta_flip_corr0": float("nan"),
        }

    def _gmc_two_stage(self, image, prev_box):
        """两段式 GMC（第十波 B，规格见 docs/23）。返回 (M, inliers, valid, stats, ts)。

        第一段：现有估计器临时 ``downscale=2`` 估粗运动 ``M1``；
        第二段：把上一帧按 ``M1`` 对齐到当前帧后，在**全分辨率**上估残差 ``M2``
        （强制置信门控 + 目标框排除，LK 窗口 / 层数收紧）；
        ``M2`` 有效且 ``|d2| ≤ gmc_two_stage_max_residual_px`` ⇒ ``M = M2 ∘ M1``；
        否则丢弃第二段，**回退现有全分辨率单级 GMC**（第一段被拒且策略为 ``none`` 时不做 GMC）。
        """
        cfg = self.cfg
        prev = self.prev_image
        H, W = image.shape[:2]
        ts = {"s1_valid": 0, "s1_reject": 0, "s1_dx": 0.0, "s1_dy": 0.0,
              "s2_ran": 0, "s2_valid": 0, "s2_reject": 0, "s2_dx": 0.0, "s2_dy": 0.0,
              "s2_used": 0, "fallback": 0}
        ex1 = prev_box if cfg.gmc_exclude_target else None
        ds_save = self.gmc.downscale
        self.gmc.downscale = 2
        try:
            M1, _inl1, ok1, st1 = self.gmc.estimate(prev, image, exclude_box=ex1)
        finally:
            self.gmc.downscale = ds_save
        ts["s1_reject"] = int(st1.get("reject", 0))
        if ok1 and M1 is not None:
            ts["s1_valid"] = 1
            pcx, pcy = prev_box[0] + prev_box[2] / 2.0, prev_box[1] + prev_box[3] / 2.0
            mx, my = apply_affine(M1, (pcx, pcy))
            ts["s1_dx"], ts["s1_dy"] = float(mx - pcx), float(my - pcy)
            if self.gmc2 is None:
                self.gmc2 = GlobalMotionCompensator(
                    cfg.gmc_max_corners, cfg.gmc_quality, cfg.gmc_min_distance, cfg.gmc_ransac_thr,
                    cfg.gmc_min_inliers, conf_gate=True,
                    min_inlier_ratio=cfg.gmc_min_inlier_ratio, cover_grid=cfg.gmc_cover_grid,
                    min_cover_cells=cfg.gmc_min_cover_cells, max_residual_px=cfg.gmc_max_residual_px,
                    target_size=(), exclude_target=True, exclude_margin=cfg.gmc_exclude_margin)
                self.gmc2.downscale = 1
            ts["s2_ran"] = 1
            warped = cv2.warpAffine(prev, M1, (W, H), flags=cv2.INTER_LINEAR,
                                    borderMode=cv2.BORDER_REPLICATE)
            ex2 = (mx - prev_box[2] / 2.0, my - prev_box[3] / 2.0, prev_box[2], prev_box[3])
            wn = max(3, int(cfg.gmc_two_stage_win))
            M2, inl2, ok2, st2 = self.gmc2.estimate(
                warped, image, exclude_box=ex2, win_size=(wn, wn),
                max_level=int(cfg.gmc_two_stage_max_level))
            ts["s2_reject"] = int(st2.get("reject", 0))
            if ok2 and M2 is not None:
                ts["s2_valid"] = 1
                ts["s2_dx"], ts["s2_dy"] = float(M2[0, 2]), float(M2[1, 2])
                if math.hypot(ts["s2_dx"], ts["s2_dy"]) <= float(cfg.gmc_two_stage_max_residual_px):
                    M = np.zeros((2, 3), dtype=np.float64)
                    M[:, :2] = M2[:, :2] @ M1[:, :2]
                    M[:, 2] = M2[:, :2] @ M1[:, 2] + M2[:, 2]
                    ts["s2_used"] = 1
                    return M, int(inl2), True, st2, ts
        if (not ts["s1_valid"]) and cfg.gmc_two_stage_reject_policy == "none":
            return None, 0, False, st1, ts
        ts["fallback"] = 1
        M, inl, ok, st = self.gmc.estimate(prev, image, exclude_box=ex1)
        return M, inl, ok, st, ts

    # ------------------------------------------------------------------ #
    def _forward_once(self, image, crop_cx, crop_cy, pw, ph, factor, kf_cx, kf_cy, H, W):
        """一次「裁剪 → 前向 → 峰值诊断 → 解码」。**不改网络前向**。"""
        cfg = self.cfg
        sample_target, clip_box = self._imports()
        search_size = int(self.t.params.search_size)
        crop_bb = [crop_cx - pw / 2.0, crop_cy - ph / 2.0, pw, ph]
        x_patch, resize_factor, att_mask = sample_target(image, crop_bb, factor, output_sz=search_size)
        crop_sz = search_size / float(resize_factor)
        search = self.t.preprocessor.process(x_patch, att_mask)
        with torch.no_grad():
            out_dict = self.t.network.forward(template=self.t.z_dict1.tensors,
                                              search=search.tensors,
                                              is_distill=self.t.is_distill)
        if isinstance(out_dict, dict):
            score_map, size_map, offset_map = out_dict["score_map"], out_dict["size_map"], out_dict["offset_map"]
        else:
            score_map, size_map, offset_map = out_dict[1], out_dict[2], out_dict[3]

        # ---------- 第十一波：响应图级 TTA 融合（规格 docs/26 §3.2/§3.3）----------
        # 位置 = 主前向之后、`response = output_window * score_map` 之前；
        # tta_mode == "none" 时本段**一行不执行**（既有路径逐字不变）。
        tta_mode = cfg.tta_mode
        tta_k = 1
        tta_s0 = tta_s1 = tta_sf = float("nan")
        tta_peak_s0 = tta_peak_fused = float("nan")
        tta_iou01 = tta_flip_corr0 = float("nan")   # 第十二波 diag（docs/28 §4）
        tta_fused = 0
        tta_maps = None                      # [s0, s1, sf]：各路**未融合** score_map（峰值处取分数用）
        if tta_mode != "none":
            tta_peak_s0 = float(score_map.max())
            tta_maps = [score_map, None, None]
            acc_s, acc_sz, acc_off = score_map.clone(), size_map.clone(), offset_map.clone()
            with torch.no_grad():
                if (tta_mode in ("dual_static", "dual_refresh", "dual_flip", "dual_gated", "dual_flip_aligned")
                        and self.z2_tensors is not None):
                    o2 = self.t.network.forward(template=self.z2_tensors, search=search.tensors,
                                                is_distill=self.t.is_distill)
                    if isinstance(o2, dict):
                        s1, sz1, off1 = o2["score_map"], o2["size_map"], o2["offset_map"]
                    else:
                        s1, sz1, off1 = o2[1], o2[2], o2[3]
                    tta_maps[1] = s1
                    fuse1 = True
                    if tta_mode == "dual_gated":
                        # 第十二波（docs/28 §2.3）：两路各自解码（**不加运动门控**），IoU ≥ tta_gate_iou 才融合；
                        # 否则只用 T0 的三张图（T1 前向照跑、结果丢弃，但 tta_s1 仍记入 diag）。
                        b0 = self.t.network.box_head.cal_bbox(self.t.output_window * score_map,
                                                              size_map, offset_map).view(-1, 4)[0].tolist()
                        b1 = self.t.network.box_head.cal_bbox(self.t.output_window * s1,
                                                              sz1, off1).view(-1, 4)[0].tolist()
                        tta_iou01 = _iou_xywh(b0, b1)
                        fuse1 = tta_iou01 >= float(cfg.tta_gate_iou)
                    if fuse1:
                        acc_s += s1
                        acc_sz += sz1
                        acc_off += off1
                        tta_k += 1
                if tta_mode in ("flip", "dual_flip", "flip_aligned", "dual_flip_aligned"):
                    of = self.t.network.forward(template=self.t.z_dict1.tensors.flip(-1),
                                                search=search.tensors.flip(-1),
                                                is_distill=self.t.is_distill)
                    if isinstance(of, dict):
                        sf, szf, offf = of["score_map"], of["size_map"], of["offset_map"]
                    else:
                        sf, szf, offf = of[1], of[2], of[3]
                    if tta_mode in ("flip_aligned", "dual_flip_aligned"):
                        # 第十二波（docs/28 §2.1）：翻回 + x 方向 roll +1 格对齐（第十一波的 1 格错位）
                        sf, szf, offf = flip_back_aligned(sf, szf, offf)
                        tta_flip_corr0 = _map_corr(score_map, sf)
                    else:
                        sf = sf.flip(-1)                     # 沿宽度维翻回，与原响应图同坐标
                        szf = szf.flip(-1)
                        offf = offf.flip(-1).clone()
                        offf[:, 0] = -offf[:, 0]             # cal_bbox：offset 通道 0 = x 偏移 ⇒ 翻回后取负
                    acc_s += sf
                    acc_sz += szf
                    acc_off += offf
                    tta_maps[2] = sf
                    tta_k += 1
            if tta_k > 1:
                score_map = acc_s / float(tta_k)
                size_map = acc_sz / float(tta_k)
                offset_map = acc_off / float(tta_k)
            tta_fused = int(tta_k > 1)
            tta_peak_fused = float(score_map.max())
        response = self.t.output_window * score_map

        resp_used = response
        if cfg.motion_gate:
            feat_sz = int(response.shape[-1])
            gate_cx = (kf_cx - (crop_cx - crop_sz / 2.0)) / crop_sz * feat_sz
            gate_cy = (kf_cy - (crop_cy - crop_sz / 2.0)) / crop_sz * feat_sz
            gate = gaussian_gate(feat_sz, gate_cx, gate_cy, cfg.gate_sigma_cells, response.device)
            resp_used = response * gate

        p1, p2 = second_peak(resp_used, cfg.second_peak_exclude)
        uniq = (p2 / p1) if p1 > 1e-12 else float("nan")
        idx1 = int(torch.argmax(resp_used.flatten()))
        norm_score = float(score_map.flatten()[idx1])          # 位置归一化分数（**唯一判据**）
        if tta_maps is not None:
            tta_s0 = float(tta_maps[0].flatten()[idx1])         # T0 路**未融合**分数（docs/26 §3.3）
            if tta_maps[1] is not None:
                tta_s1 = float(tta_maps[1].flatten()[idx1])
            if tta_maps[2] is not None:
                tta_sf = float(tta_maps[2].flatten()[idx1])
        best_score = float(response.flatten()[idx1])           # 仅审计用
        win_at_peak = float(self.t.output_window.flatten()[idx1])
        prob_max = float(score_map.max())

        boxes = self.t.network.box_head.cal_bbox(resp_used, size_map, offset_map).view(-1, 4)
        pred_box = (boxes.mean(dim=0) * search_size / resize_factor).tolist()
        half_side = 0.5 * search_size / float(resize_factor)
        cx_real = pred_box[0] + (crop_cx - half_side)
        cy_real = pred_box[1] + (crop_cy - half_side)
        raw_box = clip_box([cx_real - 0.5 * pred_box[2], cy_real - 0.5 * pred_box[3],
                            pred_box[2], pred_box[3]], H, W, margin=10)
        return {
            "raw_box": raw_box, "norm_score": norm_score, "best_score": best_score,
            "window_at_peak": win_at_peak, "prob_max": prob_max, "p1": p1, "p2": p2,
            "uniqueness": uniq, "crop_sz": crop_sz, "factor": float(factor),
            "tta_paths": int(tta_k), "tta_s0": tta_s0, "tta_s1": tta_s1, "tta_sf": tta_sf,
            "tta_peak_s0": tta_peak_s0, "tta_peak_fused": tta_peak_fused,
            "tta_iou01": tta_iou01, "tta_fused": int(tta_fused), "tta_flip_corr0": tta_flip_corr0,
        }

    # ------------------------------------------------------------------ #
    def _grid_search(self, image, pw, ph, H, W):
        """大尺度滑窗重检：按目标自身尺度铺 tile，每个 tile 跑一次 search 图，取 norm_score 最高者。"""
        cfg = self.cfg
        factor = float(cfg.track_factor)          # 用训练尺度（4.0），避免分布漂移
        s = math.sqrt(max(pw * ph, 1e-6))
        S = factor * s
        need_nx = max(1, int(math.ceil(W / S)))
        need_ny = max(1, int(math.ceil(H / S)))
        max_n = max(1, int(math.sqrt(max(1, cfg.grid_max_tiles))))
        nx, ny = min(need_nx, max_n), min(need_ny, max_n)
        cands = []
        for iy in range(ny):
            for ix in range(nx):
                cx = (ix + 0.5) * W / nx
                cy = (iy + 0.5) * H / ny
                c = self._forward_once(image, cx, cy, pw, ph, factor, cx, cy, H, W)
                c["grid_tile"] = (ix, iy)
                c["is_global"] = True
                cands.append(c)
        return cands, {"grid_nx": nx, "grid_ny": ny, "grid_need": (need_nx, need_ny), "grid_tiles": len(cands)}

    # ------------------------------------------------------------------ #
    def _detector_search(self, image, pw, ph, kf_cx, kf_cy, H, W):
        """路径 C：外部检测器出候选 → 逐候选跑一次 search 图取 ``norm_score``。

        - 外观相似度 = 该候选处 search 图的 ``norm_score``（与 grid **同一口径**，不引入新判据）
        - 运动一致性 = 候选中心距惯性卡尔曼预测 ≤ ``detector_motion_gate_px``（🟡）
        - 候选尺度夹在锚点尺度的 ``detector_scale_clamp`` 倍内（防推理端分布漂移）
        """
        cfg = self.cfg
        if self.det is None:
            self.det = DetectorClient(cfg)
        boxes = self.det.detect(image, cfg.detector_conf_thr, cfg.detector_max_cands,
                                cfg.detector_class_filter)
        factor = float(cfg.track_factor)          # 与 grid 一致：用训练尺度 4.0
        lo, hi = cfg.detector_scale_clamp
        cands, used, rejected = [], 0, 0
        lock = [c.strip() for c in str(cfg.recapture_class_lock).split(",") if c.strip()]
        for b in boxes:
            x1, y1, x2, y2, conf, cls_name = float(b[0]), float(b[1]), float(b[2]), float(b[3]), float(b[4]), str(b[5])
            # 决策 4① 类别一致性锁：初始框是 person 就只接受 person 候选（只有业务检测器可用）
            if lock and cls_name not in lock:
                rejected += 1
                continue
            cx, cy = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
            bw, bh = max(1.0, x2 - x1), max(1.0, y2 - y1)
            cw = min(max(bw, lo * pw), hi * pw)
            ch = min(max(bh, lo * ph), hi * ph)
            dist = float(math.hypot(cx - kf_cx, cy - kf_cy))
            if dist > cfg.detector_motion_gate_px:
                rejected += 1
                continue
            c = self._forward_once(image, cx, cy, cw, ch, factor, cx, cy, H, W)
            c["is_global"] = True
            c["det"] = {"conf": conf, "cls": cls_name, "dist": dist,
                        "box": [x1, y1, x2, y2]}
            cands.append(c)
            used += 1
        return cands, {"det_boxes": len(boxes), "det_used": used, "det_rejected": rejected}

    def close(self):
        if self.det is not None:
            self.det.close()

    # ------------------------------------------------------------------ #
    def _z0_sim(self, image, box):
        """候选框与**初始冻结模板 Z0** 的外观相似度（余弦，∈[-1,1]）。

        只调用上游 ``network.backbone(z=..., x=...)``（与 ``network.forward`` 同一个模块），
        **不改上游文件、不改网络前向、不加新权重**；代价 = 1 次 backbone 前向（仅在非 TRACK 态的重捕尝试帧上跑）。
        口径：取融合后特征的**模板段**（Z0）与**搜索段**（候选）各自 token 均值，做 L2 归一化后点积。
        """
        sample_target, _ = self._imports()
        search_size = int(self.t.params.search_size)
        x_patch, _rf, x_mask = sample_target(image, [float(v) for v in box], float(self.cfg.track_factor),
                                            output_sz=search_size)
        search = self.t.preprocessor.process(x_patch, x_mask).tensors
        with torch.no_grad():
            out = self.t.network.backbone(z=self.z0_tensors, x=search)
        x = out[0] if isinstance(out, (tuple, list)) else out
        if isinstance(x, list):
            x = x[-1]
        net = self.t.network
        tpl = x[:, :int(net.feat_len_t)]
        cand = x[:, -int(net.feat_len_s):]
        a = torch.nn.functional.normalize(tpl.mean(dim=1).flatten(), dim=0)
        b = torch.nn.functional.normalize(cand.mean(dim=1).flatten(), dim=0)
        return float((a * b).sum())

    # ------------------------------------------------------------------ #
    def track(self, image):
        cfg = self.cfg
        sample_target, clip_box = self._imports()
        H, W = image.shape[:2]
        self.frame_idx += 1

        # ---------- 0) passthrough：直接调上游（baseline / R1 对照） ----------
        if cfg.passthrough:
            prev_box = list(self.state)
            out = self.t.track(image)
            box = out["target_bbox"] if isinstance(out, dict) else out
            pw, ph = prev_box[2], prev_box[3]
            fac = float(self.t.params.search_factor)
            crop_sz = float(math.ceil(math.sqrt(max(pw * ph, 1e-6)) * fac))
            crop_cx = prev_box[0] + pw / 2.0
            crop_cy = prev_box[1] + ph / 2.0
            self.state = [float(v) for v in box]
            d = self._diag_stub()
            d.update({"frame": self.frame_idx, "factor": fac,
                      "state_used": TRACK,
                      "crop_cx": float(crop_cx), "crop_cy": float(crop_cy), "crop_sz": crop_sz,
                      "dist_to_pred": 0.0, "dist_ok": 1})
            return {"target_bbox": list(self.state), "coast_box": list(self.state), "output": 1, "diag": d}

        prev_box = list(self.anchor)            # 裁剪与尺度守卫一律以「最近 TRACK 框」为锚
        pw, ph = prev_box[2], prev_box[3]
        prev_cx, prev_cy = prev_box[0] + pw / 2.0, prev_box[1] + ph / 2.0

        # ---------- 1) GMC（原始帧、裁剪之前） ----------
        M, inl, gmc_valid = None, 0, False
        gmc_skip = 0
        gmc_stats = {"n_pts": 0, "n_good": 0, "inlier_ratio": float("nan"),
                     "cover_cells": 0, "residual": float("nan"), "reject": 0}
        ts_info = None                          # 两段式 GMC 逐段诊断（仅 cfg.gmc_two_stage=True 时非 None）
        if cfg.gmc and self.prev_image is not None:
            if (cfg.gmc_only_when_low_score and self.last_norm_score == self.last_norm_score
                    and self.last_norm_score >= cfg.gmc_low_score_thr):
                M, inl, gmc_valid = None, 0, False
                gmc_stats = {"n_pts": 0, "n_good": 0, "inlier_ratio": float("nan"),
                             "cover_cells": 0, "residual": float("nan"), "reject": 9, "n_excl": 0}
                gmc_skip = 1
            else:
                if cfg.gmc_two_stage:
                    # 第十波 B：两段式 GMC（规格 docs/23）。⛔ False 时下面的单级调用与改动前逐字相同。
                    M, inl, gmc_valid, gmc_stats, ts_info = self._gmc_two_stage(image, prev_box)
                else:
                    M, inl, gmc_valid, gmc_stats = self.gmc.estimate(
                        self.prev_image, image,
                        exclude_box=(prev_box if cfg.gmc_exclude_target else None))
        if cfg.gmc:
            self.prev_image = image.copy()
        alpha = affine_scale(M) if (M is not None and gmc_valid) else 1.0
        gmc_dx = gmc_dy = 0.0
        if M is not None and gmc_valid:
            mapped_cx, mapped_cy = apply_affine(M, (prev_cx, prev_cy))
            gmc_dx, gmc_dy = mapped_cx - prev_cx, mapped_cy - prev_cy
        else:
            mapped_cx, mapped_cy = prev_cx, prev_cy

        # ---------- 2) 惯性系卡尔曼 ----------
        kf_cx, kf_cy = mapped_cx, mapped_cy
        if cfg.kalman:
            pred_prev = self.kf.predict()            # 上一帧坐标系里的预测
            if M is not None and gmc_valid:
                kf_cx, kf_cy = apply_affine(M, (float(pred_prev[0]), float(pred_prev[1])))
            else:
                kf_cx, kf_cy = float(pred_prev[0]), float(pred_prev[1])

        # ---------- 3) 状态机决定 factor ----------
        st_before = self.sm.state
        if not cfg.state_machine:
            factor = cfg.track_factor
        elif st_before == TRACK:
            factor = cfg.track_factor
        elif st_before == HOLD:
            factor = cfg.hold_factor
        else:
            factor = cfg.redetect_factor
        zoom_event = 0
        if cfg.dynamic_factor_on_zoom and st_before == TRACK and abs(alpha - 1.0) > cfg.zoom_event_thr:
            factor = cfg.zoom_factor
            zoom_event = 1

        # ---------- 4~8) 裁剪 + 前向 + 解码（REDETECT 态多尺度：多跑一次 search 图） ----------
        crop_cx, crop_cy = mapped_cx, mapped_cy
        search_size = int(self.t.params.search_size)
        cand_factors = [float(factor)]
        if cfg.state_machine and st_before == REDETECT and len(cfg.redetect_factors) > 1:
            cand_factors = [float(f) for f in cfg.redetect_factors]
        cands = [self._forward_once(image, crop_cx, crop_cy, pw, ph, cf, kf_cx, kf_cy, H, W)
                 for cf in cand_factors]
        gmc_fallback = 0
        if (cfg.gmc_fallback_on_score_drop and M is not None and gmc_valid
                and self.last_norm_score == self.last_norm_score):
            best_now = max((c["norm_score"] for c in cands
                            if c["norm_score"] == c["norm_score"]), default=float("nan"))
            if best_now == best_now and best_now < cfg.gmc_fallback_ratio * self.last_norm_score:
                alt = self._forward_once(image, prev_cx, prev_cy, pw, ph, float(factor),
                                         kf_cx, kf_cy, H, W)
                cands = cands + [alt]
                gmc_fallback = 1
        grid_info = None
        det_info = None
        if (cfg.state_machine and st_before == REDETECT
                and self.sm.frames_in_state + 1 >= cfg.redetect_global_after):
            if cfg.redetect_global_mode == "grid":
                gcands, grid_info = self._grid_search(image, pw, ph, H, W)
                cands = cands + gcands
            elif cfg.redetect_global_mode == "detector":
                dcands, det_info = self._detector_search(image, pw, ph, kf_cx, kf_cy, H, W)
                cands = cands + dcands
        best_c = max(cands, key=lambda c: (c["norm_score"] if c["norm_score"] == c["norm_score"] else -1.0))
        raw_box = best_c["raw_box"]
        norm_score = best_c["norm_score"]
        self.last_norm_score = float(norm_score) if norm_score == norm_score else float("nan")
        best_score = best_c["best_score"]
        win_at_peak = best_c["window_at_peak"]
        prob_max = best_c["prob_max"]
        p1, p2 = best_c["p1"], best_c["p2"]
        uniq = best_c["uniqueness"]
        crop_sz = best_c["crop_sz"]
        factor = best_c["factor"]

        # ---------- 9) 尺度守卫（非 TRACK 态强制沿用锚点尺寸） ----------
        sg_info = {"scale_clipped_w": False, "scale_clipped_h": False, "size_frozen": False,
                   "freeze_streak": int(self.frozen_streak), "size_relaxed": 0}
        box = list(raw_box)
        if self.sm.state != TRACK and cfg.state_machine:
            ncx, ncy = box[0] + box[2] / 2.0, box[1] + box[3] / 2.0
            if cfg.nontrack_size_relax > 0:
                r = float(cfg.nontrack_size_relax)
                cw = min(max(box[2], pw * (1.0 - r)), pw * (1.0 + r))
                ch = min(max(box[3], ph * (1.0 - r)), ph * (1.0 + r))
                sg_info["size_relaxed"] = int(abs(cw - box[2]) > 1e-9 or abs(ch - box[3]) > 1e-9)
                box = [ncx - cw / 2.0, ncy - ch / 2.0, cw, ch]
            else:
                box = [ncx - pw / 2.0, ncy - ph / 2.0, pw, ph]
                sg_info["size_frozen"] = True
        elif cfg.scale_guard:
            freeze_thr = cfg.low_score_freeze_thr
            if cfg.scale_freeze_max_frames > 0 and self.frozen_streak >= int(cfg.scale_freeze_max_frames):
                freeze_thr = -1.0          # 连续冻结达上限 ⇒ 本帧放行（仍受 scale_rate 限幅）
            box, sg_info = scale_guard(prev_box, raw_box, norm_score, alpha,
                                       cfg.scale_rate, freeze_thr)
            self.frozen_streak = (self.frozen_streak + 1) if sg_info["size_frozen"] else 0
            sg_info["freeze_streak"] = int(self.frozen_streak)

        # ---------- 10) 触边判据 ----------
        bcx, bcy = box[0] + box[2] / 2.0, box[1] + box[3] / 2.0
        margin = cfg.edge_margin_frac * crop_sz
        edge = bool(bcx < margin or bcy < margin or bcx > W - margin or bcy > H - margin)

        # ---------- 11) 状态机 ----------
        recaptured = False
        state = TRACK
        dist_kf = float(math.hypot(bcx - kf_cx, bcy - kf_cy))
        dist_anchor = float(math.hypot(bcx - mapped_cx, bcy - mapped_cy))
        dist = min(dist_kf, dist_anchor)
        is_global = bool(best_c.get("is_global", False))
        dist_ok = bool(dist <= (cfg.global_recapture_dist if is_global else cfg.recapture_dist))
        # ---------- 11b) 重捕外观校验：候选 vs 初始冻结模板 Z0（决策 1/4）----------
        z0_sim = float("nan")
        z0_veto = False
        if cfg.recapture_z0_gate and st_before != TRACK and self.z0_tensors is not None:
            try:
                z0_sim = self._z0_sim(image, best_c["raw_box"])
            except Exception:
                z0_sim = float("nan")
            z0_veto = not (z0_sim == z0_sim and z0_sim >= cfg.recapture_z0_sim_thr)
            if z0_veto:
                self.z0_reject_streak += 1

        if cfg.state_machine:
            out_thr = cfg.global_out_thr if is_global else cfg.redetect_out_thr
            state, recaptured = self.sm.update(norm_score, edge, dist_ok, out_thr, veto=z0_veto)

        # ---------- 12) 双峰竞争：冻结（不更新卡尔曼量测） ----------
        ambiguous = 0
        if cfg.motion_gate and uniq == uniq and uniq > cfg.bimodal_thr:
            ambiguous = 1
            self.ambiguous_streak += 1
        else:
            self.ambiguous_streak = 0

        # ---------- 13) 卡尔曼更新（惯性系） ----------
        if cfg.kalman and (state == TRACK or not cfg.state_machine):
            meas_cur = (box[0] + box[2] / 2.0, box[1] + box[3] / 2.0)
            if M is not None and gmc_valid:
                Minv = invert_affine(M)
                meas_prev = apply_affine(Minv, meas_cur)     # 映回上一帧坐标系
            else:
                meas_prev = meas_cur
            if ambiguous and self.ambiguous_streak <= cfg.bimodal_max_freeze:
                pass                                       # 冻结：不接受量测，靠惯性滑过
            else:
                self.kf.update(float(meas_prev[0]), float(meas_prev[1]))
            if M is not None and gmc_valid:
                self.kf.push_forward(M)                    # 状态前推到当前帧坐标系
            kf_cx, kf_cy = self.kf.pos
        elif cfg.kalman:
            # HOLD / REDETECT：**不接受量测**，只做预测 + GMC 前推（靠惯性滑过）
            if M is not None and gmc_valid:
                self.kf.push_forward(M)
            kf_cx, kf_cy = self.kf.pos

        # ---------- 14) 输出策略 ----------
        # 非 TRACK 态：候选够可信就更新锚点（防锚点僵死导致「目标已走远、搜索窗还在原地」）
        if state != TRACK and norm_score >= cfg.anchor_follow_thr and (state == REDETECT or cfg.anchor_follow_in_hold):
            acx, acy = box[0] + box[2] / 2.0, box[1] + box[3] / 2.0
            self.anchor = [acx - pw / 2.0, acy - ph / 2.0, pw, ph]
        if state == TRACK:
            out_box = list(box)
            output = 1
            self.state = list(box)
            self.anchor = list(box)
            self.last_size = (box[2], box[3])
        else:
            if cfg.coast_mode == "kalman":
                lw, lh = self.last_size
                coast = [kf_cx - lw / 2.0, kf_cy - lh / 2.0, lw, lh]
            else:  # anchor：最近 TRACK 框经 GMC 映射（不发明运动）
                coast = [mapped_cx - pw / 2.0, mapped_cy - ph / 2.0, pw, ph]
            coast = clip_box(coast, H, W, margin=10)
            self.state = list(coast)
            if cfg.output_policy == "coast":
                out_box = list(coast)
                output = 1
            elif cfg.output_policy == "none":
                out_box = None
                output = 0
            else:  # always：即使在 HOLD/REDETECT 也照出解码框
                out_box = list(box)
                output = 1
                self.state = list(box)

        # ---------- 15) 模板重建（**事件驱动**，只在重捕命中后一次） ----------
        rebuilt = 0
        if (recaptured and cfg.template_rebuild_on_recapture and state == TRACK
                and (not is_global or cfg.template_rebuild_global)
                and (self.frame_idx - self.last_rebuild_frame) >= cfg.template_rebuild_min_interval):
            z_patch, _zrf, z_mask = sample_target(image, self.state,
                                                 self.t.params.template_factor,
                                                 output_sz=self.t.params.template_size)
            self.t.z_dict1 = self.t.preprocessor.process(z_patch, z_mask)
            rebuilt = 1
            self.last_rebuild_frame = self.frame_idx

        # ---------- 15b) 第十一波：第二模板 T1 的建立 / 刷新（规格 docs/26 §3.1）----------
        tta_z2_set = 0
        if cfg.tta_mode in ("dual_static", "dual_refresh", "dual_flip", "dual_gated", "dual_flip_aligned"):
            fi = self.frame_idx
            if fi == TTA_CALIB_END - 1 and self.z2_pending is not None and self.z2_tensors is None:
                # 冻结：第 59 帧建立 ⇒ T1 首次参与前向是第 60 帧
                self.z2_tensors, self.z2_src_frame, self.z2_src_score = self.z2_pending
                self.z2_pending = None
                tta_z2_set = 1
            elif state == TRACK and TTA_CALIB_START <= fi < TTA_CALIB_END - 1:
                s0 = float(best_c.get("tta_s0", float("nan")))
                if s0 == s0 and (self.z2_pending is None or s0 > self.z2_pending[2]):
                    zp, _zrf, zm = sample_target(image, list(box), self.t.params.template_factor,
                                                output_sz=self.t.params.template_size)
                    self.z2_pending = (self.t.preprocessor.process(zp, zm).tensors.clone(), int(fi), s0)
            elif (cfg.tta_mode == "dual_refresh" and state == TRACK and fi >= TTA_CALIB_END
                  and self.z2_tensors is not None):
                s0 = float(best_c.get("tta_s0", float("nan")))
                if (s0 == s0 and self.z2_src_score == self.z2_src_score
                        and s0 >= self.z2_src_score + TTA_REFRESH_MARGIN):
                    zp, _zrf, zm = sample_target(image, list(box), self.t.params.template_factor,
                                                output_sz=self.t.params.template_size)
                    self.z2_tensors = self.t.preprocessor.process(zp, zm).tensors.clone()
                    self.z2_src_frame = int(fi)
                    self.z2_src_score = s0
                    tta_z2_set = 1

        # 保持上游 state 同步（便于调试 / 兼容上游 OSD）
        self.t.state = list(self.state)

        diag = {
            "frame": self.frame_idx, "state": state, "output": output, "factor": float(factor),
            "gmc_valid": int(bool(gmc_valid)), "gmc_inliers": int(inl),
            "gmc_inlier_ratio": float(gmc_stats["inlier_ratio"]),
            "gmc_cover_cells": int(gmc_stats["cover_cells"]),
            "gmc_residual": float(gmc_stats["residual"]),
            "gmc_reject": int(gmc_stats["reject"]),
            "gmc_excl": int(gmc_stats.get("n_excl", 0)),
            "gmc_fallback": int(gmc_fallback),
            "gmc_skip": int(gmc_skip),
            "gmc_dx": float(gmc_dx), "gmc_dy": float(gmc_dy), "alpha": float(alpha),
            "zoom_event": int(zoom_event),
            "norm_score": float(norm_score), "best_score": float(best_score),
            "window_at_peak": float(win_at_peak), "prob_max": float(prob_max),
            "p1": float(p1), "p2": float(p2), "uniqueness": float(uniq),
            "ambiguous": int(ambiguous),
            "size_frozen": int(sg_info["size_frozen"]),
            "freeze_streak": int(sg_info.get("freeze_streak", 0)),
            "size_relaxed": int(sg_info.get("size_relaxed", 0)),
            "scale_clipped_w": int(sg_info["scale_clipped_w"]),
            "scale_clipped_h": int(sg_info["scale_clipped_h"]),
            "edge": int(edge), "recaptured": int(recaptured), "template_rebuilt": int(rebuilt),
            "dist_to_pred": float(dist), "dist_ok": int(dist_ok),
            "scales_tried": int(len(cand_factors)),
            "global_search": int(1 if (grid_info or det_info) else 0),
            "grid_tiles": int(grid_info["grid_tiles"]) if grid_info else 0,
            "is_global_candidate": int(1 if is_global else 0),
            "state_used": st_before,
            "det_ran": int(1 if det_info else 0),
            "det_boxes": int(det_info["det_boxes"]) if det_info else 0,
            "det_used": int(det_info["det_used"]) if det_info else 0,
            "det_rejected": int(det_info["det_rejected"]) if det_info else 0,
            "det_conf": float(best_c["det"]["conf"]) if best_c.get("det") else float("nan"),
            "det_cls": (best_c["det"]["cls"] if best_c.get("det") else ""),
            "z0_sim": float(z0_sim), "z0_veto": int(z0_veto),
            # ---- 第十一波 TTA（响应图级融合）诊断 ----
            "tta_mode": str(cfg.tta_mode),
            "tta_paths": int(best_c.get("tta_paths", 1)),
            "tta_s0": float(best_c.get("tta_s0", float("nan"))),
            "tta_s1": float(best_c.get("tta_s1", float("nan"))),
            "tta_sf": float(best_c.get("tta_sf", float("nan"))),
            "tta_peak_s0": float(best_c.get("tta_peak_s0", float("nan"))),
            "tta_peak_fused": float(best_c.get("tta_peak_fused", float("nan"))),
            "tta_z2_frame": int(self.z2_src_frame),
            "tta_z2_score": float(self.z2_src_score),
            "tta_z2_set": int(tta_z2_set),
            "tta_iou01": float(best_c.get("tta_iou01", float("nan"))),
            "tta_fused": int(best_c.get("tta_fused", 0)),
            "tta_flip_corr0": float(best_c.get("tta_flip_corr0", float("nan"))),
            # ---- 两段式 GMC（第十波 B）逐段诊断；单级路径恒为 0 ----
            "gmc_two_stage": int(bool(cfg.gmc_two_stage)),
            "gmc_s1_valid": int(ts_info["s1_valid"]) if ts_info else 0,
            "gmc_s1_reject": int(ts_info["s1_reject"]) if ts_info else 0,
            "gmc_s1_dx": float(ts_info["s1_dx"]) if ts_info else 0.0,
            "gmc_s1_dy": float(ts_info["s1_dy"]) if ts_info else 0.0,
            "gmc_s2_ran": int(ts_info["s2_ran"]) if ts_info else 0,
            "gmc_s2_valid": int(ts_info["s2_valid"]) if ts_info else 0,
            "gmc_s2_reject": int(ts_info["s2_reject"]) if ts_info else 0,
            "gmc_s2_dx": float(ts_info["s2_dx"]) if ts_info else 0.0,
            "gmc_s2_dy": float(ts_info["s2_dy"]) if ts_info else 0.0,
            "gmc_s2_used": int(ts_info["s2_used"]) if ts_info else 0,
            "gmc_ts_fallback": int(ts_info["fallback"]) if ts_info else 0,
            "kf_cx": float(kf_cx), "kf_cy": float(kf_cy),
            "crop_cx": float(crop_cx), "crop_cy": float(crop_cy), "crop_sz": float(crop_sz),
        }
        return {"target_bbox": out_box, "coast_box": list(self.state), "output": output, "diag": diag}
