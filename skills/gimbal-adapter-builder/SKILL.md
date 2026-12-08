---
name: gimbal-adapter-builder
description: |
  Implement the four gimbal-specific add-ons on top of a pinned single-object-tracking backbone without
  touching the upstream submodule: global motion compensation or gyro feed-forward for the search window,
  an enlarged search factor with a hysteresis re-detection loop, a sharpness-gated dynamic template, and
  RGB plus infrared modality-agnostic training. Load this skill whenever the user asks to 加 GMC / 接陀螺前馈 /
  调搜索倍率 / 加动态模板 / 做双光混训, or asks to plan or review the 吊舱改造. Do NOT use it for export and
  board verification (use edge-deploy-operator) or for release verdicts (use tracker-gatekeeper).
metadata:
  short-description: 吊舱 4 项外挂落地（GMC / 倍率 / 模板 / 混训）
---

# Gimbal Adapter Builder

把参考文档的 4 项「必改外挂」落成代码。**核心约束：不改 `third_party/` 上游一行**（`memory/rules.md` 〇之二）。

## 0. 落位规则（先定这个，再写代码）

| 需求 | 落位 |
|:--|:--|
| 能在外层包装 / 复用上游函数解决 | 父仓库 `src/`（待建）——**首选** |
| 必须改上游内部 | `patches/`（待建）：记录**上游 commit + 补丁 + 重放命令**；不许直接改 submodule 工作区 |
| 训练 / 微调脚本 | 父仓库 `src/`，产物落仓库外 |

## 1. 四项改造的落点（已核实，2026-12-08）

| # | 改造 | TaCo-Tracker | LightFC |
|:--|:--|:--|:--|
| 1 | GMC / 陀螺前馈 | `tracker.py:39 sample_target()` 是**纯函数**裁剪；`_BaseTaCoTracker._prepare_search()`(L179) 用 `self.state` + `self.search_factor` 调它 | `lib/test/tracker/lightfc.py:55` `sample_target(image, self.state, self.params.search_factor, ...)` |
| 2 | 搜索倍率 | 推理 `config.py:26-52`（`search_factor=4.0 / search_size=256 / stride=16`）；训练 `configs/taco_*.yaml` 的 `data.search.factor` | `lib/test/parameter/lightfc.py:21` ← `cfg.TEST.SEARCH_FACTOR`（`experiments/lightfc/*.yaml:108/109` = 4.0） |
| 3 | 动态模板 | 模板在 `initialize()` 算一次并缓存（`_prepare_template()` L169），**全仓无在线更新** | tracker **无** update 逻辑 |
| 4 | 混训增强 | `train_lib/data/` + `configs/*.yaml`（已有 `center_jitter: 3 / scale_jitter: 0.25`） | `lib/train/data/processing.py` / `transforms.py` + `experiments/*.yaml` |

## 2. 第 1 项：GMC / 陀螺前馈（**最关键，先做**）

- **机理**：吊舱抖动 = 相机光轴的全局刚体运动。在裁剪 Search Region **之前**，用 `H_{t-1→t}`
  （稀疏光流 + RANSAC 仿射，或直接吃吊舱伺服/IMU 角速度前馈）把上一帧框中心映射成当前帧预测中心，再裁图。
- **改法**：在**调 `sample_target()` 之前**替换 `self.state` 的中心。**不要改 `sample_target()` 本身**
  （ONNX / ncnn / RKNN 导出链与数值校验都依赖它）。
- **实施要点**：
  1. 估计必须在**原始帧**上做、**裁剪之前**做；不要在 resize 后的 patch 上估。
  2. **前馈优先于视觉估计**：吊舱能给出角速度/编码器时，优先「角速度 × 帧间隔 → 像素位移」（零视觉开销、无失败模式）；
     视觉 GMC 作兜底（背景稀疏时 RANSAC 会退化）。
  3. **只改中心、不改尺度**；尺度抖动交给 `search_factor` 吸收。
- **判据（不许凭感觉）**：同一段视频、同初始化框，三臂对比 `GMC off / GMC on / 陀螺前馈 on` 的
  **跳出搜索窗次数**、**中心误差 p50 / p95**、**跟丢帧数**；逐帧取证，不看单条序列的头条数字。
  「剥离 80% 抖动」是参考文档的**假设**，必须实测。

## 3. 第 2 项：搜索倍率 4.0 → 5.0~6.0 + 迟滞重检测

- 🔴 **训练 / 推理倍率必须一致**：只在推理端改 4.0→5.0 而不重训/微调，会因分布不一致掉点。
- 🟡 放大倍率的代价是**有效分辨率下降**（同一 `search_size` 覆盖更大区域 ⇒ 目标在 patch 里更小）；
  必须实测「倍率 × 精度 × 吞吐」三者取舍，**别默认越大越好**。
