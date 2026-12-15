# 07 · 吊舱 harness（外围控制环）规格与判据

> **本文是判据唯一真值**：所有臂定义、门限、指标口径、分母、跑法**先写在这里**，再落代码、再跑结果。
> 产物出来后**不得回头改本文件的判据**；要改就新开一版并说明动机（`memory/rules.md` §五 / `skills/tracker-gatekeeper` §0）。
> 起草日期：2026-12-09 ｜ 执行机：服务器 `192.168.99.40:32222`（conda env `track`，GPU 0-3 = RTX 4090 D ×4）
> 底座：`ORTrack-deit_tiny`（DTB70 实测最好，见 `docs/06`）；**不改 `third_party/`，不改上游 repo**（`memory/rules.md` 〇之二）。
> 落位：harness 代码在父仓库 `src/`（`skills/gimbal-adapter-builder` §0 首选）；runner / 判定器在 `scripts/`。

---

## 0. 为什么要有 harness（问题陈述，**不是结论**）

开源 SOT 权重裸跑在吊舱上不可用，直接证据（全部已实测）：

| 失效 | 证据 | 对应防线 |
|:--|:--|
| 无拒识、永远 `argmax` 输出 | DTB70 12 模型全部「70/70 序列都有输出」，`Gull2` 上 12 个模型 AUC 全 < 25% 仍每帧出框（`docs/06` §5.2） | 防线 4（迟滞状态机 + 停止输出） |
| 不知道相机在动 | 8 条吊舱 run 中 `v11_suv` 在快速变焦/摇镜段丢失并换目标（`memory.md` §5 四） | 防线 1（GMC 搜索窗前馈） |
| 小目标回归头失明膨胀 | `v13_rider` 框面积 **243×**、末框 1121×782 覆盖全画面（`memory.md` §5 四）；`v09_ir_car` 框放大 4.6× | 防线 3（尺度变化率限幅 + 低分冻结宽高） |
| 同类干扰物劫持 | `v11_suv` 从 #96 起与 `v11_hatch` 的 IoU 0.94~0.99（跳到另一辆车）；`v13_whitecar` #88 误锁深色 SUV | 防线 2（惯性系卡尔曼门控 + 双峰竞争冻结） |

🔴 **本文件不预设「harness 一定更好」**：收益必须用 §4 的口径实测；否定性结论必须量中间量。

---

## 1. 四道防线 → 本工程实现口径

| # | 防线 | 本工程实现 | 落点 | 等级 |
|:--|:--|:--|:--|:--|
| 1 | **GMC 搜索窗前馈** | 稀疏光流（`cv2.goodFeaturesToTrack` + `calcOpticalFlowPyrLK`）+ `cv2.estimateAffinePartial2D(RANSAC)` 求 `H_{t-1→t}`；**在原始帧、裁剪之前**做；把上一帧目标中心经 `H` 映射成当前帧预测中心，**只改中心不改尺度**；`|α-1| > 0.03`（α = 仿射缩放）记为「变焦事件」 | `src/gimbal_harness.py::GlobalMotionCompensator` | 🟢 机理 / 🟡 阈值 |
| 2 | **惯性系卡尔曼门控 + 双峰竞争冻结** | 在**扣除背景运动**的惯性系下跑常速度卡尔曼；用预测中心构造高斯运动权重乘到响应图上；监控 `p2/p1`（排除最佳峰邻域后的次峰 / 最佳峰）> 0.75 ⇒ 判「双峰竞争」 | `src/gimbal_harness.py::InertialKalman` / `::MotionGate` | 🟢 机理 / 🟡 阈值 |
| 3 | **尺度变化率硬限幅 + 低分冻结宽高** | 单帧宽高变化率限幅 `±12%`（再乘 GMC 测得的 α）；`norm_score < 0.45` ⇒ **冻结宽高**、只允许中心微调 | `src/gimbal_harness.py::ScaleGuard` | 🟡 阈值 |
| 4 | **双阈值迟滞状态机 + 重捕获** | `TRACK → HOLD → REDETECT` 三态（外层，不进模型图）；HOLD 冻结位置与模板、factor 5.0；REDETECT 局部重检 factor 6.0（路径 A）或全图检测器（路径 C）；重捕命中后**事件驱动**重建模板（路径 B，**绝不上每帧路径**） | `src/gimbal_harness.py::HysteresisStateMachine` | 🟢 形状（`docs/04` §3）/ 🟡 数值 |

### 1.1 🔴 判据取数口径（**必须先除掉 Hann 窗位置偏置**）

- **禁止**用裸 `best_score`（= `argmax(score_prob × window)` 的值）当「目标不在窗内」的判据：同一个完美检测落在角格比落中心低 **862×**（`docs/04` §3.2 实测）。
- **必须**用**位置归一化分数** `norm_score = score_prob[peak] / window[peak]`（等价于 `best_score / window[peak]`，也等于 `score_prob` 在峰值格的值）。
- **必须**同时实现**唯一性比** `uniqueness = p2 / p1`（排除与最佳峰重叠的邻域后的次峰 / 最佳峰）。
- PSR 本轮**不实现**（`docs/04` §3.2 建议先上 `norm_score` + `uniqueness`）。

### 1.2 门限表（🟢 有出处 / 🟡 **必须扫描标定，不得当交付线**）

