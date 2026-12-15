# DTB70 同源变体对照（TaCo-T / TaCo-S / TaCo-B）

> 日期：2026-12-09 ｜ 执行机：服务器 `192.168.99.40`（conda `uav`，**GPU0 = NVIDIA GeForce RTX 4090 D**，**FP32**，`threads=4`）
> 数据集：`/mnt/data/siping/datasets/manu/DTB70/DTB70`（**70 序列 / 15 777 帧**；GT 行 15 777；valid 15 708，69 帧 GT w/h≤0）
> 口径：**同帧、同初始化框、同 GPU、同 FP32，只切「模型变体」一个变量**（铁律五）。
> 指标由 `scripts/dtb70_metrics_osd.py` 计算，并经上游 `third_party/TaCo-Tracker/metrics.py` **独立复算逐位一致**。
> 分母：GT 行数 n（逐序列），序列等权平均；跟丢 = 中心误差 > 20 px（帧加权）；跳出搜索窗 = 目标中心落在 search crop 外。
> 🔴 **不许加权求和成综合分**（铁律五）；下表按 AUC 降序排列仅作展示，不构成「综合分」。

## 1. 三档对照（DTB70 实测）

| 模型 | 骨干 | Params (M) | GMACs/帧 | AUC | P@20px | P_Norm | 跟丢帧 / 率 | 跳出搜索窗帧 | ms/帧（GPU FP32，帧加权） |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| **TaCo-B** | RepViT-M1.5 | 11.89 | 2.77 | **65.89%** | **82.67%** | **79.48%** | 3 089 / **19.58%** | **987** | 16.79 |
| TaCo-S | RepViT-M1.1 | 6.74 | 1.69 | 65.68% | 82.09% | 78.60% | 3 134 / 19.86% | 1 010 | 9.85 |
| TaCo-T | LowFormer-E1 | 5.53 | 1.49 | 62.70% | 78.20% | 74.59% | 3 678 / 23.31% | 1 411 | 7.54 |

- 跟踪帧数（Σ(n−1)）三档均为 **15 707**；逐序列 ms/帧区间：TaCo-B 16.33~18.22、TaCo-S 9.32~10.80、TaCo-T 6.91~8.70。
- Params / GMACs / 上游 RV1126B 时延（TaCo-T 5.45 ms、TaCo-S 11.72 ms、TaCo-B 19.86 ms）来自
  `third_party/TaCo-Tracker/README.md` §Model zoo —— 🔴 **那是 RV1126B 的数，不是 RK3588，也不是本次实测**。

## 2. 结论

**按 DTB70 实测，最好的是 TaCo-B**：AUC / P@20px / P_Norm 三项均最高，跟丢率与跳出搜索窗帧最低；
代价是时延 **16.79 ms/帧**（≈ TaCo-T 的 2.2×、TaCo-S 的 1.7×，均为服务器 GPU FP32，**不是板卡**）。
TaCo-S 与 TaCo-B 的 AUC 差 0.21 pp（65.68 vs 65.89），时延却低 41% ⇒ 若端侧算力受限，TaCo-S 是性价比档。

## 3. 复现命令（本地仓库根）

```bash
MODEL=TaCo-B WEIGHTS=/mnt/data/siping/gimbal_sot/weights/TaCo-B.pth \
WEIGHTS_SHA256=22dc7a2a3f5625919f503981a2b4bbf4ab300fb5f4bdfe7b095e02fb58088e8d \
OUT=/mnt/data/siping/gimbal_sot/out/dtb70_TaCo-B \
GIMBAL_SOT_DTB70_DIR=/tmp/gimbal-sot/dtb70_TaCo-B \
DEVICE=cuda GPU_ID=0 THREADS=4 bash scripts/run_dtb70_eval.sh
# TaCo-S：MODEL=TaCo-S WEIGHTS=.../TaCo-S.pth WEIGHTS_SHA256=cdcf9c30... OUT=.../out/dtb70_TaCo-S
```

## 4. 产物

- 服务器：`/mnt/data/siping/gimbal_sot/out/dtb70{,_TaCo-S,_TaCo-B}/`（各 463 MB：`results/` 70×{txt,score,time} + `track_summary.json`、
  `osd/` 70 mp4 + 70 张 12 宫格 jpg、`metrics_per_sequence.csv` / `metrics_global.json` / `metrics_summary.txt` /
  `track.log` / `upstream_metrics.log` / `md5_remote.txt`）
- 本机：`/tmp/gimbal-sot/dtb70{,_TaCo-S,_TaCo-B}/`（与服务器 **md5 双侧一致，各 357 个文件**）
- 权重（仓库外）：`/mnt/data/siping/gimbal_sot/weights/{TaCo-T,TaCo-S,TaCo-B}.pth`
  （S/B 为本轮从上游官方 Google Drive 下载，SHA-256 与 `third_party/TaCo-Tracker/weights/README.md` 官方值一致）
