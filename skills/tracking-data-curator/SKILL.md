---
name: tracking-data-curator
description: |
  Curate tracking datasets for gimbal single-object tracking: register visible and infrared datasets
  (Anti-UAV, LasHeR) against the upstream dataset interfaces, build train / val / blind / ignore splits
  without leakage, add modality-agnostic augmentations (grayscale, infrared polarity flip, directional
  motion blur, large center offset), and reconcile ground-truth denominators before any metric is
  reported. Load this skill whenever the user asks to 接红外数据 / 做双光混训数据 / 划分别泄漏 /
  GT 分母多少 / 数据怎么增强. Do NOT use it to train a model or to judge model quality
  (use tracker-gatekeeper).
metadata:
  short-description: 跟踪数据接入与增强（RGB+IR / 划分 / GT 对账）
---

# Tracking Data Curator

把吊舱 SOT 需要的数据（可见光 + 红外）规范成**可训练、可评测、可对账**的形态。

## 0. 现状（已核实，2026-12-08）：两个上游都没有红外数据代码

| 仓库 | 现有 dataset |
|:--|:--|
| TaCo-Tracker | `datasets/`：uav / dtb70 / lasot / lasot_ext / got10k / visdrone2018 / uavdark135 / vasttrack / nfs / tnl2k / uavdt / trackingnet |
| LightFC | `lib/test/evaluation/`：otb / uav / lasot / lasot_ext / got10k / trackingnet / tnl2k / nfs / itb / uot / dtb / tc128 / vot |

⇒ **Anti-UAV410 / LasHeR 等红外数据必须自写 dataset 类**；沿用上游接口（TaCo `datasets/_core.py`、
LightFC `lib/train/dataset/base_video_dataset.py`），**在父仓库 `src/` 里实现并注册，不改 `third_party/`**。

## 1. 接入前先定三件事

1. **模态口径**（阻塞项，见 `memory/memory.md` §1.2）：吊舱是**两路独立切换（单模态输入）**还是**双光同时输入融合**？
   这决定是「单模型混训」还是「双流数据集」，**别自行假设**。
2. **原生几何**：先 `file` / 读图实测每条序列的原生尺寸（红外常见 `640×512`，可见光常见 `1280×720`）；
   **特征/几何参数（中值窗、降采样等）是像素尺度**，必须**原生分辨率算完再缩放**。
3. **坐标空间**：**原生图像空间**与 **letterbox 画布空间**严禁混用；采样像素用原生坐标，
   模型响应距离用缓存内坐标，按帧内索引配对（yolo 血泪：混用会产生 ~50 px 系统性偏移）。

## 2. 划分防护网（train / val / blind / ignore）

- **train / val**：按**序列**切，同一序列的帧**绝不跨集**；同一航迹/同一段飞行不得跨集。
- **blind**：挑 1~2 条「死穴」序列做盲测难例，**训练与调参都不得看它的指标**。
- **ignore**：硬件条纹、非防空视角、标注不可信片段 ⇒ 进 ignore，**不进任何指标分母**。
- **泄漏自检（必跑）**：把 train 与 val/blind 的**序列 ID 与帧路径**做集合交集，必须为空；
  校准集/缓存集同理（yolo 实测：校准集泄漏评测帧使整条量化结论作废）。

## 3. 🔴 GT 分母对账（最易错、后果最严重）

- **分母 = 标注框行数（≥5 字段、去重前）≠ 标签文件数**；用文件数当分母会让指标**系统性偏低约 20%**（yolo 实测）。
- 任何评测前先输出三个数并对账：**目录文件数 / 去重后序列数 / GT 框行数**；三者不一致必须解释清楚再往下走。
- 帧号口径：视频 **0 起**帧号；跨脚本传递时**显式断言**（yolo 实测过 stride≠1 的帧号错位、
  `{seq}__frame_000000.txt` 被整份跳过导致「GT 行数 0 但不报错」）。
- dtype **逐字段查**（缓存里 `points` float32 但 `scores` float16 的坑真实发生过）。

## 4. 模态无关增强（训练期）

| 增强 | 目的 | 备注 |
|:--|:--|:--|
| 随机灰度化 | 抹平可见光纹理依赖 | — |
| **红外极性反转** | 模拟白热 / 黑热切换 | 与 `rules.md` §九 联动：极性切换在**推理期**必须由外部信号触发模板重置 |
| **方向性运动模糊核** | 模拟吊舱甩动 | 核长 / 角度要覆盖实测抖动分布 |
| **大范围随机中心偏移** | 模拟目标偏离搜索窗中心 | TaCo 已有 `center_jitter / scale_jitter` 可复用（🟡 等价性需实测） |

- **配比**：可见光 : 红外 = **1 : 1** 是**起点**；🟡 最优配比需**受控 A/B**，一次只改一个变量。
- **判据**：源域（可见光）**不得明显退化**；可见光 / 红外 / 混合三个口径**分别报**。

## 5. 产物与验收

- **产物落仓库外**（`workspace/cache/gimbal-sot/` 或服务器 `/mnt/data/...`），**不入库**（`rules.md` §一）。
- **审计脚本**必须全项 PASS，且**幂等**：同参数重跑两次，索引/清单的规范摘要（顺序无关）必须相同。
- 大体量明细**不要用裸 md5** 进清单（多进程收集会让行序变）⇒ 用**顺序无关的规范摘要**（关键列唯一 + 排序后摘要）。
- 结论必带：脚本相对路径 + 可复制完整命令 + 执行机 + 产物路径 + GT 分母三数对账结果。

## 6. 禁止

- 不改 `third_party/`；不自启训练 / 缓存构建 / 数据集下载（须授权，`rules.md` 〇之三）；不 push。
- 不用文件数当 GT 分母；不跨集泄漏；不在结果出来之后改划分或判据。
- 不把「单模型兼容双光」写成现状（那是目标）。

参考：`docs/02-吊舱改造清单.md` §4、`memory/rules.md` §一 / §五 / §九、`memory/memory.md` §2。
