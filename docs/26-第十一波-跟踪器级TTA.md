# 第十一波 · 跟踪器级 TTA（多模板 / 翻转响应融合）—— 跑前规格

日期：2026-12-15（Asia/Shanghai）　状态：**跑前落盘，跑后不改**（结果见 `docs/27`）
背景：第八波（参数 / DS2）、第九波 A/B（多臂逐帧择优 / 序列级健康度回退）、第十波（两段式 GMC）均未过门；
A3 = 69.80 / 跟丢 9.65% / R4 退化 5 仍是最好。本波改的是**跟踪器推理侧**：响应图级融合，不训练、不换权重。

## 1. 假设

底座 ORTrack-deit_tiny 只用首帧模板、单次前向。在**不改权重、不改四道防线语义**的前提下，
每帧做 k 条前向并在**解码前**对响应图（score / size / offset）取平均，能抬高底座与 A3 的 AUC。

🔴 R4 是**相对 A0 基线**的门禁：底座变强后 R4 可能更难也可能更容易，**本波不把 R4 当唯一目标**。

## 2. 开关与常量（预先固定，不扫）

- 新增配置键 `tta_mode ∈ {none, dual_static, dual_refresh, flip, dual_flip}`，默认 `none`（与改动前逐字等价）。
- 模块常量：`TTA_CALIB_START = 30`、`TTA_CALIB_END = 60`、`TTA_REFRESH_MARGIN = 0.05`。

## 3. 臂定义（单变量 = TTA 方式；底座 / 四道防线 / 帧 / 初始化 / 判据全同）

| 臂 | 底座 | `tta_mode` | 每帧前向 | 第二模板 T1 |
|:--|:--|:--|:--|:--|
| T3 | A3 | `flip` | T0 + T0 翻转 | 无 |
| T1 | A3 | `dual_static` | T0 + T1 | 标定窗口内 `tta_s0` 最高的一帧，窗口结束后冻结 |
| T2 | A3 | `dual_refresh` | T0 + T1 | 同 T1，冻结后满足刷新条件就替换 |
| T4 | A3 | `dual_flip` | T0 + T1 + T0 翻转 | 同 T1（静态） |
| A0t | A0h | `dual_static` | T0 + T1 | 同 T1（看底座本身的增益） |

A0t 用 **A0h**（四道防线全关的 harness 路径）而不是 A0（passthrough）：R1 已证 A0h ≡ A0（逐帧 IoU ≥ 0.999），
且 passthrough 不走本波新增的融合路径。

### 3.1 第二模板 T1 的建立（dual_static / dual_refresh / dual_flip 共用）

- **标定窗口**：`frame_idx ∈ [30, 58]` 且当帧状态为 TRACK。每帧用**当帧输出框**裁模板
  （`sample_target(image, box, template_factor, output_sz=template_size)` → `preprocessor.process`）。
- 窗口内记 `tta_s0`（T0 路**未融合** score_map 在融合峰值位置的值，见 §3.3）最高的一帧为候选。
- **冻结**：从 `frame_idx == 59` 起（T1 首次参与前向是第 60 帧），若窗口内有过候选 ⇒ T1 = 该候选，
  `z2_src_frame / z2_src_score` 记来源帧号与分数；之后不再改（dual_static / dual_flip）。
- 窗口内没有 TRACK 帧 ⇒ 整条序列没有 T1（≡ 单模板）。
- **刷新（仅 dual_refresh）**：`frame_idx ≥ 60` 且当帧 TRACK 且 `tta_s0 ≥ z2_src_score + 0.05` ⇒ 用当帧模板替换 T1。

### 3.2 翻转路（flip / dual_flip）

模板张量与搜索张量**同时**沿宽度维翻转后前向；输出 `score / size / offset` 沿宽度维翻回，
`offset` 的 **x 通道取负**（`cal_bbox` 中 offset 通道 0 = x 偏移）。

### 3.3 融合位置与算术（固定）

在 `_forward_once` 里「主前向之后、`response = output_window * score_map` 之前」：
`score_map = (Σ s_i) / k`、`size_map = (Σ sz_i) / k`、`offset_map = (Σ off_i) / k`（同坐标、同裁剪，float32）。
之后**一字不改**地走现有门控 / 双峰 / 解码 / 四道防线。
`norm_score` 仍是**融合后** score_map 在 `resp_used` 峰值处的值（判据口径不变）。
`tta_s0` = **T0 路未融合** score_map 在同一峰值位置的值（用于 §3.1 的选择 / 刷新；与 `norm_score` 同口径）。

⛔ 不做「事后按分数选框」（第九波已证分数跨路径不可比）。

## 4. 新增 diag 字段（所有臂都有；`tta_mode=none` 时为常量）

`tta_mode`（字符串）、`tta_paths`（当帧实际融合路数）、`tta_s0` / `tta_s1` / `tta_sf`（各路在峰值处的分数）、
`tta_peak_s0` / `tta_peak_fused`（融合前后 score_map 最大值）、`tta_z2_frame` / `tta_z2_score`（T1 来源帧号 / 分数）、
`tta_z2_set`（当帧是否建立 / 刷新了 T1）。

## 5. 判据

- **改进判据**：某臂在 DTB70 全 70 序列上 **AUC ≥ 70.10（A3 + 0.30）且 R4 退化条数 ≤ 5**。
- 同时报：A0t vs A0 的 ΔAUC；各臂 B1–B3；R1–R5。
- ⛔ 不放宽 R4、不改判据常量；Dev = DTB70；**Blind 只报泛化，不得用于选臂 / 调阈值**。
- 臂数固定为 §3 的 5 个，不加臂、不扫阈值。🔴 臂的选择是在 Dev 上做的 ⇒ Dev 数字偏乐观。

## 6. 回归要求（必做）

新代码重跑 A3（全 70）与改动前 A3 逐序列对账：`results/<seq>.txt` **70/70 md5 一致**
（复用 `scripts/wave10/regress_a3.py`）。不一致 ⇒ 先修回归；修不动 ⇒ 回滚 `src/gimbal_harness.py` 并如实报。

## 7. 产物路径

- 服务器：`out/harness/{A3new,T3,T1,T2,T4,A0t}`、`out/harness/judge_wave11`、`out/harness/wave11_report.md`、
  `out/harness_blind/<臂>`（仅当有臂达到改进判据时）。
- 本地：`workspace/cache/gimbal-sot/wave11/`（不可写则 `/tmp/wave11_20261215/`，由主会话搬回）。
- 脚本：`scripts/wave11/`（只新增，不改已有脚本）。