| 参数 | 默认值 | 出处 |
|:--|:--|:--|
| 进 HOLD | `norm_score` 连续 **2** 帧 < **0.30** | 帧数 🟢 `async_dual_rate/tracker.py:161 track_to_lost_frames=2`；数值 🟡 |
| 出 HOLD（回 TRACK） | `norm_score` 连续 **2** 帧 ≥ **0.50** | 🟡（迟滞：进/出必须不同值；0.75 是**模板更新**门限，不是重检测门限） |
| 进 REDETECT | HOLD 超时 **5** 帧 **或** `norm_score` 连续 2 帧 < **0.15** | 超时 🟢 `max_lost_frames=5`；0.15 🟡 |
| HOLD factor / REDETECT factor | **5.0 / 6.0** | `docs/04` §2.3 🟢/🟡 |
| 重捕距离门限 / TRACK 关联门限 | **48 px / 64 px** | 🟢 `lost_capture_dist=48.0` / `assoc_max_dist=64.0` |
| 双峰竞争 | `p2/p1 > 0.75` | 🟡（用户建议值；`docs/04` 提醒 0.75 原是模板更新门限） |
| 尺度变化率限幅 | 单帧 **±12%**（× α） | 🟡（用户建议值） |
| 低分冻结宽高 | `norm_score < 0.45` | 🟡（用户建议值；**必须用 norm_score**，不是 best_score） |
| 变焦事件 | `|α-1| > 0.03` | 🟡（用户建议值） |
| TRACK 态 factor | **4.0**（= 上游训练值） | 🟢 **红线**：推理端单边放大 = 分布漂移（`docs/04` §2.4） |
| 路径 C 检测器置信度门限 | `detector_conf_thr = 0.25` | 🟡 **待标定**（第三波新增，未扫描） |
| 路径 C 每帧最多验证候选数 | `detector_max_cands = 8`（每个候选 = 1 次 search 图前向） | 🟡 **待标定**（代价直接决定 ms/帧） |
| 路径 C 检测器输入尺寸 | `detector_imgsz = 640` | 🟡 |
| 路径 C 候选尺度夹取 | 锚点尺度的 `[0.5, 2.0]` 倍 | 🟡（防分布漂移） |
| 路径 C 运动一致性门限 | 候选中心距惯性卡尔曼预测 ≤ `600 px` | 🟡 **待标定** |
| 路径 C 类别过滤 | `detector_class_filter = ""`（空 = 不过滤 COCO 类） | 🟡 |
| GMC 内点率硬门控 | `gmc_min_inlier_ratio = 0.35` | 🟡 **待标定**（决策 1；不达标 ⇒ 退化为零位移） |
| GMC 背景覆盖度硬门控 | `gmc_cover_grid = 4` × `gmc_min_cover_cells = 6` | 🟡 **待标定**（前景主导 ⇒ 不达标） |
| GMC 内点残差上限 | `gmc_max_residual_px = 2.0`（估计尺度像素） | 🟡 **待标定** |
| GMC 光流输入尺寸 | `gmc_target_size = ()`（空 = 用 `gmc_downscale`；`(160,90)` = 端侧预算代理） | 🟡 |
| 重捕 Z0 余弦相似度门限 | `recapture_z0_sim_thr = 0.50` | 🟡 **待标定**（决策 1/4；不达标 ⇒ 保持 LOST） |
| 重捕类别一致性锁 | `recapture_class_lock = ""`（空 = 不锁） | 🟡 只有**业务检测器**可用；DTB70/UAV123 无类别标注 ⇒ 默认空 |

🔴 **倍率纪律**：`TRACK` 态**默认恒 4.0**。用户要求的「变焦时临时撑到 5.5~6.0」实现为**独立实验臂 A4**（明确标注分布漂移风险），**不进默认配置**；
`docs/04` §5 步 9「训练倍率对齐」是硬门，未做之前不得把推理端倍率当交付配置。

### 1.3 与用户建议值的差异（**必须让用户看见**）

| 用户建议 | 本工程处理 | 理由 |
|:--|:--|:--|
| `score < 0.35` 进 SEARCHING | 默认用 `norm_score < 0.30` 连续 2 帧（🟢 帧数有出处） | 裸 score 被 Hann 窗污染（§1.1）；0.35 作为扫描档之一 |
| PSR 骤降进 SEARCHING | **不实现 PSR** | `docs/04` §3.2：先上 norm_score + uniqueness |
| 目标中心触边进 SEARCHING | **实现**为独立判据（中心距画面边界 < 半个搜索域） | `docs/04` §2.1 语义 3：越界补零 ⇒ 目标贴边是独立失败类 |
| 冻结模板更新 | **ORTrack 无在线模板更新** ⇒ 该动作是 no-op；改为「冻结搜索窗尺度策略 + 标记 ambiguous + 靠惯性速度滑过」 | `docs/02` §3.1 已核实两棵树都无 update |
| 调用现有检测器重捕获 | 实现**路径 A（局部重检，factor 6.0）**为默认；路径 C（`yolov8s` COCO 全图检测 + 48 px 运动一致性 + norm_score 复核）为**可选臂**，未验证前不进默认 | `docs/04` §4.1 代价排序；检测器域匹配未验证 |

---

## 2. 臂定义（同源受控 A/B：**同一份帧、同初始化框、一次只切一个变量**）

| 臂 | GMC | 状态机(HOLD/REDETECT) | 卡尔曼门控+双峰冻结 | 尺度限幅+低分冻结 | 变焦动态倍率 | 输出策略 |
|:--|:--:|:--:|:--:|:--:|:--:|:--|
| **A0** baseline | ✗ | ✗ | ✗ | ✗ | ✗ | 每帧出框 |
| **A1** +GMC | ✓ | ✗ | ✗ | ✗ | ✗ | 每帧出框 |
| **A2** +状态机 | ✓ | ✓ | ✗ | ✗ | ✗ | **coast**（HOLD/REDETECT 期间输出惯性外推框，**保持锚点密度**） |
| **A3** +门控+尺度 | ✓ | ✓ | ✓ | ✓ | ✗ | **coast** |
| **A4** +变焦倍率 | ✓ | ✓ | ✓ | ✓ | ✓（`|α-1|>0.03` ⇒ 5.5） | coast |
| **A5** 无输出策略 | ✓ | ✓ | ✓ | ✓ | ✗ | **no-output**（HOLD/REDETECT 期间**不出框**） |
| **A6** +检测器重捕获 | ✓ | ✓ | ✓ | ✓ | ✗ | coast；`redetect_global_mode=detector`（**与 A3 只差这一个变量**） |
| **A7** +GMC 置信门控 | ✓ | ✓ | ✓ | ✓ | ✗ | coast；`gmc_conf_gate=True`（内点率 / 背景覆盖度 / 残差硬门控，不达标 ⇒ **零位移**） |
| **A8** +重捕 Z0 校验 | ✓ | ✓ | ✓ | ✓ | ✗ | coast；`recapture_z0_gate=True`（候选 vs **初始冻结模板 Z0** 余弦相似度不达标 ⇒ **不重捕**） |
| **A9** = A3 + 两者（**候选交付形态**） | ✓ | ✓ | ✓ | ✓ | ✗ | coast；`gmc_conf_gate=True` + `recapture_z0_gate=True` |
| **A10** = A9 + 光流固定 160×90 | ✓ | ✓ | ✓ | ✓ | ✗ | coast；`gmc_target_size=(160,90)`（**端侧预算代理实验**，板端未测） |

