# 第十波 B · 两段式 GMC 结果（机器生成，勿手改）

- 日期：2026-12-14（Asia/Shanghai）｜执行：后台 fork（`minimax_scale2`，主 M4，子代理 0 个）
- 单变量 = `gmc_two_stage`（底座 A3；帧 / 初始化 / 判据与 A3 完全相同）｜规格：`docs/23-第十波B-两段式GMC.md`（跑前落盘，跑后未改）
- 成功判据：DTB70 全 70 序列 **R4 退化 < 3 条 且 AUC > A3 的 69.80**（R4 不放宽）
- 判据来源：`harness_judge.py`（R1–R5）+ `harness_business_gate.py`（B1–B3；B4 板端未测）

## 1. 回归对账（必做）

- old = `../out/harness/A3cur`（改动前代码）｜new = `../out/harness/A3new`（改动后代码）
- `results/<seq>.txt` 逐序列 md5：一致 **70** / 不一致 **0** / 缺失 **0**（共 70 条）
- old global：`{'auc': 0.6979932009129121, 'lost_rate_any': 0.0965329276795335, 'num_sequences': 70, 'coverage': 1.0}`
- new global：`{'auc': 0.6979932009129121, 'lost_rate_any': 0.0965329276795335, 'num_sequences': 70, 'coverage': 1.0}`
- 结论：**PASS（逐帧框逐位相同）**

## 2. 臂表（全 70 序列，Dev = DTB70）

| 臂 | 第一段拒绝率 | 第二段拒绝率 | 第二段采用率 | 回退单级率 | \|d1\| p50–p95 (px) | \|d2\| p50–p95 (px) | AUC | 跟丢率 | R4 退化 | R4 | B1–B3 | ms/帧 |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|:--|--:|
| A3cur | — | — | — | — | — | — | 69.80 | 9.65% | 5 | FAIL | ✅❌❌ | 27.77 |
| A3new | — | — | — | — | — | — | 69.80 | 9.65% | 5 | FAIL | ✅❌❌ | 31.72 |
| G1 | 0.03% | 7.70% | 84.00% | 16.00% | 3.75–32.68 | 0.58–5.61 | 69.35 | 10.69% | 6 | FAIL | ❌❌❌ | 42.77 |
| G2 | 0.03% | 7.70% | 84.00% | 15.97% | 3.75–32.68 | 0.58–5.61 | 69.35 | 10.69% | 6 | FAIL | ❌❌❌ | 42.05 |

（A3cur / A3new = `gmc_two_stage=False` ⇒ 走既有单级路径，两段式列显示 —；第二段采用率 / 回退单级率 = 占全部跟踪帧（frame>0）；ms/帧 = 服务器 RTX 4090 D FP32 均值（含机器负载噪声，A3cur 与 A3new 产物逐位相同但 27.77 vs 31.72 ms ⇒ 噪声约 ±4 ms），**不是板卡数**）

## 3. 逐序列对账（G1 / G2 vs A3）

### G1（AUC 69.35，Δ vs A3 -0.45 pp；R4 退化 6 条）

- **救回**（A3 退化、G1 不退化）：Animal3, Kiting
- **新打崩**（G1 退化、A3 不退化）：Horse1, Horse2, Surfing06
- G1 的 R4 退化清单：Animal2, Horse1, Horse2, Surfing04, Surfing06, Yacht2
- 相对 A3 **涨 ≥ 5 pp**：Animal3 32.66→41.05 (+8.40); Animal4 40.58→45.94 (+5.36); Kiting 68.70→73.86 (+5.17); RaceCar1 60.53→67.39 (+6.87); RcCar3 51.72→67.44 (+15.72); Yacht2 63.48→74.68 (+11.20)
- 相对 A3 **跌 ≥ 5 pp**：Horse1 25.89→18.15 (-7.73); Horse2 67.12→51.13 (-15.99); RcCar4 74.46→61.62 (-12.84); Surfing04 53.56→46.87 (-6.69); Surfing06 75.47→67.30 (-8.18); Surfing12 42.50→23.21 (-19.29)
- 第一段拒绝码分布：{'7': 4}｜第二段拒绝码分布：{'4': 649, '5': 560}
- 第二段 ran / valid / used 帧数：15703 / 14494 / 13194（总帧 15707）
- 第二段有效但 `|d2| > 4 px` 被丢弃的帧：1300（占第二段有效帧 8.97%）
- 已采用第二段的帧 `|d2|` p50–p95：0.48–3.06 px｜最终 `gmc_valid` 率：99.99%

