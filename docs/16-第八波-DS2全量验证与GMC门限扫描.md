# 第八波：DS2（`gmc_downscale=2`）全量验证 + GMC 门限扫描补齐（2026-12-10，**跑前落盘**）

> 判据唯一真值 = `docs/07-吊舱harness规格与判据.md` §10 / §12.4（R1–R5 / R4 容差 `< 3 条` / 业务门 B1–B4 与前几波一字不差）。
> 本文数字**全部由产物现场计算**（`scripts/harness_gmc_gate_sweep.py`），不是手抄；逐帧机理见 `docs/15-R4不可达诊断.md`。

## 0. 为什么第八波还要扫（与 `docs/15` 的关系）

`docs/15` 已诊断出：

- **`Surfing04` 必须关 GMC**（所有含 GMC 的臂在中段持续失跟：CE p50≈60、CE>20 帧 37~55；去 GMC 的臂只有 9~17 帧），且它全程 TRACK ⇒ 「分数骤降回退」「按分数开关 GMC」**都触发不了**；
- **`Animal2` 必须开 GMC**（A1/A2 末段 CE 41→2），**且不能加 kalman / motion_gate / scale_guard**（A3 全家把末两段打崩）；
- ⇒ 两条要求在同一 Dev 集上**互斥** ⇒ 任何**逐帧自适应规则**（分数门 / 观测位移一致性）都不可用（逐帧判别器误伤 26~40 条非退化序列）。

🔴 **但那个互斥结论是在 `gmc_downscale=1`（全分辨率视觉 GMC）下得到的**——它是**门限层**的结论。
**DS2（`gmc_downscale=2`）改的不是门限，而是 GMC 估计本身**：在**半分辨率**灰度图上估 RANSAC 相似变换（`INTER_AREA` 降采样 ⇒ 细纹理被抹平），再把平移按倍数还原。
**子集证据显示 DS2 恰好救回 `Surfing04`**（53.56 → **64.20**，已高于 A0 的 62.90）⇒ **DS2 是目前唯一可能打破「结构性互斥」的单变量**，必须全 70 验证。

## 1. 触发依据：GMC 门限到底扫到了什么（70 序列口径，R4 复刻 `harness_judge.py`）

「更新率」= 1 − `gmc_fail_rate`（`gmc_fail_rate` = 逐帧 `gmc_valid==0` 的比例 ⇒ GMC 被拒 / 未采纳的比例）。

| 臂 | 门限变量 | 底座 | AUC | Δ vs 底座 | 退化序列(vs A0) | 更新率 | ms/帧 | 读法 |
|:--|:--|:--|--:|--:|--:|--:|--:|:--|
| A3 | （GMC 恒开，无门控） | A2 | 69.80 | +2.45 | 5 | 99.98% | 34.5 | 第五/六波最好底座 |
| A9 | 置信门控开（内点率 0.35 / 覆盖度 6 / 残差 2.0） | A3 | 69.33 | −0.46 | 7 | 88.95% | 37.9 | **门控把 ~10% 的帧打成零位移 ⇒ 退化 +2 条** |
| A12 | A9 + 目标框排除 | A3 | 68.12 | −1.68 | 6 | 89.84% | 39.7 | 排除框修好 Kiting / Yacht2，新增 3 条 |
| **S1** | **内点率 0.35 → 0.20** | A9 | 69.41 | **+0.07** | **7（不变）** | 91.03% | 37.9 | 放宽内点率门**没有**减少退化序列 |
| **V1** | **内点率 0.35 → 0.20** | A12 | 68.38 | +0.26 | 5（−1） | 91.04% | 46.7 | 同上，收益极小 |
| **W1** | **内点率 0.20** + `low_score_freeze_thr=0.30` | A12 | 69.78 | +1.67 | 4（−2） | 91.11% | 46.1 | AUC 最高，但仍 4 条退化 |
| **Y1** | **内点率 0.20** + W7 三项 | A12 | 68.91 | +0.80 | 3（= W7） | 91.24% | 47.4 | 退化集合与 W7 **完全相同** ⇒ 内点率门无净收益 |
| **S2** | **覆盖度 6 → 4** | A9 | **69.74** | **+0.40** | **5（−2）** | 93.93% | 37.3 | 🔴 **唯一在 R4 上有净收益的单变量** |
| **V2** | **覆盖度 4** | A12 | 69.05 | +0.94 | 5（−1） | 95.46% | 54.0 | 同向：少拒 5 pp 帧，退化 −1 |
| **Y2** | **覆盖度 4** + W7 三项 | A12 | 68.94 | +0.82 | 3（= W7） | 95.36% | 47.8 | 条数同 W7，但 `Surfing04` 55.09→**49.34**、`Surfing03` 新退化 ⇒ **实质更差** |
| **Z5** | **更新率门**（只在低分时补偿，thr 0.45） | A12+W7 | 68.30 | +0.19 | 3 | **9.52%** | **17.6** | 省 25 ms/帧，但 `Surfing04` 55.09→**49.10**、`Animal3` 重新退化 |
| **Z6** | 更新率门（thr 0.35） | A12+W7 | 67.53 | −0.58 | 3 | 3.44% | 14.5 | 更保守 ⇒ 更差 |
| **Z7** | 更新率门（thr 0.45） | A3 | 68.18 | −1.62 | 4 | 11.04% | 19.1 | 🔴 `Surfing04` 53.56→**64.35（+10.8，救回来了）**，但 `Sheep2` −38.7 / `StreetBasketball1` −39.7 / `Surfing12` −24.6 ⇒ **省时延的代价是别的序列崩** |
| **Z9** | **GMC 全关** | A3 | 68.45 | **−1.35** | 4 | 0% | 15.6 | 关 GMC 省 19 ms/帧，掉 1.35 pp ⇒ GMC **不是净负** |
| **Z10** | GMC 全关 | A12+W7 | 68.22 | −0.85 | 3 | 0% | 18.4 | 同上（W7 69.07 → 68.22） |

