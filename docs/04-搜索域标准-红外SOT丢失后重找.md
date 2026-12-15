# 红外单目标跟踪「搜索域」标准（可落地版）

> **范围**：只回答一件事 —— **目标丢了以后怎么把它找回来**。
> 搜索窗口多大、怎么扩、什么时候触发重检测。
> **不涉及**：训练配方、模型选型、导出、板端验证（分别见 `mixed-ft-orchestrator` /
> `tracker-gatekeeper` / `edge-deploy-operator` / `gimbal-adapter-builder`）。
>
> **本文件的数字分三类，每条都标了来源等级**：
> - 🟢 **已核实**：代码里硬编码 / 配置里写死的常量，附 `file:line`；
> - 🟡 **需标定**：有依据但必须过验证集扫描才能定，附依据来源；
> - 🔴 **未规定**：上游完全没有、必须由本工程自己写，附「谁来定」。
>
> **落位**：本文件是**规格**（SOP / 判别标准），按 `manu/AGENTS.md` §1 归 `manu/skills/`；
> 事实与实验历史归 `manu/memory/`。本文只写「怎么做」。

---

## 0. 结论先行：三句话规格

1. **搜索窗口**：以**目标框几何均值**为半径基准，**TRACK 态用 `search_factor = 4.0`**
   （= 上游训练值，红线不可单边改）；**HOLD / REDETECT 态用 5.0~6.0**。
   换算到红外小目标像素尺度：12 px 目标 ⇒ 48 px（4.0）→ 60 px（5.0）→ 72 px（6.0）的**方形裁切边长**。
2. **怎么扩**：**不是一步跳到 6.0**，而是 **4.0 → 5.0 → 6.0 两级台阶**，
   且**只改裁切几何、不改网络输入**（ONNX 图是静态 256×256，见 §2.4）⇒ **倍率放大不需要重训**。
   🔴 但**训练倍率必须与推理倍率一致**，否则是分布漂移（§2.5）。
3. **什么时候重检测**：**迟滞三态机** `TRACK → HOLD → REDETECT`
   （外层状态机，不进模型图）。判据用**峰值置信度**，**但必须先除掉 Hann 窗的位置偏置**
   （§3.2 —— 这是本仓库踩过的坑，也是上游文档完全没写的坑）。

---

## 1. 现状盘点：哪些是「已有可复用」，哪些是「空白」

### 1.1 上游两个底座（SOT）——**搜索域机制齐全，但「丢失后找回」完全空白**

| 能力 | TaCo-Tracker | LightFC | 等级 |
|:--|:--|:--|:--|
| 搜索裁切函数 | `tracker.py:39` `sample_target()` | `lib/train/data/processing_utils.py:12` 同公式 | 🟢 |
| 搜索倍率 | `config.py:29` = **4.0** | `experiments/lightfc/*.yaml:109` = **4.0** | 🟢 |
| 搜索图尺寸 | `config.py:27` = **256** | yaml `:110` = **256** | 🟢 |
| 模板倍率 / 尺寸 | `config.py:28/26` = **2.0 / 128** | yaml `:111/112` = **2.0 / 128** | 🟢 |
| 特征步长 | `config.py:30` = **16**（⇒ `feat_sz = 256/16 = 16`） | yaml `:44` = **16** | 🟢 |
| 峰值置信度输出 | `tracker.py:140` `response = score_prob * window` | `lightfc.py:64` `response_origin = output_window * score_map` | 🟢 |
| **HOLD / REDETECT 状态机** | 无 | 无 | 🔴 |
| **迟滞门限（进/出）** | 无 | 无 | 🔴 |
| **搜索域扩张表** | 无 | 无 | 🔴 |
| **跟丢计数 / 模板重置** | 无（`frame_id` 自增但**没有任何消费者**） | 无（同） | 🔴 |
| **在线模板更新** | 无（`self.cache` 只在 `initialize()` 写） | 无（`self.z_feat` 只在 `initialize()` 写） | 🔴 |
| **PSR / 峰值锐度** | 无 | 无 | 🔴 |
| 红外分支 / 极性处理 | 无 | 无 | 🔴 |

> `grep` 证据：`max_time_lost|time_lost|fail_count|num_fail` → 0 命中；
> `hysteresis|redetect|state_machine|fsm` → 0 命中；`psr|peak_sharp|snr` → 0 命中。

**⇒ 结论：整张「搜索域标准」必须由本工程自己写。** 上游只提供「裁切几何」这一块砖。