🔴 **A5 改变输出覆盖率** ⇒ 按 `skills/tracker-gatekeeper` §4.3，**必须**与同锚点密度对照臂 **A3** 一起报，且分母写清；
**禁止**只报 A5 的头条数字。

---

## 3. 数据与分母

| 数据 | 路径 | GT | 用途 |
|:--|:--|:--|:--|
| DTB70（70 序列 / 15 777 帧） | `/mnt/data/siping/datasets/manu/DTB70/DTB70` | ✅ `groundtruth_rect.txt` | **定量判据**（含 `Gull2`） |
| 吊舱 5 条问题 run（各 180 帧） | `/mnt/data/siping/gimbal_sot/video/VIDEO0000{9,11,13,15}_n0_180.mp4` + `memory.md` §5 的 init bbox | ❌ **无 GT** | **只能定性 + proxy**（逐帧位移 / 面积 / score / 状态切换），**不得当指标** |

- 5 条问题 run 与 init bbox（`memory.md` §5 四，逐字复制）：
  `v11_suv` `442,695,168,82`｜`v13_whitecar` `505,420,190,85`｜`v13_rider` `165,590,40,90`｜`v15_rider` `1318,435,55,105`｜`v09_ir_car` `238,203,30,27`
- 🔴 **无 GT 的 5 条不得用来下「精度提升」结论**；它们只用于「看效果」（OSD 前后对比）与失效模式复核。

---

## 4. 指标口径（逐帧量，报 p50/p95，分母写清）

| 指标 | 定义 | 分母 |
|:--|:--|:--|
| **AUC / P@20px / P_Norm** | 上游 `metrics.py` 口径（序列等权平均） | 70 序列 |
| **中心误差 CE** | `‖pred − gt‖`，报 **p50 / p95** | 有输出帧 / GT 帧（两个口径都报） |
| **跟丢帧 / 率** | `CE > 20 px` **或** 该帧无输出 | **GT 帧数**（写死） |
| **跳出搜索窗帧** | 目标中心落在**该帧实际使用的** search crop 之外 | GT 帧数 |
| **覆盖率** | 有输出帧数 / GT 帧数 | — |
| **重捕命中率** | REDETECT 触发后 **N=10** 帧内重新锁回 TRACK 的比例 | REDETECT 触发次数 |
| **假重检率** | REDETECT 触发但从未重捕的比例 | REDETECT 触发次数 |
| **重捕延迟** | 触发 → 重新锁定的帧数 / ms | 命中次数 |
| **GMC 失败率** | RANSAC 内点不足 ⇒ 回退单位变换的帧比例 | GT 帧数 |
| **proxy（无 GT 5 条）** | 逐帧位移 p50/p95、面积比 max、状态切换次数、`norm_score` p50 | 帧数 |

🔴 **帧数权重审计前置**：下结论前先报各序列帧数权重；长序列未进样本前不得下结论（`tracker-gatekeeper` §3 末）。

---

## 5. 判定漏斗（**绝不加权求和**）

### 一级红线（一票否决）

| 门 | 判据 | 等级 |
|:--|:--|:--|
| **R1 不改模型** | harness 臂在「GMC 关 + 状态机关 + 门控关 + factor=4.0」配置下，逐帧框与 A0 **逐位一致**（或 IoU ≥ 0.999） | 🟢 |
| **R2 产物格式** | 每序列：`txt` 行数 == 帧数、每行 4 字段、无 NaN / 负宽高；`diag` 行数 == 帧数 | 🟢 |
| **R3 判据取数** | 状态机与冻结判据**只用 `norm_score`**（`diag` 里必须同时落 `best_score` 与 `norm_score` 供审计） | 🟢 |
| **R4 不退化** | 在**同锚点密度**对照臂（coast）上：全局 AUC ≥ A0 − **0.30 pp**，且不得有 ≥ **3** 条序列 AUC 下降 > **5** pp | 🟡 容差待标定 |
| **R5 覆盖率诚实** | 任何覆盖率 < 100% 的臂，必须同时给出同锚点密度对照臂指标；否则判 FAIL | 🟢 |

### 二级：帕累托占优（不做加权）

在 **同域同口径** 的 {AUC↑, P@20px↑, 跟丢率↓, 跳出搜索窗帧↓, 重捕命中率↑} 上取**帕累托极大集**。

### 三级：同基准效用

🔴 **本工程业务门（跟丢率 / FAR / 交付线）尚未定义** ⇒ 本轮**不做三级判决**，报告必须写「业务门待定义」。

### 反向判据（防偷偷放松口径）

- 判定器必须**同时**检查：分母 = GT 帧数、覆盖率、coast 与 no-output 两个口径。
- 判定器必须检查 **`best_score` 未被用作任何门限**（只允许出现在 diag 里供审计）。
- 判定器必须检查 **TRACK 态 factor 恒为 4.0**（A4 除外，且 A4 必须显式标注）。
- 判定器本身要被审计：报告正文由产物**现场生成**，禁止手抄。

---

## 6. 跑法（可复制命令）

```bash
# 服务器（conda env track；每卡一个臂，臂内串行）
cd /mnt/data/siping/gimbal_sot/code
python gimbal_harness_run.py --arm A3 --dataset dtb70 --out /mnt/data/siping/gimbal_sot/out/harness/A3
python gimbal_harness_run.py --arm A3 --clip /mnt/data/siping/gimbal_sot/video/VIDEO00013_n0_180.mp4 \
    --init-bbox 165,590,40,90 --tag v13_rider --out /mnt/data/siping/gimbal_sot/out/harness/A3

# 指标 + 判定（只吃产物）
python harness_metrics.py --arm-dir <...>/A3 --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70
python harness_judge.py --arms A0,A1,A2,A3,A4,A5 --root /mnt/data/siping/gimbal_sot/out/harness
```

---

## 7. 明确「未规定 / 未做」

