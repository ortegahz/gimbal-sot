# 第十波 B · 两段式 GMC（跑前规格）

日期：2026-12-14（Asia/Shanghai）　执行：后台 fork（`minimax_scale2`，主 M4，子代理 0 个）
性质：harness 新组件 · **单变量 = `gmc_two_stage`** · 底座 A3 · 帧 / 初始化 / 判据与 A3 完全相同 · 默认关闭。

## 1. 动机与假设

- 第八波（§16 / `docs/17`）：`gmc_downscale=2`（DS2）救回 `Surfing04` 53.56→64.20、`Kiting` 68.70→74.71，
  却新打崩 `Surfing12` 42.50→18.41、`Horse1` 25.89→17.83、`Motor1` 73.87→66.54、`Sheep1` 18.83→9.51；全量 D1 = 69.27（−0.53 pp）。
- **假设**：DS2 的失败来自**低分辨率运动估计不够准**（而不是「不该补偿」）⇒ 先粗估、再在**全分辨率**上对已对齐的图对估**残差**并补偿，
  应保留 DS2 的长处（快、对波浪背景更稳）同时修掉它打崩的序列。
- 残差不可信时**回退到现有全分辨率单级 GMC**（不是「不做 GMC」），避免把搜索窗推偏。

## 2. 算法定义（预注册，跑后不改）

开关与参数（`HarnessConfig` 新增，默认关闭）：

| 键 | 默认 | 含义 |
|:--|:--|:--|
| `gmc_two_stage` | `False` | 启用两段式 GMC |
| `gmc_two_stage_reject_policy` | `"fullres"` | `fullres`：第一段被拒 ⇒ 回退现有全分辨率单级 GMC；`none`：第一段被拒 ⇒ **不做 GMC**（零位移） |
| `gmc_two_stage_max_residual_px` | `4.0` | 第二段残差位移 `\|d2\|` 上限（超过 ⇒ 丢弃第二段） |
| `gmc_two_stage_win` | `15` | 第二段 LK 窗口（现有单级为 21，收紧） |
| `gmc_two_stage_max_level` | `1` | 第二段 LK 金字塔层数（现有单级为 3，收紧） |

逐帧流程（底座 A3：`gmc=True`、无置信门控、无目标框排除）：

1. **第一段（粗）**：用现有 `GlobalMotionCompensator`，临时 `downscale=2`（其余参数同 A3），估 `M1`（平移已按倍数还原到全分辨率）。
   `valid=False`（角点 / 光流 / RANSAC / 内点数不足）⇒ 按 `gmc_two_stage_reject_policy` 处理。
2. **第二段（全分辨率残差）**：仅当第一段有效。
   - 用 `cv2.warpAffine(prev, M1, (W,H), INTER_LINEAR, BORDER_REPLICATE)` 把上一帧对齐到当前帧；
   - 在**全分辨率**（`downscale=1`）上估残差 `M2`：LK `winSize=(15,15)`、`maxLevel=1`；
   - **强制置信门控**（内点率 ≥ 0.35 / 覆盖度 ≥ 6 格 / 内点残差 ≤ 2.0 px，取 `HarnessConfig` 现有默认值）与
     **目标框排除**（上一帧目标框经 `M1` 映射后外扩 `gmc_exclude_margin=0.15`，只用背景角点）；
   - `M2` 有效且 `\|d2\| ≤ 4 px` ⇒ 最终前馈 `M = M2 ∘ M1`（先 `M1` 后 `M2`），`gmc_s2_used=1`；
   - 否则**丢弃第二段** ⇒ 回退现有全分辨率单级 GMC（`gmc_ts_fallback=1`）。
3. 回退用的「现有全分辨率单级 GMC」= `self.gmc.estimate(prev, cur, exclude_box=按 cfg)`，参数与 A3 完全一致。

⛔ 不改既有四道防线语义；⛔ 不改现有 GMC 路径在 `gmc_two_stage=False` 时的任何行为；⛔ 不扫其他参数。

## 3. 臂定义

| 臂 | 底座 | override | 与 G1 的差别 |
|:--|:--|:--|:--|
| **G1** | A3 | `gmc_two_stage=true` | —（策略 `fullres`） |
| **G2** | A3 | `gmc_two_stage=true,gmc_two_stage_reject_policy=none` | 仅第一段被拒时的策略 |

## 4. 新增 diag 字段（两段各自结果，便于对账）

`gmc_two_stage` / `gmc_s1_valid` / `gmc_s1_reject` / `gmc_s1_dx` / `gmc_s1_dy` /
`gmc_s2_ran` / `gmc_s2_valid` / `gmc_s2_reject` / `gmc_s2_dx` / `gmc_s2_dy` / `gmc_s2_used` / `gmc_ts_fallback`。
（`gmc_valid` / `gmc_inliers` / `gmc_dx` / `gmc_dy` / `alpha` 等既有字段语义不变：反映**最终采用**的那次估计。）

## 5. 回归要求（必做）

- 用**新代码**重跑 A3（全 70）得到 `A3new`，与**改动前当前代码**的 A3（`A3cur`，本波开跑前先跑）逐序列对账：
  `results/<seq>.txt` 的 md5 必须一致（逐帧框逐位相同）⇒ 指标 / 退化清单必然一致。
- 不一致 ⇒ **先修回归再继续**；修不动 ⇒ 回滚 `src/gimbal_harness.py` 并如实报。
- 另记：`A3cur` 与历史 `A3`（2026-12-10 产物）的差异属于**本波之前**的代码演进，只报不算回归。

## 6. 判据与成功判据（与前几波一字不差）

- 判据：`docs/07` §12.4 = `harness_judge.py`（R1–R5，**R4 `< 3 条` 不放宽**）+ `harness_business_gate.py`（B1–B3；B4 板端未测）。
- Dev = DTB70 全 70 序列；Blind 只报泛化、不得用于选臂 / 调参数。
- **成功判据**：G1 或 G2 在全 70 序列上 **R4 退化 < 3 条 且 AUC > A3 的 69.80**。达不到 ⇒ 如实报「未改进」+ 中间量。

## 7. 产物路径与复现

- 服务器：`out/harness/{A3cur,A3new,G1,G2}/`、`out/harness/judge_wave10b/`、`out/harness/wave10b_report.md`；日志 `out/harness/*.run.log`（⛔ 不落 `/tmp`）。
- 本地：`src/gimbal_harness.py`（新增两段式，默认关闭）、`scripts/wave10/`（启动 / 对账 / 报告脚本）；服务器 `src/gimbal_harness.py` 与本地 **md5 双侧一致**。
- 报告：`docs/25-第十波B-两段式GMC结果.md`（机器生成，与本规格分开）。
- 复现（服务器 `/mnt/data/siping/gimbal_sot/code`）：

```bash
bash wave8/launch_arm.sh G1 A3 0 "gmc_two_stage=true"
bash wave8/launch_arm.sh G2 A3 0 "gmc_two_stage=true,gmc_two_stage_reject_policy=none"
python3 wave10/regress_a3.py --old ../out/harness/A3cur --new ../out/harness/A3new
python3 harness_judge.py --root ../out/harness --arms A0,A0h,A3,A3cur,A3new,G1,G2 --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 --out ../out/harness/judge_wave10b
```