### 1.2 本仓库 ultralytics 侧 —— **已经有三套可复用的状态机骨架**

| 来源 | 提供什么 | 关键数字（🟢 已核实） |
|:--|:--|:--|
| `ultralytics/trackers/byte_tracker.py` | MOT 丢失/重捕生命周期 | `max_frames_lost = args.track_buffer`（`:262`）；低分二次关联 **IoU-only thresh=0.5**（`:432`）；`re_activate`（`:414`）⇒ `refind_stracks`；过期删除 `frame_id - end_frame > max_frames_lost`（`:487`） |
| `ultralytics/cfg/trackers/bytetrack.yaml` | 默认门限 | `track_high_thresh 0.25` / `track_low_thresh 0.1` / `new_track_thresh 0.25` / `track_buffer 30` / `match_thresh 0.8` |
| `ultralytics/trackers/fast_tracker.py` | **遮挡期搜索域放大 + 重新可找回窗口** | `enlarge_bbox_occ 1.1`（`:167`，遮挡时**一次性**放大 bbox 高度）；`occ_cover_thresh 0.7`；`active_occ_to_lost_thresh 10`；**`occ_reappear_window 40`**（刚遮挡过的 lost track 额外保持可找回）；`init_iou_suppress 0.7`；`dampen_motion_occ 0.5` |
| `manu/tracking/async_dual_rate/tracker.py` | **红外实测校准过的三态机** | `win_size 32` / `bg_window 64` / `th_k 3.0` / `min_energy 1.0` / `min_contrast 5.0` / `peak_window 9`（`:49-56`）；`init_consec 2` / `init_min_score 0.25` / `init_max_disp 12.0` / `init_max_frame_gap 4`（`:143-152`）；**`track_to_lost_frames 2`**（`:161`）/ **`det_miss_budget 3`**（`:168`）/ **`max_lost_frames 5`**（`:174`）/ **`lost_capture_dist 48.0`**（`:181`）/ **`assoc_max_dist 64.0`**（`:184`）；`camera_hz 25.0` / `det_hz 12.5` / `latency_frames 8`（`:138-140`） |
| `manu/tracking/lookahead/` | **红外上「搜索半径」的真实曲线** | xcorr 搜索半径参数 `replay_xcorr_radius`（`extrapolator.py:82`，**默认 0 = 关**，交付档实测用 **32 px** 见 `manu/tracking/lookahead/README.md` §5.15），模板 `replay_xcorr_template`（`:83`）、`replay_xcorr_min_peak`（`:85`） |

### 1.3 🔴 本工程已经踩过的三个坑（**写规格时必须绕开**）

| # | 坑 | 实测证据 | 规格含义 |
|:--|:--|:--|:--|
| **K1** | **扩大 ROI 会让底噪估计被目标自己污染** | 32×32 ROI 里 IR 目标（本体+拖尾）占 **60~80%** ⇒ ROI 中值被目标抬高、MAD 被撑大 ⇒ 门限 `中值+3σ` 高过 ROI 内峰值 ⇒ 「正盯着目标」被判成「没信号」⇒ **TRACK→LOST 830 次 / 11810 帧**。修法：底噪估计窗（64）与质心提取窗（32）**解耦** | **扩大搜索域时，底噪估计窗必须同比更大**（≥ 搜索域边长，且 ≥ 2× 提取窗）。只放大提取窗、不放大底噪窗 ⇒ 直接复现 K1 |
| **K2** | **搜索半径不是越大越好** | 8 序 18 变体单旋钮穷举：半径 32/36/40/48/64 ⇒ **32 最优**，越大越差（48 ⇒ hit −0.38 pp / FAR +0.0036；64 ⇒ −0.61 pp / FAR +0.0065）。机理：半径大 ⇒ 背景结构的假峰进得来 ⇒ 配到「幽灵坐标」 | **搜索域扩张必须受「歧义度」约束**，不能只按「能覆盖多大位移」定大小 |
| **K3** | **「位移超出搜索半径」并不是主要失效模式** | 失手帧里真实位移 > 32 px 的只占 **25.52%（988/3872）** ⇒ **74.48% 的失手帧位移在半径内** ⇒ 不是「搜不到」而是「**配不准**」 | 🔴 **不能只靠扩大搜索域来解决跟丢**。规格必须同时管「匹配判据」和「重检测触发」，否则做不出收益 |