| # | 项 | 状态 |
|:--|:--|:--|
| 1 | 🟡 门限的**验证集扫描** | 本轮做**受限扫描**（单变量、验证子集），**未做全网格**；未标定项**不得写进交付说明** |
| 2 | 训练倍率对齐（`docs/04` §5 步 9） | ❌ 未做（需重训）⇒ A4 只是实验臂 |
| 3 | 动态模板（步 10）+ 极性翻转外部信号 | ❌ 未做（需重训 + 吊舱接口） |
| 4 | 路径 C 全图检测器 | 可选臂；检测器域匹配未验证 |
| 5 | 板端时延 | ❌ 未测；本轮 ms/帧 = 服务器 GPU FP32 |
| 6 | 陀螺前馈 | ❌ 无吊舱 IMU 数据 ⇒ 只做视觉 GMC（`docs/02` §1 实施要点 2：前馈优先，视觉兜底） |

---

## 8. 实现层修正记录（2026-12-10 · 第三波）

🔴 **以下三条是「实现 bug 修复」，不是判据放松**；判据（门限 / 红线定义 / R4 容差）**一字未改**。

| # | 问题 | 修正 | 影响 |
|:--|:--|:--|:--|
| 1 | **diag 记账语义错**：`state` 列记的是**帧末状态**，重捕帧（裁图用 HOLD/REDETECT 的 5.0/6.0）在帧末已被改回 `TRACK` ⇒ judge 的 R3「TRACK 态必须 factor=4.0」把**重捕帧**误判为违规（第二波实测：A2 11 帧 / A3 14 帧 / A5 14 帧，非重捕帧 0 违规） | `src/gimbal_harness.py` 增记 **`state_used` = 裁图/前向时实际使用的状态**（原 `state` 列保留不动）；`scripts/harness_judge.py` 的 R3 改用 `state_used`，并对**缺该列的旧臂**打 legacy 提醒 | 旧臂（A0/A0h/A1/A2/A4/A5 与第二波 A3）的 R3 判定**是用有 bug 的记账算出来的**，其「R3 FAIL」结论**作废**；第三波重跑的 A3 与新增的 A6 才带 `state_used`。旧 A3 产物已另存为 `out/harness/A3_legacy_wave2_20261209/` 备查 |
| 2 | **runner 写 diag 崩**：`_diag.csv` 的 fieldnames 取自本地构造的第 0 帧 dict（`keys = list(diags[0].keys())`），wrapper 后续新增的列（`state_used` / `det_*`）不在其中 ⇒ `ValueError: dict contains fields not in fieldnames` ⇒ **每条序列都判 FAIL**（第三波冒烟首次实测：0 条成功） | `scripts/gimbal_harness_run.py` 改为**全帧键并集** + 按首个有该键的帧的值类型补默认值（int→0 / float→nan / str→空串） | 修复后冒烟：A0 / A0h / A6 全部 0 失败；**A0 vs A0h 逐帧 IoU 1.000000、中心差 0.0000 px ⇒ R1 仍成立** |
| 3 | **路径 C 检测器接入**：`redetect_global_mode=detector`（保留 `grid`），检测器以**子进程**跑在 `uav` env（`ultralytics` 不在 `track` env），JSON-lines 协议、stdout 只给 JSON | 新增 `scripts/gimbal_detector_worker.py`；`src/gimbal_harness.py::DetectorClient` | 新臂 **A6 = A3 + detector**；检测器**只推理**，不训练 |

🔴 **R4 容差（退化序列 < 3 条）本轮未改**；A3 的 5 条退化序列机理见 `docs/09-A3退化序列机理表.md`（机器生成）。

---

## 9. 业务门 + Dev/Blind 协议（2026-12-10 用户拍板，**判据先落盘**）

### 9.1 三级业务门（四项交付硬指标）

| 门 | 指标 | 门限 | 可测性 |
|:--|:--|:--|:--|
| **B1** | 跟丢率（脱靶帧占比）= `lost_any` / 有效 GT 帧 | **≤ 10.0%** | ✅ `scripts/harness_business_gate.py` |
| **B2** | 假重捕 / 换目标误锁率 | **≤ 3.0%** | ⚠️ 代理口径 = 「TRACK 态且与 GT **IoU = 0**」的帧占比；🔴「与独立目标碰撞」**不可测**（DTB70/UAV123 只有单目标 GT） |
| **B3** | 框面积异常膨胀率（`A_t / A_0 > 3.0`，**非变焦帧**） | **≤ 2.0%** | ✅ 用 diag 的 `zoom_event` 排除变焦帧；🔍 另报**诊断**（非门限）：`预测面积 / GT 面积 > 3.0` 的帧占比 |
| **B4** | 端侧实时性（RK3588 / Hi3519A INT8）：端到端 **≤ 33.0 ms**（≥30 fps），外挂控制环 **≤ 5 ms**（光流 160×90） | — | ❌ **未测**（未导出、未上板）；服务器 RTX 4090 D FP32 的 ms/帧**只作参考，不是板卡数** |

🔴 **B4 未测 ⇒ 业务门不完整 ⇒ 任何臂都不得当交付配置**；B1–B3 可测，但 B2 是代理口径。

### 9.2 Dev / Blind 协议（死守 `LEAK = 0`）

- **DTB70 = Dev（开发集）**：**正式冻结**。后续所有超参 / 门限微调**只在 DTB70 上做**。
- **UAV123 = Blind（泛化测试集）**：**完全未接触**（本工程此前的所有调参都在 DTB70 上）。
  - 服务器可用性（`scripts/prepare_uav123_blind.py` 机器盘点）：上游清单 **123** 条 sub-sequence，
    **实际可用 71 条**（帧 + 标注齐全、帧数与 GT 行数一致、首帧 GT 有效），**52 条缺帧目录**（AVTrack 副本只含 71 个帧目录）；
    帧数合计 **58 262**，GT 行数 **58 262**，**GT 为 NaN（目标不在画内）692 帧**。
  - 🔴 **NaN 帧必须从精度分母剔除**（`harness_metrics.py --gt-nan-policy exclude`，内部用 TaCo 的 `dataset="uav"` 口径）；
    否则 NaN 帧会被算成「跟丢」或「成功」，指标不可信。
  - 🔴 **Blind 只用于报告泛化，不得用来选臂 / 调门限**（否则就是泄漏）。候选交付臂必须在看 Blind 之前定死。