### G2（AUC 69.35，Δ vs A3 -0.45 pp；R4 退化 6 条）

- **救回**（A3 退化、G2 不退化）：Animal3, Kiting
- **新打崩**（G2 退化、A3 不退化）：Horse1, Horse2, Surfing06
- G2 的 R4 退化清单：Animal2, Horse1, Horse2, Surfing04, Surfing06, Yacht2
- 相对 A3 **涨 ≥ 5 pp**：Animal3 32.66→41.05 (+8.40); Animal4 40.58→45.94 (+5.36); Kiting 68.70→73.86 (+5.17); RaceCar1 60.53→67.39 (+6.87); RcCar3 51.72→67.44 (+15.72); Yacht2 63.48→74.68 (+11.20)
- 相对 A3 **跌 ≥ 5 pp**：Horse1 25.89→18.15 (-7.73); Horse2 67.12→51.13 (-15.99); RcCar4 74.46→61.62 (-12.84); Surfing04 53.56→46.87 (-6.69); Surfing06 75.47→67.30 (-8.18); Surfing12 42.50→23.21 (-19.29)
- 第一段拒绝码分布：{'7': 4}｜第二段拒绝码分布：{'4': 649, '5': 560}
- 第二段 ran / valid / used 帧数：15703 / 14494 / 13194（总帧 15707）
- 第二段有效但 `|d2| > 4 px` 被丢弃的帧：1300（占第二段有效帧 8.97%）
- 已采用第二段的帧 `|d2|` p50–p95：0.48–3.06 px｜最终 `gmc_valid` 率：99.97%

（R4 baseline = `A0`；「退化」= 单序列 AUC 比 baseline 低 > 5.0 pp，判据与 `harness_judge.py` 一致）

### G1 vs G2（只差第一段被拒时的策略）

- `results/<seq>.txt` 逐序列 md5：一致 **69** / 不一致 **1** / 缺失 **0**
- old global：`{'auc': 0.69351683192045, 'lost_rate_any': 0.10686442289408633, 'num_sequences': 70, 'coverage': 1.0}`
- new global：`{'auc': 0.6935090127008081, 'lost_rate_any': 0.10686442289408633, 'num_sequences': 70, 'coverage': 1.0}`
- 不一致序列：Skiing1（不同帧 3 / 最大绝对差 1.599999999999966 px）
- 原因：第一段（DS2 粗估）在全 70 序列上只被拒 4 帧 ⇒ 两种回退策略几乎无差别。

## 4. 结论（成功判据：R4 退化 < 3 且 AUC > 69.80）

- **G1**：AUC 69.35 / R4 退化 6 条 / R4 FAIL ⇒ **未过门**
- **G2**：AUC 69.35 / R4 退化 6 条 / R4 FAIL ⇒ **未过门**
- 本波两段式 GMC **未改进**（无一臂同时满足 R4 < 3 且 AUC > 69.80）。

## 5. 复现

```bash
# 服务器 /mnt/data/siping/gimbal_sot/code
bash wave8/launch_arm.sh A3cur A3 0 "gmc_max_corners=400"      # 改动前代码
# scp 新 src/gimbal_harness.py → ../src/（md5 双侧一致）
bash wave8/launch_arm.sh A3new A3 0 "gmc_max_corners=400"      # 改动后代码（回归）
python3 wave10/regress_a3.py --old ../out/harness/A3cur --new ../out/harness/A3new \
    --md ../out/harness/wave10b_regress.md --json ../out/harness/wave10b_regress.json
bash wave8/launch_arm.sh G1 A3 0 "gmc_two_stage=true"
bash wave8/launch_arm.sh G2 A3 0 "gmc_two_stage=true,gmc_two_stage_reject_policy=none"
python3 harness_judge.py --root ../out/harness --arms A0,A0h,A3,A3cur,A3new,G1,G2 \
    --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 --out ../out/harness/judge_wave10b
python3 wave10/harness_wave10b_report.py --dev-root ../out/harness \
    --judge ../out/harness/judge_wave10b/judge_report.json --regress ../out/harness/wave10b_regress.json \
    --arms A3cur,A3new,G1,G2 --out ../out/harness/wave10b_report.md
```