---

## 2. 搜索窗口多大

### 2.1 裁切几何（唯一真值，两个底座逐行等价）

```python
# TaCo-Tracker/tracker.py:39-67   （LightFC processing_utils.py:12-79 同公式）
crop_sz = int(math.ceil(math.sqrt(max(w*h, 1e-6)) * search_area_factor))
x1 = int(round(x + 0.5*w - crop_sz*0.5));  x2 = x1 + crop_sz
y1 = int(round(y + 0.5*h - crop_sz*0.5));  y2 = y1 + crop_sz
# 越界 ⇒ BORDER_CONSTANT 补零（不是裁剪、不是 clamp）
im_crop = cv2.resize(im_crop, (output_sz, output_sz))    # output_sz = 256
```

**四个必须记住的语义**：

1. **裁切是方形的**，边长由目标的**几何均值** `sqrt(w*h)` 决定，**不是** max 边、不是 bbox 直接放大。
   ⇒ 12×12 目标与 12×8 目标的搜索域一样大。
2. **中心锚在目标框中心**，不是「上一帧裁切窗」⇒ 目标自身位移不累积成窗漂移。
3. **越界补零**（`BORDER_CONSTANT`）⇒ 目标贴边时，网络看到的是**半张黑图**。
   ⇒ 规格必须把「目标离画面边界 < 半个搜索域」单独算一类失败（IR 小目标贴边极常见）。
4. **裁切后恒定 resize 到 256×256** ⇒ 搜索域变大 = 目标在 patch 里变小。

### 2.2 倍率 → 红外目标在 patch 里的尺度（**这是扩搜索域的真实代价**）

因为恒定 resize 到 256，目标在 patch 中的边长**恒等于 `256 / factor` px**，与目标实际大小无关：

| `search_factor` | 裁切边长（12 px 目标） | 目标在 256 patch 内 | 占 patch 宽 | 1 个特征格(=16)对应的原图像素 |
|:--|:--|:--|:--|:--|
| **4.0**（上游训练值） | 48 px | **64.0 px** | **25.0%** | 4.00 px |
| **5.0** | 60 px | 51.2 px | 20.0% | 5.00 px |
| **6.0** | 72 px | 42.7 px | 16.7% | 6.00 px |
| 8.0 | 96 px | 32.0 px | 12.5% | 8.00 px |

> 🔴 **IR 专项**：本工程红外小目标判据是 `max(w,h) ≤ 20 px`（`iqa_v2/dataset_anti_uav.py:49`），
> Anti-UAV 红外 42.2% 的有效窗口属小目标（`manu/memory/memory.md` §316）。
> 12 px 目标在 factor 6.0 下只占 patch 宽 **16.7%**（42.7 px），
> 而**一个特征格就 6 原图像素** ⇒ 目标只有 **~2 个特征格宽** ⇒ 中心头几乎无法定位。
> ⇒ **factor 6.0 对 12 px 红外目标是危险档**（详见 §2.5 的分辨率核算）。

### 2.3 红外域搜索域尺寸表（**12 px 基准目标**，按 §2.1 公式换算）

| `search_factor` | 搜索域边长 | **半宽（= 有效搜索半径）** | 目标在 patch 内 | 备注 |
|:--|:--|:--|:--|:--|
| **4.0** | 48 px | **24 px** | 64.0 px (25%) | ✅ 上游训练值，**TRACK 态默认** |
| **5.0** | 60 px | **30 px** | 51.2 px (20%) | ✅ **HOLD 态**档 |
| **6.0** | 72 px | **36 px** | 42.7 px (16.7%) | 🟡 **REDETECT 态**档（仅 12 px 以上目标可承受） |

> 换算公式（任何目标尺寸都可套）：
> `边长 = ceil(sqrt(w*h) × factor)`，`半宽 = 边长/2`，`patch 内目标边长 = 256/factor`。
> 例：8 px 目标 × factor 4.0 ⇒ 边长 32 px、半宽 16 px、patch 内 64 px。

### 2.4 🔴 扩搜索域**不需要重训、也不需要重导 ONNX**（但有陷阱）

- `search_factor` 是**纯 host 端 Python 属性**（TaCo `tracker.py:161`；LightFC `lib/test/parameter/lightfc.py:21`）。
- 裁切在**进图之前**在 host NumPy 里做（TaCo `tracker.py:183`）。
- 导出的 ONNX/RKNN 图是**固定 256×256 静态输入**（`deploy/export_onnx.py:110-123`，无 `dynamic_axes`）。