- **每次发版必须同时报 `DTB70 (Dev)` 与 `UAV123 (Blind)` 双分数。**

### 9.3 组件退役 / 处置（决策 4）

- **A6（通用 COCO `yolov8s` 检测器）退役**：非调参 66 序列上低于 A3；`v13_rider` 零 `person` 候选、0 重捕。
  **不进交付**。替换方案必须是**业务自训检测器**（覆盖红外/可见光小目标、俯视骑手/行人/车辆），并强制两道过滤：
  ① **类别一致性锁**（`recapture_class_lock`）；② **初始冻结模板 Z0 相似度门**（`recapture_z0_gate`）。
- **A1（裸 GMC）/ A4（变焦倍率）不加门控不得使用**：A1 在全 70 上 AUC 67.11 < baseline、跳出窗 843 > 558；
  A4 比 A3 倒退 0.39 pp。GMC 必须带 §1.2 的置信门控（即 A7/A9/A10）。

### 9.4 R4 处置（决策 1）

- **R4 容差保持 `< 3 条`（退化 > 5 pp）硬门禁**，**不许为了凑绿灯放宽**（改尺子凑及格）。
- 靠**修机理**把退化序列压进 3 条以内：GMC 置信门控（A7）、重捕 Z0 外观校验（A8），两者合并为 **A9**。

---

## 10. 第五波机理修复：GMC 目标框排除（2026-12-10，**跑前落盘**）

### 10.1 动机（来自第四波产物，不是凭空设想）

- `docs/09` + `judge_wave4`：A3 的 5 条退化里，`Surfing04` / `Kiting` 在 **A1（只 GMC）** 就掉 ⇒ 来自 GMC。
- 第四波门限标定诊断（`scripts/harness_gate_calib.py` → `out/gate_calib.md`，机器生成）：
  A7 的 GMC 置信门控在 `Surfing04` / `Kiting` / `Animal2` / `Animal3` 上**被拒帧占比 0.00%**
  ⇒ 这类序列是「**统计量过关、但运动估计是错的**」（前景主导时内点率 / 覆盖度 / 残差都可能正常），
  **置信门控抓不住**。
- 同时 A7 的门控把 GMC 关得太狠 ⇒ 新增 `Horse1` / `Surfing06` / `Surfing12` 退化（净 5 → 7）。

### 10.2 机理改动（**只改 harness，不改上游、不改任何门限**）

- `src/gimbal_harness.py::GlobalMotionCompensator.estimate(prev, cur, exclude_box=None)`：
  `exclude_target=True` 时**剔除落在上一帧目标框（外扩 `gmc_exclude_margin`）内的角点**，只用背景角点估计 `H_{t-1→t}`；
  剔除后角点 < `gmc_min_inliers` ⇒ **退化为零位移**（新增 reject 码 `8`）。
- 新 diag 列 **`gmc_excl`**（被剔除角点数），用于事后核对。
- 新配置：`gmc_exclude_target: bool = False`、`gmc_exclude_margin: float = 0.15`（🟡 待标定）。

### 10.3 新臂（与既有臂**只差一个变量**）

| 臂 | 定义 | 对照臂 |
|:--|:--|:--|
| **A11** | A3 + `gmc_exclude_target=True` | **A3**（单变量） |
| **A12** | A3 + `gmc_exclude_target` + `gmc_conf_gate` + `recapture_z0_gate` | **A9**（单变量：只多目标框排除） |

### 10.4 合成数据自检（跑前，服务器 `track` env，已实测）

真值 `M_true = (6.0, -3.0)`；前景大块反向运动 `(-20, +15)`：

| 配置 | 估计平移 | 内点率 | 残差 |
|:--|:--|--:|--:|
| 不排除（现状） | `(5.61, -2.25)` | 0.321 | 1.565 |
| **排除目标框** | **`(6.00, -3.06)`** | 0.947 | 0.114 |

整框排除（角点全被剔除）⇒ `reject=8` + 零位移回退（已实测）。

### 10.5 判据（**与第四波完全一致，一字未改**）

- 一级红线 R1–R5（本文 §3）+ **R4 容差 `< 3 条`（退化 > 5 pp）不放宽**；
- 三级业务门 B1–B4（§9.1）；**B4 板端未测 ⇒ 仍不得当交付配置**；
- **Dev = DTB70**（所有扫描只在这里做）；**Blind = UAV123 子集只用于报泛化，不得用于选臂 / 调门限**；
- 门限扫描一律**单变量**（`scripts/harness_run_scan_arm.sh`），产物落 `out/harness/<NAME>/`。

### 10.6 明确「未做」

- 板端导出 / 数值对齐 / 板端时延（B4）**未做**；`gmc_exclude_margin` **未标定**（默认 0.15）；
- 未 `git add / commit / push`。

---

## 11. 第五波补充扫描（V 系列，2026-12-10，**跑前落盘**）

### 11.1 触发依据（**全部来自产物，不是拍脑袋**）

`judge_wave5`（早期判定，A0/A0h/A3/A9/A11/A12）实测退化序列：

| 臂 | AUC | 退化序列 |
|:--|--:|:--|
| A3 | 69.80 | Animal2 / Animal3 / Kiting / Surfing04 / Yacht2（5 条） |
| A9 | 69.33 | Animal2 / Animal3 / Horse1 / Kiting / Surfing04 / Surfing06 / Surfing12（7 条） |
| **A11**（A3 + 目标框排除） | 68.77 | Animal2 / Animal3 / Motor1 / Surfing04 / Surfing12 / Yacht2（6 条） |
| **A12**（A9 + 目标框排除） | 68.12 | Animal2 / Animal3 / ChasingDrones / Surfing04 / Surfing06 / Surfing12（6 条） |

结合 `docs/09` 机理表（哪一步开始掉）：