**五条结论（全部可复算）**：

1. **放宽内点率门（0.35→0.20）在所有底座上都不减少退化序列数**（S1 = A9 的 7 条、V1 = A12 的 5 条、Y1 = W7 的 3 条，集合不变）⇒ 只把 GMC 拒绝率从 10.2% 降到 8.8%，**精度零收益** ⇒ **内点率门不必再放宽**，收紧方向（0.50/0.65）从未扫过。
2. **覆盖度门（6→4）是目前唯一在 R4 上有净收益的 GMC 门限**（S2：退化 7→5 且 AUC +0.40；V2：6→5 且 +0.94）；但它在 W7 组合上（Y2）把 `Surfing04` 推低 5.8 pp ⇒ **收益与底座耦合，必须逐底座单变量验证**。
3. **更新率门（GMC 只在低分时启用）是「省时延 / 掉精度」的交换，不是精度手段**：Z7 在 A3 底座上救回 `Surfing04`（+10.8 pp）却打崩 `Sheep2` / `StreetBasketball1` / `Surfing12`；Z5 在 W7 底座上连 `Surfing04` 都救不回来（55.09→49.10）⇒ **GMC 间歇化会让裁剪锚点抖动**，与 `docs/15` 的机理一致。
4. **GMC 组件本身在 Dev 上不是净负**：Z9（A3−GMC）68.45 vs A3 69.80（−1.35 pp，退化 4 条）、Z10（W7−GMC）68.22 vs W7 69.07（−0.85 pp）⇒ 保留 GMC（配门控 + 目标框排除），关掉它只省 19~25 ms/帧。
5. 🔴 **DS2（`gmc_downscale=2`）是唯一还没被全量验证、且子集证据最强的候选**（`docs/08` §7 指定、活章 §6 下一步 2）：

   | 序列 | A0 | A3 / `scan_base` | **DS2** | Δ(DS2−A3) |
   |:--|--:|--:|--:|--:|
   | **Surfing04** | 62.90 | 53.56 | **64.20** | **+10.64**（已高于 A0） |
   | **Kiting** | 76.08 | 68.70 | **74.71** | **+6.02** |
   | Animal3 | 39.44 | 32.66 | 34.83 | +2.17 |
   | Animal2 | 40.46 | 27.61 | 29.43 | +1.82 |
   | Gull2 / Yacht2 / Sheep2 / RcCar6 | — | — | — | +0.70 / +0.20 / +0.21 / +0.02 |
   | Animal1 / Car2 | — | — | — | −0.65 / −0.26 |

   子集全局：AUC 56.39→**58.48（+2.09 pp）**、跟丢 31.06→**27.22%**、ms/帧 37.8→**20.1（−47%）**、GMC 拒绝率 0%（该子集未开置信门控 ⇒ 收益来自**运动估计本身更准**，不是来自拒帧）。
   ⚠️ **子集超采样**：这 10 条 = 4 条调参序列 + A3 相对 A0 变化最大的 6 条，其中 **5 条正是 A3 的退化序列**（`Animal2` / `Animal3` / `Kiting` / `Surfing04` / `Yacht2`）⇒ **+2.09 pp 是上界**，必须全 70 验证（`docs/08` §7 已警告子集不是可靠代理：`hold_in_thr=0.20` 子集 +1.49 / 全 70 −0.38）。
   🔴 **已核对**：`scan_base` 的 10 条逐序列 AUC 与 A3 **逐位相同** ⇒ DS2 子集臂就是 **A3 + 单变量 `gmc_downscale=2`**，口径干净。

