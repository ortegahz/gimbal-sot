---
name: tracker-gatekeeper
description: |
  Judge whether a tracker change is a real improvement and whether it may ship: numerical alignment gates
  against the PyTorch reference, per-frame tracking metrics (center error, lost frames, search-window escape
  count), same-source controlled A/B, and a serial verdict funnel that never sums metrics into one score.
  Load this skill whenever the user asks 这个改动能不能上 / A-B 判一下 / 跟丢率怎么算 / 出门禁报告 /
  数值对齐过没过 / 复现了没有. Do NOT use it to run training, to build the gimbal adapters (use
  gimbal-adapter-builder), or to export and verify models on a board (use edge-deploy-operator).
metadata:
  short-description: 跟踪评测与门禁（对齐门 + 逐帧判据 + 受控 A/B）
---

# Tracker Gatekeeper

用**串行漏斗**给出可审计的判决。**绝不加权求和**；**不给单点当结论**；**判据必须先于结果落盘**。

## 0. 判据先落规格（避免「照着答案写判据」）

1. 判据写进**独立文件**（`docs/` 或 `src/` 下的 spec），**时间上早于任何结果落盘**。
2. 配一个**只吃产物**的机器判定器（CSV/JSON → PASS/FAIL），**不复述报告正文**；报告与产物不一致时**以判定器为准**。
3. 必须配**反向判据**（防偷偷放松口径），且**判定器本身也要被审计**（yolo 工程实测修掉过 12 处假通过）。
4. 报告正文由产物**现场生成**，**禁止手抄**；缺陷要修在生成器里，不是 Markdown 里。

## 1. 三层串行漏斗（一票否决 → 帕累托 → 同基准效用）

| 层 | 内容 | 规则 |
|:--|:--|:--|
| **一级：红线** | 数值对齐门 + 不退化 | **一票否决**；不过就不许进二级 |
| **二级：帕累托** | 多指标占优 | 只能在**同域同口径**的指标间比；返回帕累托极大集，**不做加权** |
| **三级：同基准效用** | 与**同一基线、同一口径**比 | 效用公式必须写死并可复算；**禁止跨口径相减** |

🔴 **绝不把多路判据揉成一个「综合分」**（`memory/rules.md` §五）。

## 2. 一级红线：数值对齐门（已核实，可直接用）

来自上游 `third_party/TaCo-Tracker/README.md` §7 与 `deploy/verify_utils.py`：

| 对象 | 判据 |
|:--|:--|
| 搜索图输出 | 有限值；**相对 L2 ≤ 0.02**；**最大绝对误差 ≤ max(0.005, 0.05 × 参考最大绝对值)**；**预测峰值格不变**；**解码框 IoU ≥ 0.98** |
| 模板算子缓存 | 有限值 + **相对 L2 ≤ 0.02** |
| RKNN 搜索图 | **零 CPU fallback 算子** |
| ONNX 阶段 | ORT FP32 vs PyTorch FP32：相对 L2 ≤ 1e-4、峰值格一致、框误差 ≤ 1e-5 |

🔴 **本工程自己的业务门（跟丢率 / FAR / 交付线）尚未定义** —— 判决里必须写「业务门待定义」，
**不得**把上游或别的工程的数字当成本工程的交付线。

## 3. 逐帧指标口径（吊舱场景）

| 指标 | 定义要点 |
|:--|:--|
| **中心误差** | 逐帧 `‖pred − gt‖`，报 **p50 / p95**（抗离群），不报均值单点 |
| **跟丢帧数 / 跟丢率** | 明确「跟丢」判据（误差 > 阈值 或 无输出），**分母写清**（GT 帧 / 有输出帧 / 全帧） |
| **跳出搜索窗次数** | 目标中心落在 search crop 之外 ⇒ 计数；这是吊舱抖动的**直接证据指标** |
| **FAR / 帧** | 仅在有 GT 且匹配口径写死时使用；**跨口径不许相减** |
| **时延** | 搜索图 / 模板图 / 端到端**三个口径分开报**；**必须标注哪块板**（`rules.md` §七） |

🔴 **抽样结论先做权重审计**：拿几条序列下结论前，先算各序列占全局的**帧数权重**；
长序未进样本前**不得下结论**（yolo 实测：只跑 4 序时是「板端更优」，补上占 80.1% 帧数的第 5 序后**反转**）。

## 4. 受控 A/B（归因能力的底线）

1. **同源**：同一份帧、同初始化框、同一批检测/缓存；**只切一个变量**。
2. **多臂**：臂数 > 2 时用**家族中位数**（单臂会被种子噪声带偏）；权重平均类确定性轴可单臂判决。
3. **公平性对照**：若某臂改变了输出覆盖率，必须补一条**同锚点密度**的对照臂，否则头条数字是覆盖率 artifact。
4. **否定性结论必须量中间量**（不是「没效果」，而是「哪个中间量没动」）。
5. **禁止越级对比**「别人论文里的 SOTA 数字」——口径、域、GT 全不同。

## 5. 复现判定（EXACT / BAND / NOT_REPRO）

- **EXACT**：逐项落在容差内（容差必须写死，按本工程标定）。
- **BAND**：落在**基线自身相邻 epoch / 多种子包络**内。
- **NOT_REPRO**：超出包络。🔴 **NOT_REPRO ≠ 「调度错了」**（yolo 实测新调度下的对照臂也判 NOT_REPRO）
  ⇒ 必须回日志逐项核对口径，而不是直接推翻结论。

## 6. 门禁报告必须含（缺一项视为未完成）

脚本相对路径 + **可复制完整命令** + **执行机**（含哪块板）+ **产物路径** + **逐序列明细**（不是只有汇总）+
**逐项判据结果** + **明确写出「哪些门尚未定义」**。

## 7. 禁止

- 不加权求和；不给单点当结论；不把服务器数字当板端数字；不把 RV1126B 的数当 RK3588 的数。
- 不在结果出来之后改判据；不手抄报告正文；不 push；不自启重活。

参考：`memory/rules.md` §五 / §六 / §七、`memory/memory.md` §3、`docs/03-端侧部署路线.md` §1.3。