- **Yacht2** = GMC 掉一部分 + A3 一次**假重捕后锁死** ⇒ **置信门控已修好**（A7/A9/A12 不再退化）；
- **Kiting** = A1（纯 GMC）就掉 ⇒ **目标框排除已修好**（A11/A12 不再退化）；
- **Animal2** = A1/A2 反而更好（40.46 → 50.34），**A3 崩到 27.61** ⇒ 来自**卡尔曼门控 / 尺度守卫**（A3：`size_frozen` 60 帧、`lost` 93）；
- **Animal3** = **A2 掉**（38.11 → 30.90）⇒ 来自**迟滞状态机**（A3：`size_frozen` 105 帧、`lost` 191、`recap_false` 1）；
- **Surfing04** = **A1 就掉**（62.90 → 54.85），A3 全程 TRACK、`area_max` 11.94 ⇒ GMC 把搜索窗推偏，**置信门控与目标框排除都没抓住**。

### 11.2 扫描设计（**单变量、底座 = A12、只在 Dev 上做**）

| 臂 | 底座 | 单变量 override | 目标 |
|:--|:--|:--|:--|
| **V1** | A12 | `gmc_min_inlier_ratio=0.20` | 放宽内点率门（Yacht2 内点率 p50=0.149 仍会被拒），救回被门控误关的 Surfing06 / Surfing12 |
| **V2** | A12 | `gmc_min_cover_cells=4` | 放宽背景覆盖度门（当前 6 ⇒ 拒 8.25% 帧） |
| **V3** | A12 | `gate_sigma_cells=6.0` | 放宽卡尔曼运动门（Animal2） |
| **V4** | A12 | `scale_rate=0.20` | 放宽尺度变化率限幅（Animal2） |
| **V5** | A12 | `hold_in_thr=0.20` | 放宽状态机进入 HOLD 的门限（Animal3） |
| **V6** | A12 | `low_score_freeze_thr=0.30` | 减少低分冻结宽高（Animal2 `size_frozen` 60 / Animal3 105 帧） |

### 11.3 判据（**与第四 / 第五波一字不差**）

- R1–R5 + **R4 容差 `< 3 条`（退化 > 5 pp）不放宽**；业务门 B1–B4（§9.1），**B4 板端未测**；
- **Dev = DTB70**；**Blind 不得用于选臂 / 调门限**（§9.2）；
- 产物落 `out/harness/V*/`，判定落 `out/harness/judge_wave5c/`；报告由 `scripts/harness_wave5_report.py` 现场生成。

### 11.4 明确「未做」

- 未做全网格扫描；`gmc_exclude_margin` 只扫了 0.30（S7），未扫 0.05；
- 板端导出 / 数值对齐 / 板端时延（B4）**未做**；未 `git add / commit / push`。

### 11.5 追加两个臂（2026-12-10 11:15，**跑前落盘**）

| 臂 | 底座 | override | 依据 |
|:--|:--|:--|:--|
| **V7** | A12 | `gmc_exclude_margin=0.05` | S7（margin=0.30）实测**更差**（9 条退化）⇒ 反向验证更紧的排除框是否减少 `Motor1` / `Surfing12` / `ChasingDrones` 类新增退化 |
| **V8** | A11 | `recapture_z0_gate=true,recapture_z0_sim_thr=0.80` | 🔴 **S6（`A11 + recapture_z0_sim_thr=0.80`）实测与 A11 逐位相同**（A11 的 `recapture_z0_gate=False`，只改门限**不打开开关** ⇒ no-op）；V8 **显式打开开关**，针对 A11 仍退化的 `Yacht2`（假重捕锁死） |

判据与 §11.3 一字不差；产物落 `out/harness/{V7,V8}/`，判定落 `out/harness/judge_wave5d/`。

### 11.6 留一法消融（X 系列，2026-12-10 11:16，**跑前落盘**）

**动机**：`docs/09` 显示 `Animal2` 在 A1/A2 反而更好（40.46 → 50.34）、**A3 崩到 27.61**；`Animal3` 在 **A2 掉**（38.11 → 30.90）。
A3 = A2 + `kalman` + `motion_gate` + `scale_guard` 三个开关 ⇒ 需要**留一法**确认到底是哪一个把这两条序列打崩（`size_frozen` 分别 60 / 105 帧）。

| 臂 | 底座 | 单变量 override | 检验假设 |
|:--|:--|:--|:--|
| **X1** | A3 | `scale_guard=false` | 尺度变化率限幅 + 低分冻结宽高是主因 |
| **X2** | A3 | `motion_gate=false` | 响应图高斯运动加权（双峰竞争）是主因 |
| **X3** | A3 | `kalman=false` | 惯性系卡尔曼门控是主因 |

判据与 §11.3 一字不差（R4 容差 `< 3 条` 不放宽；Dev only；Blind 不参与选臂）；产物 `out/harness/{X1,X2,X3}/`，判定 `out/harness/judge_wave5e/`。
🔴 这是**消融诊断**，不是「关掉组件就交付」：若某组件关掉后 R4 达标，仍须说明它在哪类场景下必须保留（或改成受门控版本）。

### 11.7 组合候选（W 系列，2026-12-10 11:47，**跑前落盘**）

**依据（单变量实测）**：

| 臂 | AUC | 退化序列 | 结论 |
|:--|--:|:--|:--|
| A3 | 69.80 | Animal2 / Animal3 / Kiting / Surfing04 / Yacht2（5） | 基准 |
| A12 | 68.12 | Animal2 / Animal3 / ChasingDrones / Surfing04 / Surfing06 / Surfing12（6） | 目标框排除 + 置信门控**修好 Yacht2 / Kiting**，但新增 3 条 |
| **V6** = A12 + `low_score_freeze_thr=0.30` | **69.65** | Animal2 / Animal3 / Kiting / Surfing04（**4**） | **当前最好**：把 A12 新增的 3 条全修回（AUC 69.65），但 `Kiting` 退化回归 |
| V1 = A12 + `gmc_min_inlier_ratio=0.20` | 68.38 | Animal2 / Animal3 / Surfing04 / Surfing06 / Surfing12（5） | `Kiting` 不退化 |
| V2 = A12 + `gmc_min_cover_cells=4` | 69.05 | Animal2 / Animal3 / Surfing04 / Surfing06 / Surfing12（5） | `Kiting` 不退化 |
| S4 = A8 + `recapture_z0_sim_thr=0.80` | 69.80 | 与 A3 **逐位相同**（5） | 🔴 **Z0 门在 Dev 上零效果**（Yacht2 上 veto 41/47 候选，但 AUC / 跟丢 / B1–B3 全部不变，ms/帧 34.47 → **52.86**） |