⇒ **改倍率 = 只改裁切几何**，几何上零成本、板端零重导出。
⇒ **陷阱**：网络是按 `factor=4.0` 学的目标尺度。推理端单边改 5.0/6.0 就是**分布漂移**
（`gimbal-adapter-builder/SKILL.md` §3 🔴「训练/推理倍率必须一致」）。

### 2.5 🔴 分辨率红线（**规格的硬约束，不是建议**）

要在 256 patch 里保住「目标至少 N 个特征格宽」，必须：

```
目标在 patch 内边长 = 256 / factor
特征格宽 = factor   （原图像素，因为 stride=16 且 patch 恒为 256）
⇒ 目标占的格数 = (256/factor) / factor = 256 / factor²
```

| factor | 目标占格数（12 px 目标，与目标实际大小无关） | 判定 |
|:--|:--|:--|
| 4.0 | **16.0 格** | ✅ 宽裕 |
| 5.0 | 10.2 格 | ✅ 可用 |
| 6.0 | **7.1 格** | 🟡 尚可，但已是 factor 4.0 的一半以下 |
| 8.0 | **4.0 格** | ❌ 对 12 px 红外目标不可用 |

🔴 **这条红线给出一个反直觉结论**：**factor 6.0 已经把目标分辨率砍到 4.0 的一半**。
参考文档说「放大到 5.0~6.0」（`gimbal-sot/docs/00-参考文档-吊舱SOT选型.md:32`），
在**可见光大目标**上成立；**在 8~12 px 红外小目标上必须实测**（§2.6）。

### 2.6 🟡 必须验证集扫描才能定的三个量

| 量 | 候选 | 判据 | 依据 |
|:--|:--|:--|:--|
| TRACK 态 factor | 4.0 / 4.5 / 5.0 | 同源受控 A/B（同一批帧、同一初始化框） | 上游训练值 4.0 是唯一锚 |
| HOLD 态 factor | 5.0 / 6.0 | 同上 + 「跳出搜索窗次数」 | §4.3 |
| REDETECT 态 factor | 6.0 / 全图 | 同上 + 「重捕后 3 帧内命中率」 | §4.4 |

**扫描口径铁律**（`manu/memory/rules.md` §五 / §六）：

- **同源受控 A/B**：同一份帧、同一初始化框、同一批检测缓存，**一次只切一个变量**；
- **指标报 p50 / p95，不报均值单点**（抗离群）；
- **绝不加权求和**多路判据；
- **否定性结论必须量中间量**（不是「没效果」，是「哪个中间量没动」）。

---

## 3. 什么时候重检测（迟滞状态机）

### 3.1 状态机形状（放在跟踪器**外层**，不进模型图）

```
   ┌──────────────────────────────────────────────────────────┐
   │                                                          │
   ▼                                                          │
 TRACK ──(连续 N 帧置信度 < 进态门限)──► HOLD ──(仍 < 出态门限)──► REDETECT
   ▲                                    │                        │
   │                                    │ 模板冻结 / 位置冻结     │ 全图检测器 或 大尺度滑窗
   └────────────(命中，回 TRACK)────────┴────────────────────────┘
```

与 `gimbal-adapter-builder/SKILL.md` §3 的形状一致；本文件补上**数值口径**和**IR 修正**。

### 3.2 🔴 置信度判据必须先除掉 **Hann 窗位置偏置**（**上游文档完全没写，是本规格的关键修正**）

TaCo 的 `best_score` 是：

```python
# TaCo-Tracker/tracker.py:140-151
score_prob = clamped_sigmoid(score_logits)[0,0]
response  = score_prob * window          # window = hann2d(feat_sz=16, centered=True)
idx = argmax(response)
return [cx,cy,sw,sh], float(response[iy,ix])   # ← 这个就是 best_score
```

**本规格实测（本机 `/home/manu/anaconda3/bin/python` 复算 `hann2d(16)`）**：

```
max   = 0.983046   (中心格)
corner= 0.001140   (角格)
比值  = 862.3×     ← 同一个 sigmoid=1.0 的完美检测，落在角格比落中心低 862 倍
```

⇒ **推论（规格级硬要求）**：

1. 🔴 **禁止**用「`best_score < τ`」当作「目标不在窗内」的判据 —— 它被峰值**位置**污染了。
   目标只是滚到 patch 边缘，置信度就会掉到中心值的 1/862。