## 2. 第八波臂设计（**单变量、底座各自固定、只跑 Dev**）

底座含义：`A3` = 最好底座；`W7三项` = `hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.05`；`A9` = A3 + 置信门控 + 重捕 Z0 门（S1 / S2 的底座）。

| 臂 | 底座 | 单变量 override | 检验（**跑前写死**） |
|:--|:--|:--|:--|
| **D1** | A3 | `gmc_downscale=2` | 🔴 **决定性实验**：DS2 全 70 序列单变量对照（vs A3）——(a) `Surfing04` 是否 ≥ 62.90（A0 水平）？(b) `Animal2` 是否 ≥ 40.46（A0 水平）？(c) 全局 AUC ≥ 69.80？(d) 退化序列 < 5？(e) ms/帧 ≤ 25？<br>⇒ 若 (a) 成立 ⇒ `docs/15` 的「`Surfing04` 必须关 GMC」是**尺度相关**的，不是结构性的。 |
| **D2** | W7三项 | `gmc_downscale=2` | DS2 与第五波最优配置**叠加**（vs W7）：退化条数能否从 3 压到 **≤ 2**（R4 线）？ |
| **D3** | A3 | `gmc_downscale=2,gmc_conf_gate=true` | DS2 下**还要不要**置信门控？（单变量 vs D1）<br>🔴 残差语义：`gmc_residual` 是**缩小图上的像素** ⇒ DS2 下 `gmc_max_residual_px=2.0` ≈ 全分辨率 4 px ⇒ **该门在 DS2 下等效更紧**。 |
| **D4** | A3 | `gmc_downscale=2,gmc_conf_gate=true,gmc_max_residual_px=4.0` | D3 的**残差等效档**（把残差门按 downscale 折算回全分辨率） |
| **D5** | A9 | `gmc_min_inlier_ratio=0.50` | **收紧**内点率门（**从未扫过**）：单变量 vs A9（S1 已扫 0.20 方向） |
| **D6** | A9 | `gmc_min_cover_cells=8` | **收紧**覆盖度门（**从未扫过**）：单变量 vs A9（S2 已扫 4 方向） |
| **D7** | A9 | `gmc_max_residual_px=1.0` | **收紧**残差门（**从未扫过**）：单变量 vs A9 |
| **D8** | W7三项 | `gmc_only_when_low_score=true,gmc_low_score_thr=0.60` | 更新率门**更保守**的方向（0.35 / 0.45 已证更差；0.60 ≈ 恒开，用于把曲线补齐） |

- **D1 是本波唯一「必须跑」的臂**（活章 §6 下一步 2 + `docs/08` §7 指定）；D2 是交付形态候选；D3–D8 各自单变量，互不串扰。
- 每臂产物落 `out/harness/D*/`（含逐帧 `results/<seq>_diag.csv` = GMC 特征缓存），判定落 `out/harness/judge_wave8/`。

## 3. 判据（与 `docs/07` §12.4 **一字不差**）

- R1–R5 + **R4 容差 `< 3 条`（退化 > 5 pp）不放宽**；业务门 B1–B4（§9.1），**B4 板端未测**；
- **Dev = DTB70（70 序列）**；**Blind 不得用于选臂 / 调门限**（§9.2）；
- 判据**先落规格**（本文）+ **只吃产物的机器判定器**（`scripts/harness_judge.py`），不事后改判据；
- 受控 A/B：同源、同帧、同初始化，**只切一个变量**；**绝不加权求和**（铁律五）。

## 4. 明确「未做」