**组合候选（底座 A12，V6 的 `low_score_freeze_thr=0.30` + 另一个已单独验证过的变量）**：

| 臂 | override | 目标 |
|:--|:--|:--|
| **W1** | `low_score_freeze_thr=0.30,gmc_min_inlier_ratio=0.20` | V6 的 4 条 + V1 的「Kiting 不退化」⇒ 目标 3 条 |
| **W2** | `low_score_freeze_thr=0.30,scale_rate=0.20` | 若 V4（尺度限幅）能修 `Animal2` |
| **W3** | `low_score_freeze_thr=0.30,gate_sigma_cells=6.0` | 若 V3（运动门）能修 `Animal2` |
| **W4** | `low_score_freeze_thr=0.30,hold_in_thr=0.20` | 若 V5（状态机）能修 `Animal3` |

判据与 §11.3 一字不差（R4 `< 3 条` 不放宽；Dev only；Blind 不参与选臂）；产物 `out/harness/W*/`，判定 `out/harness/judge_wave5f/`。

### 11.8 追加组合候选（W5–W7，2026-12-10 12:04，**跑前落盘**）

**新证据（本轮实测）**：

| 臂 | AUC | 退化序列 | 读法 |
|:--|--:|:--|:--|
| **V5** = A12 + `hold_in_thr=0.20` | 69.45 | Animal2 / ChasingDrones / Surfing04 / Surfing06（**4**） | **修好 `Animal3`（状态机）** |
| **V6** = A12 + `low_score_freeze_thr=0.30` | 69.65 | Animal2 / Animal3 / Kiting / Surfing04（**4**） | **修好 `ChasingDrones` / `Surfing06` / `Surfing12`** |
| V3 = A12 + `gate_sigma_cells=6.0` | 68.91 | 6 条 | 运动门放宽**更差**（且 ms/帧 63.8） |
| V4 = A12 + `scale_rate=0.20` | 68.62 | 8 条 | 尺度限幅放宽**更差** |
| **X1** = A3 + `scale_guard=false` | 68.46 | **9 条** | 🔴 尺度守卫**必须保留**（关掉更差） |
| **X2** = A3 + `motion_gate=false` | 68.10 | **9 条** | 🔴 运动门**必须保留**（关掉更差） |

⇒ **W4 = A12 + `hold_in_thr=0.20` + `low_score_freeze_thr=0.30`（V5 ∩ V6）是当前最有希望的组合**；W5–W7 在其上各再加一个已单独验证过的变量：

| 臂 | override | 目的 |
|:--|:--|:--|
| **W5** | `hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_min_inlier_ratio=0.20` | 再叠 V1（`Kiting` 不退化） |
| **W6** | `hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_min_cover_cells=4` | 再叠 V2（`Kiting` 不退化、AUC 更高） |
| **W7** | `hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.05` | 再叠更紧的目标框排除（S7 显示 0.30 更差） |

判据与 §11.3 一字不差；产物 `out/harness/W*/`，判定 `out/harness/judge_wave5g/`。

### 11.9 最后一轮组合候选（Y 系列，2026-12-10 12:36，**跑前落盘**）

**当前最优（`judge_wave5g` 实测）**：

| 臂 | override（底座 A12） | AUC | 退化序列 |
|:--|:--|--:|:--|
| **W7** | `hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.05` | 69.07 | Animal2 / Car6 / Surfing04（**3 条**，R4 要求 **< 3** ⇒ 仍 FAIL） |
| V6 / W1 / W4 / W5 / W6 | （V6 或 V6+1 变量） | 68.68~69.78 | 4 条 |
| A3 | — | 69.80 | 5 条 |

**Y 系列 = 在 W7 上再动一个已单独验证过的变量 / 排除框外扩比例插值**（目标：把 3 条压到 **≤ 2 条**）：

| 臂 | override | 依据 |
|:--|:--|:--|
| **Y1** | W7 + `gmc_min_inlier_ratio=0.20` | V1 单变量证据（放宽内点率门） |
| **Y2** | W7 + `gmc_min_cover_cells=4` | V2 单变量证据（放宽覆盖度门） |
| **Y3** | `hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.03` | margin 0.05（W7=3 条）优于 0.15（W4=4 条）⇒ 再收紧 |
| **Y4** | `hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.10` | margin 0.05 与 0.15 之间插值 |

判据与 §11.3 一字不差（**R4 `< 3 条` 不放宽**；Dev only；Blind 不参与选臂）；产物 `out/harness/Y*/`，判定 `out/harness/judge_wave5h/`。
🔴 **本轮为最后一轮扫描**：无论结果如何都按产物如实汇报，不再放宽 R4、不再用 Blind 选臂。

---

## 12. 第六波：尺度冻结上限 + 非 TRACK 尺寸松弛（2026-12-10 13:0x，**跑前落盘**）

### 12.1 触发依据（**逐帧 diag 证据，不是猜**）

`Animal2`（A0=40.46）在各臂上的 AUC 与逐帧中间量：

| 臂 | AUC | size_frozen 帧 | HOLD / REDETECT 帧 | 读法 |
|:--|--:|--:|:--|:--|
| **A2**（无 kalman / motion_gate / scale_guard） | **50.34** | **7** / 149 | 5 / 2 | 尺寸基本不被锁死 ⇒ 正常 |
| A3 | 27.61 | **60** / 149 | 10 / 11 | 尺寸被长期冻结 ⇒ 目标变大后裁图失配 |
| **W7**（第五波最优） | 29.27 | **65** / 149 | 5 / **56** | 非 TRACK 态**强制锚点尺寸** ⇒ REDETECT 空转 56 帧、0 重捕 |

⇒ 机理缺陷有两条：① **TRACK 态低分冻结宽高没有上限**（`low_score_freeze_thr` 触发后一直冻）；
② **非 TRACK 态强制沿用锚点尺寸**，候选框尺度不同也无法被接受 ⇒ 重捕失败。
（`docs/09` 的 `Animal2` 行 `size_frozen=60`、W7 `REDETECT 56` 与本表一致。）

### 12.2 机理改动（**只改 harness，不改上游、不改任何既有门限**）