2. ✅ 判据必须用**位置归一化后的分数**：
   `norm_score = score_prob[peak] / window[peak]`，或直接用**未乘窗的 `score_prob` 峰值**。
   `score_prob` 在图外（`tracker.py:139`）已经算好，只需改取数口径，**不改网络、不改图**。
3. ✅ 备选判据（**推荐一并实现**）：**唯一性比** ——
   `uniqueness = (排除与最佳峰重叠邻域后的次峰) / 最佳峰`。
   本仓库已实测过这个信号（24 序 8 条、51205 帧）：**TP 帧唯一性比 p50 = 0.000，FP 帧 p50 = 0.593**
   （`manu/tracking/lookahead/xcorr.py` 模块文档），是唯一能把「配到背景结构」的帧与好帧分开的**无状态**信号。
4. 🟡 **PSR 需自己算**（上游两棵树都无 PSR，`grep psr` 0 命中）。
   规格建议：**先上 `norm_score` + `uniqueness`**，PSR 留作后续（别一上来就三件套）。

### 3.3 三态门限表（🟢 数值全部有出处，🟡 需标定的已标注）

| 参数 | 建议值 | 等级 | 出处 / 依据 |
|:--|:--|:--|:--|
| **进 HOLD 门限** | `norm_score` 连续 **2 帧** < **0.30** | 🟢 帧数 / 🟡 数值 | 帧数 = `manu/tracking/async_dual_rate/tracker.py:161` `track_to_lost_frames=2`（红外实测：容忍单帧噪声/遮挡）；数值待验证集扫描 |
| **进 HOLD 第二判据** | 检测器连续 **3 次**「在别处检出」 | 🟢 | `tracker.py:168` `det_miss_budget=3` |
| **出 HOLD（回 TRACK）门限** | `norm_score` **连续 2 帧** ≥ **0.50** | 🟡 | 迟滞要求进/出用不同门限；**0.75 是模板更新门限，不是重检测门限**（`SKILL.md` §3 🟡 已警告） |
| **HOLD 态 factor** | **5.0** | 🟢/🟡 | §2.3；需扫描 |
| **HOLD 态最长时长** | **5 帧**（25 Hz ⇒ **200 ms**） | 🟢 帧数 | `tracker.py:174` `max_lost_frames=5`（红外实测口径） |
| **进 REDETECT** | HOLD 超时（5 帧）**或** `norm_score` 连续 2 帧 < **0.15** | 🟡 | 超时沿用 🟢；0.15 待扫描 |
| **REDETECT 态 factor** | **6.0**（大尺度滑窗）**或** 全图检测器 | 🟡 | §2.3；待扫描 |
| **REDETECT 重捕门限（距离）** | **48 px** | 🟢 | `tracker.py:181` `lost_capture_dist=48.0`（红外实测：检测框离外推位置多远才算重捕） |
| **TRACK 关联门限（距离）** | **64 px** | 🟢 | `tracker.py:184` `assoc_max_dist=64.0` |
| **HOLD 态禁止模板更新** | 硬约束 | 🟢 | `SKILL.md` §3；与动态模板项联动 |
| **极性翻转** | 外部信号显式触发模板重置 | 🟢 铁律 | `gimbal-sot/memory/rules.md` §九.1：**不许靠相似度自动判** |

> ⚠️ 门限纪律（`gimbal-sot/src/target_lock.py:273-275` + `docs/02-吊舱改造清单.md:67`）：
> 「默认值只是占位（🟡），按铁律『不许凭感觉设门限』，真上线前必须用验证集扫描标定。」
> 本表里的 🟡 项**上线前必须全部扫描**，不得直接当交付线。

### 3.4 IR 专项：进入 REDETECT 时的**搜索域与底噪窗必须同步放大**

🔴 **K1 的直接推论**（`manu/tracking/async_dual_rate/fast_tracker.py:12-21` 实测：
TRACK→LOST **830 次 / 11810 帧**）：

> 扩大搜索域时，**底噪估计窗必须同比更大**（≥ 搜索域边长，且 ≥ 2× 质心提取窗），
> 否则 IR 目标（本体+拖尾，占 ROI 面积大）会把自己的中值/MAD 抬上去，
> 门限 `中值+3σ` 超过 ROI 内峰值 ⇒ **正盯着目标却被判成没信号** ⇒ HOLD 误触发 ⇒ 假重检测。