- **DS2 只有 10 条验证子集证据**，无全 70 证据；子集超采样 ⇒ 收益是**上界**；
- **残差门（`gmc_max_residual_px`）从未扫过任何非默认值**；内点率门只扫过 0.20 / 0.35；覆盖度门只扫过 4 / 6；
- 更新率门只扫过 0.35 / 0.45；`gmc_downscale` 只扫过 1 / 2（2 仅子集）；
- 逐帧 GMC 特征缓存（`results/*_diag.csv`）**只在服务器**，本地回灌只有臂级指标 ⇒ 本地只能做**臂级**门限汇总，**逐帧门限曲线必须在服务器用 `harness_gmc_gate_sweep.py --diag-root` 扫**；
- 板端导出 / 数值对齐 / 板端时延（B4）**未做**；未导出、未上板；**未 `git add / commit / push`**。

## 5. 复现（脚本 + 命令 + 执行机 + 产物路径）

### 5.1 门限扫描汇总（**本地**，只吃回灌产物）

```bash
# 工具：scripts/harness_gmc_gate_sweep.py（新增）
python3 scripts/harness_gmc_gate_sweep.py \
  --arms-root /run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot/harness/arms \
  --out /run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot/harness/gmc_gate_sweep_20261210.md \
  --json /run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot/harness/gmc_gate_sweep_20261210.json
```

- 执行机：**本地 host**（`/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace`）；产物根 = 服务器 `out/harness/` 的本地回灌（`workspace/cache/gimbal-sot/harness/arms/`，含 A0~A12 / S* / V* / W* / X* / Y* / Z1–Z12 的全量 70 序列指标 + `scan_*` 10 条子集臂）。
- R4 判定复刻 `scripts/harness_judge.py`（ABS_TOL 0.30 pp / SEQ_DROP 5 pp / MAX_DEGRADED 3 / coverage<0.999 跳过），本地复算与 `docs/13` 的机器判定**逐条一致**（A3 5 条、A9 7 条、A12 6 条、W7 3 条 …）。

### 5.2 逐帧门限曲线（**服务器**，吃 GMC 特征缓存）

```bash
# 服务器：/mnt/data/siping/gimbal_sot/code
python3 harness_gmc_gate_sweep.py --diag-root /mnt/data/siping/gimbal_sot/out/harness \
  --diag-arms A7,A9,A12,W7 --inlier-grid 0.20,0.35,0.50,0.65 \
  --cover-grid 4,6,8 --residual-grid 1.0,2.0,3.0 \
  --out /mnt/data/siping/gimbal_sot/out/gmc_gate_sweep_diag.json
```

- 输出：每条序列在每个候选门限下的 **GMC 采纳率（更新率）** 与拒绝码归因（`gmc_reject` 0/1/2/3/4/5/6/7/8/9）；**不重跑跟踪**，可在服务器上对已跑过的臂反复扫门限。

### 5.3 第八波臂（服务器执行，本轮**未跑**，需用户授权）

```bash
cd /mnt/data/siping/gimbal_sot/code
bash harness_run_scan_arm.sh D1 A3 0 "gmc_downscale=2"
bash harness_run_scan_arm.sh D2 A12 1 "hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.05,gmc_downscale=2"
bash harness_run_scan_arm.sh D3 A3 2 "gmc_downscale=2,gmc_conf_gate=true"
bash harness_run_scan_arm.sh D4 A3 3 "gmc_downscale=2,gmc_conf_gate=true,gmc_max_residual_px=4.0"
bash harness_run_scan_arm.sh D5 A9 0 "gmc_min_inlier_ratio=0.50"
bash harness_run_scan_arm.sh D6 A9 1 "gmc_min_cover_cells=8"
bash harness_run_scan_arm.sh D7 A9 2 "gmc_max_residual_px=1.0"
bash harness_run_scan_arm.sh D8 A12 3 "hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.05,gmc_only_when_low_score=true,gmc_low_score_thr=0.60"

python3 harness_judge.py --root /mnt/data/siping/gimbal_sot/out/harness \
  --arms A0,A3,A7,A9,A12,W7,D1,D2,D3,D4,D5,D6,D7,D8 \
  --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 \
  --out /mnt/data/siping/gimbal_sot/out/harness/judge_wave8
```

- 执行机：**服务器** `192.168.99.40`（conda env `track` / `uav`）；算力归属见铁律八（host 不跑长任务）。
- 产物：`/mnt/data/siping/gimbal_sot/out/harness/D*/`（含逐帧 `results/<seq>_diag.csv`）+ `judge_wave8/judge_report.json`；回灌到 `workspace/cache/gimbal-sot/harness/arms/D*/`。