- `scale_freeze_max_frames: int = 0`（0 = 旧行为）：TRACK 态**连续**低分冻结达到上限后，本帧**放行**尺寸更新（仍受 `scale_rate` 限幅）。
- `nontrack_size_relax: float = 0.0`（0 = 旧行为）：非 TRACK 态不再强制锚点尺寸，改为把候选尺寸**夹在锚点 ±relax 内**。
- 新 diag 列：`freeze_streak`（当前连续冻结帧数）、`size_relaxed`（非 TRACK 态尺寸是否被夹）。

### 12.3 新臂（底座 = 第五波最优 W7 的等价 override）

| 臂 | 底座 | override | 检验 |
|:--|:--|:--|:--|
| **Z1** | A3 | `scale_freeze_max_frames=8` | **单变量对照**（与 A3 只差这一个变量） |
| **Z2** | A12 | W7 三项 + `scale_freeze_max_frames=8` | 冻结上限 |
| **Z3** | A12 | W7 三项 + `nontrack_size_relax=0.30` | 非 TRACK 尺寸松弛 |
| **Z4** | A12 | W7 三项 + `scale_freeze_max_frames=8,nontrack_size_relax=0.30` | 两者合并 |

（W7 三项 = `hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.05`）

### 12.4 判据（**一字未改**）

R1–R5 + **R4 容差 `< 3 条` 不放宽**；业务门 B1–B4（§9.1），**B4 板端未测**；
**Dev = DTB70**；**Blind 不参与选臂**；产物 `out/harness/Z*/`，判定 `out/harness/judge_wave6/`。

### 12.5 明确「未做」

未做全网格；`scale_freeze_max_frames` 只试 8；`nontrack_size_relax` 只试 0.30；板端 B4 未测；未 `git add / commit / push`。

### 12.6 追加：GMC 仅在跟踪不健康时启用（Z5–Z8，2026-12-10 12:58，**跑前落盘**）

**触发依据**：`Surfing04` 在**所有** GMC 变体上都掉（A0 62.90 / A1 54.85 / A3 53.56 / 第四波最优 55.09），
且该序列**全程 TRACK**、norm_score p50≈0.59、GMC `gmc_valid=157/158`、位移 p50 5.7 px（置信统计全部过关）
⇒ 属「**自信地算错**」（波浪背景运动被当成相机运动），置信门控 / 目标框排除 / 分数骤降回退（实测触发 0 次）都抓不住。

**机理**：`gmc_only_when_low_score=True` 时，**上一帧 norm_score ≥ `gmc_low_score_thr`（跟踪健康）⇒ 本帧不跑 GMC**
（零位移，reject 码 `9`、diag 列 `gmc_skip`），只在分数掉下来 / HOLD / REDETECT 时补偿。
冒烟（服务器，`A3 + thr=0.45`）：`Surfing04` 158 帧中 **146 帧跳过 GMC**、ms/帧 34 → **16.3**；`Kiting` 129 帧中 107 帧跳过。

| 臂 | 底座 | override | 检验 |
|:--|:--|:--|:--|
| **Z5** | A12 | W7 三项 + `gmc_only_when_low_score=true,gmc_low_score_thr=0.45` | 主候选（把 `Surfing04` 从退化名单里拿掉 ⇒ W7 的 3 条 → 2 条） |
| **Z6** | A12 | W7 三项 + `gmc_only_when_low_score=true,gmc_low_score_thr=0.35` | 更保守门限（只在更不健康时补偿） |
| **Z7** | A3 | `gmc_only_when_low_score=true,gmc_low_score_thr=0.45` | **单变量对照**（与 A3 只差这一个变量） |
| **Z8** | A12 | W7 三项 + `scale_freeze_max_frames=8,nontrack_size_relax=0.30,gmc_only_when_low_score=true,gmc_low_score_thr=0.45` | 三个新机理合并 |

判据与 §12.4 一字不差（**R4 `< 3 条` 不放宽**；Dev only；Blind 不参与选臂）；产物 `out/harness/Z5..Z8/`，判定 `out/harness/judge_wave6b/`。

### 12.7 追加：GMC 净收益复核（Z9–Z12，2026-12-10 13:18，**跑前落盘**）

**触发依据（全部来自产物）**：

| 事实 | 证据 |
|:--|:--|
| **A1（只开 GMC）净负**：AUC 67.11 < A0 67.21，退化 4 条、跳出窗 843 > 558 | `judge_wave4` / 活章 §12 |
| **`Surfing04` 在所有 GMC 变体上都掉**（A1 54.85 / A3 53.56 / W7 55.09 / 最优 55.09），A0 62.90 | 逐序列 AUC |
| **「GMC 只在不健康帧开」（Z5/Z8）反而更差**：`Surfing04` 49.10（vs 恒开 55.09）、且 `Animal3` 重新退化 | `judge_wave6b` 早期判定 |
| ⇒ 「有时开有时不开」造成裁剪锚点**抖动**；而 **GMC 恒开**与**完全不开**都比混合好 | Z5/Z8 vs W7 vs A0 |

**因此必须复核「GMC 组件本身在 Dev 上是否净负」**（这属于机理复核，不是放宽门限）：

| 臂 | 底座 | override | 检验 |
|:--|:--|:--|:--|
| **Z9** | A3 | `gmc=false` | A3 的三道防线**去掉 GMC**（单变量 vs A3） |
| **Z10** | A12 | W7 三项 + `gmc=false` | 第五波最优配置**去掉 GMC**（置信门控 / 目标框排除 / Z0 门随之失效） |
| **Z11** | A3 | `gmc=false,hold_in_thr=0.20,low_score_freeze_thr=0.30` | 去 GMC + 已验证有效的两个门限 |
| **Z12** | A2 | `gmc=false` | 只留迟滞状态机（下界参照） |

判据与 §12.4 一字不差（**R4 `< 3 条` 不放宽**；Dev only；Blind 不参与选臂）；产物 `out/harness/Z9..Z12/`，判定 `out/harness/judge_wave6c/`。
🔴 若「去 GMC」在 Dev 上 R4 达标，**必须**同时报：它与 `docs/00` 参考文档「GMC / 陀螺前馈」这条外挂的关系（Dev 上视觉 GMC 净负 ≠ 吊舱实机不需要；实机应改用**陀螺/IMU 前馈**或**硬件光流**）。