本仓库已验证的解法：**底噪估计 64×64 + 质心提取 32×32**（`fast_tracker.py:107-125`）。
⇒ REDETECT 态 factor 6.0（72 px 搜索域）对应的底噪窗应 ≥ **144 px**（🟡 待验证）。

---

## 4. 重检测怎么执行（省时延 + 不走弯路）

### 4.1 三条路径，按代价排序

| 路径 | 做法 | 板端代价（RV1126B 实测） | 适用 |
|:--|:--|:--|:--|
| **A. 局部重检（首选）** | 在**上一帧位置**附近再裁一次更大搜索域（factor 5.0→6.0），跑同一张 search 图 | **+1 次 search 图 ≈ +6~7 ms**（search NPU I/O+run **6.96 ms**；端到端跟踪 **18.76 ms**）——`gimbal-sot/third_party/TaCo-Tracker/deploy/README.md:118-121` | HOLD / 早期 REDETECT；**不动模板** |
| **B. 模板重建** | 用当前帧重新裁模板图 + 重跑 template 图 | **39.22 ms**（含裁切预处理；图内 34.58 ms）⇒ **≈ 2× 端到端帧时延** | 🔴 **只在重捕命中后做一次**，**绝不上每帧路径** |
| **C. 全图检测器** | 全图跑检测器，用 §3.3 的重捕门限（48 px）+ 唯一性比筛 | 取决于检测器（本仓库业务域 F1 94.747% 档，见 `memory_compact.md` §0） | REDETECT 超时 / 目标疑似出画 |

> 🔴 **时延硬预算**（RV1126B，TaCo-T，RKNN FP16）：
> template init **34.58 ms**（含预处理 39.22 ms）｜search NPU **5.66 ms**（I/O+run 6.96 ms）｜
> **端到端 18.76 ms（53.3 FPS）**。
> ⇒ **路径 B 一旦上每帧路径，端到端直接翻倍到 ~38 ms（26 FPS）** ⇒ 不可接受。
> ⇒ REDETECT 可以是**降频**的（不是每帧都重检），但**模板重建必须事件驱动**。

### 4.2 🔴 本仓库已实测：**「一次大匹配」比「逐步重锁」更准**

`manu/tracking/lookahead/` 8 序 18 变体穷举（每变体只改一个旋钮）的结论：

| 旋钮族 | 扫描档位 | 结论 |
|:--|:--|:--|
| xcorr 搜索半径 | 32 / 36 / 40 / 48 / 64 | **32 最优**（越大越差）——K2 |
| xcorr 档位 | direct / chain / chain_direct | **direct 优**（chain 每步半径 32 也只 −0.04 pp hit，max_jitter 62 > 60） |
| 模板尺寸 | 28 / 32 / 36 | 32 最优（36 几乎持平但 FAR 更低 0.01511→0.01476） |
| xcorr `th_k` | 1.0 / 1.5 / 2.0 | 1.5 最优 |
| ROI 前推上限 | 4 / 8 / 12 / 16 / 24 | 4 最优（8 只 +0.015 pp ≈ 4 帧，噪声） |

⚠️ **但第 5 轮把「direct 赢」推翻了**：正确的对比轴是 **(档位 × min_peak) 二维网格**，不是单点对比。
在 chain 类档位下 `min_peak` 是**逐段**判据（任一段峰值低 ⇒ 整条链作废 ⇒ 该帧不上报 ⇒ 必然脱靶）
⇒ **`min_peak` 越高越差**（0.30 → 0.40 → 0.60 → 0.75 → 0.85 单调变差）。
⇒ 新冠军 `CD_MP060`（chain_direct + min_peak 0.60）：F1 95.6505 / FAR 0.013553 / hit 85.3715
（vs 交付档 F1 95.4644 / FAR 0.015105 / hit 85.2206）。

⇒ **规格含义**：🔴 **不要先验地规定「一步大匹配」或「逐步重锁」**。
**正确做法是把它当成 (档位 × min_peak) 二维网格去扫**，一次性比清楚。
这条已被本仓库用**两轮**（§31 单旋钮 → §32 二维）实测证伪过一次，值得写进规格。

### 4.3 验收指标（**判据必须逐帧量，不能只看头条数字**）

`tracker-gatekeeper/SKILL.md` §3 已定义口径，本规格只补「搜索域」专属项：