- **重检测可用信号（已核实）**：TaCo `_postprocess()` / `decode_center_head()`(L132) 的 score；
  LightFC `lightfc.py:64` `response_origin = self.output_window * out_dict['score_map']` 的峰值（PSR 需自行计算）。
- **状态机放外层**（不进模型图）：`TRACK` →（峰值/PSR 连续 N 帧低于维持门限）→ `HOLD`（停止更新位置、冻结模板）
  →（仍低于门限）→ `REDETECT`（全图检测器 / 大尺度滑窗）→ 命中回 `TRACK`。
- **迟滞**：进入 / 退出用不同门限防抖；`HOLD` 期间**禁止模板更新**（与第 3 项联动）。
- 🟡 门限数值必须由**验证集扫描**给出；参考文档的「0.75」是**模板更新**门限，不是重检测门限。

## 4. 第 3 项：清晰度门控的动态模板

- **现状（已核实）**：两个仓库**都没有在线模板更新** ⇒ 「锚定模板不被模糊污染」天然满足；
  真正要新增的是**受门控的动态模板**，不是「把已有更新关掉」。
- **门控条件（同时满足才更新，数值全部需标定）**：
  1. 置信度 > 门限（参考文档给 0.75，🟡 需标定）；
  2. 峰值锐度 / PSR 达标；
  3. 当前帧局部清晰度未骤降（局部梯度方差 / Laplacian 方差相对近期基线未掉超过阈值）；
  4. 不在 `HOLD` / `REDETECT` 状态；
  5. 与锚定模板的相似度未崩（防漂移到背景）。
- **TaCo 的实现代价更友好**：模板图与搜索图分离 ⇒ 更新模板 = 重跑一次 template 图（每视频一次级别的开销）。
  LightFC 需重新前向 backbone 抽模板特征（🟡 代价需实测）。
- 🔴 **红外极性翻转（白热/黑热）会让「模板相似度」判据直接失效** ⇒ 极性切换必须由**外部信号**
  （吊舱状态 / 切换事件）显式触发模板重置，**不许靠相似度自动判**（`rules.md` §九）。

## 5. 第 4 项：可见光 + 红外混合域增强训练

- **数据现状（已核实）**：两个仓库**都没有**红外 dataset 类（TaCo `datasets/` 有 uav/dtb70/lasot/lasot_ext/got10k/
  visdrone2018/uavdark135/vasttrack/nfs/tnl2k/uavdt/trackingnet；LightFC `lib/test/evaluation/` 有 otb/uav/lasot/
  lasot_ext/got10k/trackingnet/tnl2k/nfs/itb/uot/dtb/tc128/vot）⇒ **Anti-UAV410 / LasHeR 需自写 dataset 类**
  （数据侧流程见 `tracking-data-curator`）。
- **配比**：可见光 : 红外 = **1 : 1** 是**起点**不是结论；🟡 最优配比需受控 A/B，**一次只改一个变量**。
- **增强（训练期）**：① 随机灰度化 ② **红外极性反转** ③ **方向性运动模糊核** ④ **大范围随机中心偏移**。
  TaCo 已有 `center_jitter / scale_jitter` 可复用（🟡 直接加大是否等价于「中心偏移增强」需实测）。
- **判据**：必须**同源受控 A/B**；**源域（可见光）不得明显退化**；可见光 / 红外 / 混合三个口径**分别报**。
  🟡 「单模型兼容双光切换」是**目标**不是现状，达成前不得写进交付说明。

## 6. 实施顺序（先便宜后贵）

1. 第 1 项（GMC / 陀螺前馈）：不改模型、不重训 ⇒ 最快拿到「抖动是不是主因」的证据。
2. 第 2 项的迟滞状态机 + 重检测：不改模型，兜住「飞出窗 → 死锁在杂波」。
3. 第 3 项动态模板：需训练/微调配合，且要防极性翻转。
4. 第 2 项的倍率放大 + 第 4 项混训：**必须重训，最贵** ⇒ 等前几项证实主因后再投。

## 7. 记录与禁止

- 每一步都要有**可复现命令 + 执行机 + 产物路径 + 逐帧/逐序列取证**；否定性结论必须量中间量（`rules.md` §五 / §六）。
- 不改 `third_party/`；不自启训练/推理/评测（须授权）；不 push；权重与产物不入库。

参考：`docs/02-吊舱改造清单.md`、`docs/00-参考文档-吊舱SOT选型.md`、`memory/memory.md` §2、`memory/rules.md` §五 / §九。
