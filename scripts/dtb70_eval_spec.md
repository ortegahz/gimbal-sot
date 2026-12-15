# DTB70 精度验证 · 判据规格（**跑之前落盘，跑完不许改**）

> 依据：`memory/rules.md` §五（判据必须先落规格）、§六（可复现记录）；口径参考
> `~/.codex/skills/tracker-gatekeeper/SKILL.md`（逐帧判据、禁加权求和）与
> `~/.codex/skills/tracking-data-curator/SKILL.md`（GT 分母对账）。
> 落盘时间：2026-12-09（**在产生任何结果之前**）。

## 1. 数据与分母（对账口径）

| 项 | 口径 |
|:--|:--|
| 数据集根 | `/mnt/data/siping/datasets/manu/DTB70/DTB70`（实测：70 序列 / 15 777 帧 / 1280×720） |
| 布局 | `<seq>/img/*.jpg` + `<seq>/groundtruth_rect.txt`（与上游 `datasets/dtb70.py` 期望一致） |
| **分母 A（主口径）** | **GT 行数 n**（上游 `metrics.py` 用它做归一化：`曲线 = 命中数 / n`） |
| 分母 B | 有输出帧数（预测行数）；预测行数 ≠ n 时按上游规则**截断/补零**并**在报告里点名** |
| 分母 C | 有效帧 `valid = (anno[:,2:] > 0).sum(1) == 2`（GT 宽高均 > 0） |
| 🔴 硬要求 | **分母 ≠ 文件数 ≠ 序列数**；报告必须同时给出 n / 预测行数 / valid 帧数三者，且逐序列对账 |
| 初始化帧 | 第 0 帧用 GT 框初始化；上游 `calc_seq_err_robust` 强制 `pred[0] = anno[0]`（**不算跟踪能力**） |

## 2. 「最好的开源 SOT 算法」口径

- 候选 = **本工程已 pin 的 P0 底座 TaCo-Tracker**（`third_party/TaCo-Tracker@2c9aa91`），三档 `TaCo-T / TaCo-S / TaCo-B`（B 最准、T 最快）。
- **只用服务器上已存在的权重**（实测仅 `/mnt/data/siping/gimbal_sot/weights/TaCo-T.pth`）；
  **本轮不下载任何权重/数据集** ⇒ 若 S/B 缺，如实写「最好可用 = TaCo-T，缺 TaCo-S/TaCo-B」。
- 若服务器上存在**其它开源 SOTA 跟踪器 + 权重**（例：`/mnt/data/siping/code/AVTrack-2024SOTA/teacher_model/*`），
  允许作为**对照臂**同源评测（同帧、同 GT、同指标口径），**不替换**主口径；结论按 §4 串行漏斗判。

## 3. 指标定义（逐帧量；**绝不加权求和成综合分**）

| 指标 | 定义 | 口径 |
|:--|:--|
| **AUC（成功率）** | IoU 阈值 `0.00,0.05,…,1.00`（21 档）逐档成功率后取平均 | 逐序列 `命中/n`，**序列等权平均**（上游 `metrics.py`） |
| **P（20 px 精度率）** | 中心误差 ≤ 20 px 的帧比例 | 同上 |
| **P_Norm（归一化精度率）** | 中心误差 / GT 宽高 ≤ 0.20 的帧比例 | 同上 |
| **中心误差 p50 / p95** | `‖pred_c − gt_c‖`，只统计 `valid` 帧 | **报 p50/p95，不报均值单点**（抗离群） |
| **跟丢帧数 / 跟丢率** | 判据 = 中心误差 **> 20 px**（与 P@20px 同阈值，**不是**另一套门限） | 分母写清：全部帧（含 invalid 记为 inf ⇒ 计入跟丢） |
| **跳出搜索窗次数** | GT 中心落在当帧 search crop 之外：`crop_sz = ceil(sqrt(w_prev·h_prev)·4.0)`，中心=上一帧预测框中心 | 仅统计 t ≥ 1；这是 `docs/04` §4.3 的搜索域专属指标 |
| 逐帧 score | `best_score`（**Hann 窗污染**）+ `norm_score = score_prob[peak]/window[peak]` | 只落盘与显示，**不作判据**（`docs/04` §3.2） |
| 时延 | 逐帧 `time`（秒）→ ms/帧、FPS | **必须标注执行机 / 设备 / 精度 / 线程**（铁律七） |

🔴 **判据纪律**：不把 AUC/P/P_Norm 揉成一个分数；不做跨口径相减；否定性结论必须量中间量（跟丢帧数、跳出搜索窗次数）。

## 4. 结论漏斗（串行，一票否决）

1. **L1 可信性**：分母对账全绿（n == 预测行数 == 帧数；序列数 70）+ 产物可解码 + 两侧 md5 一致 ⇒ 否则结论作废。
2. **L2 主口径**：TaCo-T 的 AUC / P / P_Norm / CE p50·p95 / 跟丢率 逐项报。
3. **L3 对照**（若有对照臂）：**同源**（同帧、同 GT、同指标实现）逐项比；**帕累托**判（不许用加权和）；
   只在 L1 全绿且对照臂同源时，才允许说「X 更好」。

## 5. 失败处理与执行纪律

- **串行**、一次一条序列；单序列**连续失败 2 次即停**（记录进 `failed.txt`，继续下一条）。
- 已存在且行数正确的 `<seq>.txt` → **跳过**（可断点续跑，幂等）。
- 重活一律在服务器 `192.168.99.40`；host 只做编辑 / 同步 / 回灌 / md5。
- 资源：跑前跑后各量一次 `free -m`（**available**）/ `uptime` / `nproc`，写进报告。

## 6. 交付物

- 逐帧：`<seq>.txt`（4 字段 tab，与上游 `metrics.py` 兼容）、`<seq>_score.txt`（best/norm/window_peak）、`<seq>_time.txt`
- 指标：`metrics_per_sequence.csv` + `metrics_global.json` + `metrics_summary.txt`
- **OSD 视频**：每序列 `<seq>.mp4`（H.264；**GT 绿框 + 预测红框 + 帧号 + score + 中心误差 + IoU**）+ `<seq>_sheet.jpg`（12 宫格）
- 上游独立复算：`python metrics.py <model> --dataset dtb70 --data-root <root> --results-dir <results>`（**交叉验证**）