| 指标 | 定义 | 用途 |
|:--|:--|:--|
| **跳出搜索窗次数** | 目标中心落在 search crop 之外 ⇒ 计数 | **搜索域是否够大的直接证据** |
| **中心误差** | 逐帧 `‖pred − gt‖`，报 **p50 / p95** | 抗离群 |
| **跟丢帧数 / 跟丢率** | 明确判据（误差 > 阈值 或 无输出），分母写清（GT 帧 / 有输出帧 / 全帧） | 主管线 |
| **重捕命中率** | REDETECT 触发后 N 帧内重新锁上的比例 | **搜索域标准的核心指标** |
| **假重检率** | REDETECT 触发但从未重捕的比例（= 白白多跑一次 search 图） | 代价侧 |
| **重捕延迟** | 从触发到重新锁定耗时（帧 / ms） | 时延预算 |
| **极性翻转后的重捕** | 白热↔黑热切换后，重捕是否成功 | IR 专项 🔴 |

🔴 **权重审计前置**（`tracker-gatekeeper/SKILL.md` §3 末）：
拿几条序列下结论前，先算各序列占全局的**帧数权重**；长序未进样本前**不得下结论**
（yolo 实测：只跑 4 序时「板端更优」，补上占 80.1% 帧数的第 5 序后**反转**）。

---

## 5. 落地清单（按代价从低到高，🔴 顺序不可跳）

| 步 | 动作 | 改哪里 | 需要重训？ | 板端代价 |
|:--|:--|:--|:--|:--|
| **1** | **加 `norm_score` 取数**（不改网络，只改 host 端取数口径） | `tracker.py:140-151` / `lightfc.py:64` | ❌ | 0 |
| **2** | **加 `uniqueness` 唯一性比**（次峰/最佳峰） | 仿 `manu/tracking/lookahead/xcorr.py` 的 `diagnostics` | ❌ | 0 |
| **3** | **落三态机外层**（TRACK/HOLD/REDETECT + 迟滞门限） | 跟踪器外层，**不进模型图** | ❌ | 0 |
| **4** | **HOLD 态 factor 5.0**（只改裁切几何） | `self.search_factor` | ❌ | 0 |
| **5** | **HOLD 态底噪窗同步放大** | 底噪窗参数 | ❌ | ~0（NumPy） |
| **6** | **REDETECT 路径 A（局部重检）** | 裁切层 | ❌ | +6~7 ms（**仅事件触发**） |
| **7** | **REDETECT 路径 C（全图检测器）** | 上层 | ❌ | 检测器代价 |
| **8** | **模板重建（路径 B）** | 模板层 | ❌ | **39.22 ms，事件触发一次** |
| **9** | 🟡 **训练倍率对齐**（4.0/5.0/6.0 扫描定档） | 训练配置 | ✅ | — |
| **10** | 🟡 **动态模板更新**（受门控）+ 极性翻转外部触发 | 模板层 | ✅ | 事件触发 |

> 🔴 **顺序不可跳的理由**（`gimbal-adapter-builder/SKILL.md` §6）：
> 步 9/10 最贵（要重训），必须等步 1~8 证实「搜索域/判据是主因」之后再投。
> 🔴 **步 9 是硬门**：只改推理端 factor 而不重训 = 分布漂移（§2.4），**不许**先上推理端倍率再补训练。

---

## 6. 明确「未规定」的清单（🔴 不能默认有人已经想清楚了）

| # | 未规定项 | 谁来定 |
|:--|:--|:--|
| 1 | HOLD / REDETECT 状态机本体 | **本工程**（上游两棵树都没有） |
| 2 | 进/出迟滞门限数值 | **验证集扫描**（上游只有「0.75」这个模板更新门限，不是重检测门限） |
| 3 | 搜索域扩张表（4.0→5.0→6.0 的台阶与触发条件） | **本工程**（上游 `search_factor` 是单一常数） |
| 4 | IR 绝对像素搜索域尺寸 | **本工程**（上游全是相对目标尺寸的 `sqrt(w*h)×factor`） |
| 5 | 重检测触发用的峰值/PSR 阈值 | **本工程**（上游无 PSR；且 `best_score` 被 Hann 污染，§3.2） |
| 6 | 跟丢计数 / 模板重置策略 | **本工程**（上游 `frame_id` 无消费者） |
| 7 | 推理期红外预处理（单通道灰度 → 3 通道复制） | **本工程**（上游只有 ImageNet RGB 归一化） |
| 8 | 极性翻转（白热/黑热）的外部信号接口 | **本工程**（`rules.md` §九.1 要求外部显式触发） |

---

## 7. 溯源清单（本文件每条数字的出处）

**本工程（ultralytics）**

- `manu/tracking/async_dual_rate/tracker.py:49-56, 59, 143-152, 161, 168, 174, 181, 184` —— 红外校准门限
- `manu/tracking/async_dual_rate/fast_tracker.py:12-21, 86-125` —— K1（ROI 底噪污染）机理与解法
- `manu/tracking/lookahead/xcorr.py` 模块文档 —— 唯一性比（TP p50 0.000 / FP p50 0.593）
- `manu/tracking/lookahead/README.md` §5.15 / §5.16 —— 旋钮穷举、32 最优、74.48% 证伪
- `manu/tracking/lookahead/diag_oracle_split.py:8` —— 「74.48% 的失手帧真实位移 ≤ 32 px」
- `manu/tracking/lookahead/diag_visible_ceiling.py:1-15` —— 可见性天花板（5.77% 不可见帧）
- `ultralytics/trackers/byte_tracker.py:262, 414, 432, 487` —— MOT 丢失/重捕生命周期
- `ultralytics/trackers/fast_tracker.py:167-172, 254-262, 326-334` —— `enlarge_bbox_occ` / `occ_reappear_window`
- `ultralytics/cfg/trackers/bytetrack.yaml` / `fasttrack.yaml` —— 默认门限
- `iqa_v2/dataset_anti_uav.py:49` —— 小目标判据 `max(w,h) ≤ 20 px`
- `iqa_v2/target_roi_metrics.py:40-43` —— `CORE_MIN_DIM 9` / `RING_MIN_SIZE 48` / `RING_SCALE 3`
- `manu/memory/memory.md` §316 —— Anti-UAV 红外 42.2% 属小目标
- `manu/memory/rules.md` §五 / §六 / §九 —— A/B 纪律、极性铁律

**gimbal-sot（吊舱 SOT 工程）**

- `third_party/TaCo-Tracker/tracker.py:39-67, 122-151, 161-201` —— `sample_target` / `hann2d` / `decode_center_head` / `_prepare_search`
- `third_party/TaCo-Tracker/config.py:26-30` —— `search_size 256` / `template_size 128` / `template_factor 2.0` / `search_factor 4.0` / `stride 16`
- `third_party/TaCo-Tracker/deploy/export_onnx.py:110-123` —— 静态 256×256 输入
- `third_party/TaCo-Tracker/deploy/README.md:65-67, 118-121` —— 板端时延
- `third_party/LightFC/lib/test/parameter/lightfc.py:21` / `experiments/lightfc/*.yaml:9, 19, 108-112` —— 同口径倍率
- `third_party/LightFC/lib/test/tracker/lightfc.py:34, 64, 71, 74` —— `output_window` / `response_origin` / score 被丢弃
- `docs/00-参考文档-吊舱SOT选型.md:27, 32, 37` —— 「4.0→5.0~6.0」「0.75 是模板更新门限」
- `docs/02-吊舱改造清单.md:45-67` —— 迟滞状态机与重检测的**留白**（本文件补的就是它）
- `memory/rules.md` §九 —— 极性铁律
- `skills/gimbal-adapter-builder/SKILL.md` §2/§3/§4/§6 —— 四项改造落点与实施顺序

---

## 8. 自检清单（交付前逐条打勾）

- [ ] 重检测判据用的是**位置归一化分数**，不是裸 `best_score`（§3.2）
- [ ] 进/出迟滞门限**不同值**（§3.3）
- [ ] HOLD 态**禁止模板更新**（§3.3）
- [ ] 扩搜索域时**底噪估计窗同步放大**（§3.4 / K1）
- [ ] 模板重建**不在每帧路径**（§4.1，39.22 ms）
- [ ] 极性翻转由**外部信号**触发，不靠相似度自判（`rules.md` §九.1）
- [ ] 训练倍率与推理倍率**一致**（§2.4 🔴）
- [ ] 所有 🟡 门限**已过验证集扫描**，未标定的**没有写进交付说明**（§3.3）
- [ ] 指标报了 **p50 / p95**、**分母写清**、**逐序列明细**（§4.3 / `tracker-gatekeeper` §6）
- [ ] 做了**帧数权重审计**（§4.3 末）
- [ ] 未改 `third_party/`（`rules.md` 〇之二）

