# gimbal-sot · 精简背景（5 分钟上手卡）

> **用途**：新会话 5 分钟建立上下文。详细证据看 `memory/memory.md`（索引头 + 活章）与 `memory/archive/`。
> **配套**：方法论 SOP 在 `skills/`（4 个 skill + `REGISTRY.md`），**不在本文件重复**。
> **铁律正文**：`memory/rules.md`（动手前必读）。

---

## 0. 30 秒摘要

**吊舱（机载/车载光电转台）单目标跟踪（SOT）工程**，目标平台 = **端侧 NPU ARM（RK3588 / Hi3519A）**。
三个核心难点：**高频角抖动把目标甩出局部搜索窗**、**剧烈晃动造成运动模糊污染模板**、**可见光与红外（白热/黑热）成像机理差异大**。

当前阶段 = **底座选型（已收口）+ DTB70 多算法精度验证（12 模型，已完成）+ 全量 OSD 渲染（已完成）
+ 吊舱 harness（外围控制环）实测（**12 臂**全量 DTB70 + 5 条吊舱片段重渲染 + 受限扫描，已完成；**第四波 + 第五波 + 第六波（共 48 个臂）+ 第七波 R4 不可达诊断 + 第八波 D1–D8（DS2 全 70 + 门限收紧）+ 第九波 A（GT-free 多臂逐帧择优离线研究）+ 第九波 B（回退 + 几何一致 / 共识离线研究）+ 第十波 A（序列级健康度回退离线）+ 第十波 B（两段式 GMC 全 70）+ 第十一波（跟踪器级 TTA：T1–T4 / A0t 全 70 真臂）+ 第十二波（翻转对齐修复 + 一致性门控融合 + T1/A0t Blind 泛化），均未过门、未实装**见活章 §12 / §13 / §14 / §15 / §16 / §17 / §18 / §19 / §20 / §21 / §22）**；
端侧导出上板 / 训练混训**仍未开工**。**未训练、未导出、未上板**；harness **R3 已修（PASS）、R4 仍 FAIL（Dev 与 Blind 双口径）⇒ 仍不得当交付配置**（见活章 **§10 / §11 / §12 / §13 / §17 / §18 / §19** 与 `docs/08 ~ 25`）。
（服务器已有 TaCo / AVTrack / ORTrack 权重，清单见 `memory.md` §2）。

🔴 **阶段总结（2026-12-15，`docs/30` / 活章 §22）**：第八~十二波累计 **66 个真臂 + 22 条离线规则无一过门** ⇒ 视觉 GMC 门限层 + 现有 GT-free 诊断量 + 跟踪器级 TTA **三条路到头**；**判据有两套口径**（第八~十波 `R4 < 3 且 AUC > 69.80` / 第十一~十二波 `AUC ≥ 70.10 且 退化 ≤ 5`，是否统一待确认）；**下一步方向待用户决定**（`docs/30` §7 列 5 个候选）。

| 优先级 | 底座 | pin | 许可 | 定位 |
|:--|:--|:--|:--|:--|
| **P0** | **TaCo-Tracker**（`TsingWei/TaCo-Tracker`） | `2c9aa91`（2026-11-26） | Apache-2.0 | **RK3588 主力**：自带 ONNX / ncnn / **RKNN** 导出与数值校验 |
| **P1** | **LightFC**（`LiYunfengLYF/LightFC`） | `97dc340`（2024-01-12） | MIT | **Hi3519A / 低算力备选**：纯卷积骨干（MobileNetV2）；**无导出脚本** |

两个上游以 **git submodule** 挂在 `third_party/`，**父仓库一行不改**（要改走 `patches/`）。

## 1. 三条工作线状态

| 线 | 状态 | 关键事实 |
|:--|:--|:--|
| 底座选型 + 下载 | ✅ 收口 | 见上表；理由与代码级证据在 `docs/01` |
| 结构 / 文档 / 记忆库 / skill | ✅ 收口 | `README.md` + `docs/00~03` + `memory/` + `skills/`；本地提交；🔴 **已配置 remote `ortegahz`（URL 内嵌 GitHub PAT ⇒ 建议改 credential helper / 轮换 token），未 push** |
| 4 项吊舱外挂 | 🟡 harness 已实现并实测（**未达交付线**） | 四道防线 + **路径 C 检测器重捕获**落 `src/gimbal_harness.py`，判据 `docs/07` 跑前落盘；**12 臂**全量 DTB70（第四波）+ 第五波 A11/A12 + **Blind（UAV123 子集 71 条）** + 5 片段 OSD 前后对比 + 受限单变量扫描；**R3 PASS / R4 FAIL（Dev 与 Blind 双口径）**；+ **第九波 A（C5a/C5b 首次 R4 2 条，但 AUC 低于 A3）+ 第九波 B（F3 退化 3 条、M4 70.00 / 4 条，均未过门）+ 第十波 A（K1–K5 健康度回退，无一过门）+ 第十波 B（两段式 GMC G1/G2 = 69.35 / 退化 6，未过门；回归 70/70 md5 一致）+ 第十一波（跟踪器级 TTA：T1 70.14 / 退化 6、T2 69.88 / 6、T3 54.01 / 59、T4 57.50 / 58、A0t 67.88 = A0 +0.67；翻转路「翻回后错位 1 格」机理已定位）+ 第十二波（翻转对齐修复 T3f 68.22 / 退化 6、门控融合 T5 69.76 / 6、T4f 69.08 / 7，**无臂达标**；A3 回归 70/70 md5 一致）**；见活章 **§10 / §11 / §12 / §13 / §16 / §17 / §18 / §19 / §20 / §21** 与 `docs/08 ~ 29` |
| 吊舱 harness 实测（12 臂 + 5 片段 + 扫描 + Blind） | ✅ 已完成（第二波 2026-12-09 + 第三波 2026-12-10） | Dev 最好 = **A6**（AUC 70.16，**已退役**）；🔴 **Blind 上 A3 65.58 < A0 66.36、A9 66.40 ≈ A0 ⇒ Dev 增益不迁移**；A3 Dev 69.80；A0 与历史 ORTrack 口径逐位一致；**R1/R2/R3/R5 PASS，R4 FAIL**（A3 退化 5 条 > 容差 3；第五波最优 W7 退化 3 条，**仍未 < 3**）；🔴 A6 的增益主要来自调参集序列 `Gull2`（15.21→51.94），非调参 66 序列上 A6 70.13 < A3 70.30；产物服务器 `out/harness/`、本地回灌 `workspace/cache/gimbal-sot/harness/{clips,clips_wave3}/`（各 30 文件 md5 一致） |
| 端侧导出 / 上板 | ⬜ 未开工 | 路线与验收门见 `docs/03`；RK3588 起点 = `export_rknn.py --target rk3588` |
| 训练 / 混训 | ⬜ 未开工 | 无数据集、无训练脚本、无权重 |
| DTB70 多算法精度验证 + 全量 OSD | ✅ 已完成（2026-12-09） | **12 模型**（TaCo-T/S/B + AVTrack 6 变体 + ORTrack 2 变体 + Aba-ViTrack）；**最好 = ORTrack-deit_tiny**（AUC 67.21 / P 85.21 / P_Norm 81.64）、**最差 = Aba-ViTrack**（AUC 54.29）；12 模型各 70 mp4 + 70 张 12 宫格 jpg；见活章 **§9** 与 `docs/06` |

## 2. 🔴 已核实的关键事实（别凭印象）

| 事实 | 证据 |
|:--|:--|
| **两个仓库都没有红外/TIR 分支、STAM、Anti-UAV/LasHeR 代码** ⇒ 双光适配必须自研 | 全仓 grep；唯一 `rgbt` 命中 = `LightFC/lib/test/vot_utils/vot.py:37` |
| **两个仓库都没有在线模板更新** ⇒ 锚定模板天然不被污染，但**外观自适应为零**；要新增的是「受门控的动态模板」 | TaCo 全仓无 `update_template` 类实现；LightFC tracker 无 update |
| **TaCo 的 RKNN 只做 FP16**（`do_quantization=False`）⇒ 「INT8 零掉点」**无实测依据** | `third_party/TaCo-Tracker/deploy/export_rknn.py:62` |
| 默认搜索倍率 **4.0**（TaCo `template 128 / search 256 / stride 16`） | `TaCo-Tracker/config.py:26-52`；`LightFC/experiments/lightfc/*.yaml:108/109` |
| 搜索窗裁剪是**纯函数、单点可改**（GMC / 陀螺前馈落点） | `TaCo-Tracker/tracker.py:39` + `_prepare_search()`(L179)；`LightFC/lib/test/tracker/lightfc.py:55` |
| 上游 README 的 **183.6 FPS 是 RV1126B，不是 RK3588** | `TaCo-Tracker/README.md` 模型表 |
| 上游自带**数值对齐门**可直接当回归判据 | 相对 L2 ≤ 0.02 / 峰值格不变 / 解码框 IoU ≥ 0.98 / 搜索图零 CPU fallback（`TaCo-Tracker/README.md` §7） |
| **DTB70 实测最好（已更新）** | **ORTrack-deit_tiny**：AUC **67.21** / P@20px **85.21** / P_Norm **81.64** / 跟丢 14.83% / 8.34 ms/帧（GPU FP32）；AVTrack 最好 = `vit_tiny_distilled`（66.11）；**TaCo-B 65.89 已不再是最好** | 活章 **§9** / `docs/06` |
| 服务器 Aba-ViTrack 权重 | `/mnt/data/siping/code/Aba-ViTrack-2023SOTA/checkpoints/ckpt.pth`（纯 state_dict，疑为板端定制/裁剪版本；已与该 repo 自带 `demo.py` 逐帧对账） | 实测 |
| AVTrack-2024SOTA 服务器副本 | **不可用于跟踪**（`lib/test/tracker/avtrack.py` 导出 ONNX 后 `return`，tracker 残缺）；要用就用本地干净上游 `workspace/AVTrack`（git `a907c5f`）rsync 到 `/mnt/data/siping/gimbal_sot/code/AVTrack` | 实测 |
| AVTrack / ORTrack 离线运行 | 上游 `build_*()` 把 `pretrained=True` 写死 ⇒ 离线 eva02 `URLError`；`scripts/dtb70_track_repo.py` 内置 `pretrained=False` + ONNX 导出 no-op 补丁（ckpt `strict=True` 覆盖，语义等价） | 实测 |

## 3. 环境速查（与 yolo 同环境；完整版 `memory/rules.md` §十一）

| 项 | 值 |
|:--|:--|
| 本地工程（唯一可写） | `workspace/gimbal-sot/` |
| 服务器 | `ssh -p 32222 huangzhe@192.168.99.40`（22 关闭）；conda env `uav`；数据集根 `/mnt/data/siping/datasets`；**本工程服务器目录待指定** |
| 板卡（两块并存） | `192.168.0.64` = EVM3588（Ubuntu 20.04.6 / librknnrt 2.3.0）；`192.168.0.211` = Orange Pi CM5（Debian 12 / librknnrt 2.2.0）。**口令见 yolo `manu/memory/rules.md` §1b，本仓库不复制** |
| NFS（板卡挂 host） | `mount -t nfs 192.168.0.115:/run/media/manu/SSD960-LOCAL/nfs /mnt/manu -o nolock,soft,timeo=5,retrans=2` |
| 交叉编译 | `.../rk3588/rk3588_cross_toolchain/gcc-buildroot-9.3.0-...`，前缀 **`aarch64-rockchip-linux-gnu-`**；**严禁 `-I/usr/include`**；`-ffp-contract=off` |
| Hi3519A | **本工作区暂无硬件与工具链**（NNIE 路线全部待验证） |

## 4. 下一步（先便宜后贵）

1. 🔴 **R3 记账已修完**（diag 记 `state_used` + A2/A3/A5 用新 diag 重跑 + judge R3 改用 `state_used` ⇒ **R3 PASS**；A3 新旧指标逐位一致）；**剩下 R4**：容差「退化序列 < 3」是 🟡 待标定值，A3/A6 各 5 条、A2 6 条、A1 4 条、A4 7 条退化 ⇒ 需要**真正的盲测集 + 业务门**才能定交付线（机理见 `docs/09`）。
2. ~~**全量验证扫描里最好的单变量**：`gmc_downscale=2` … **尚未做全 70 验证**~~ **已做（第八波，2026-12-14）**：DS2 全 70 = **69.27 < A3 69.80**（−0.53 pp）、跟丢 10.27%、退化 5 条（集合换成 Animal2 / Horse1 / Motor1 / Surfing12 / Yacht2）、Blind 64.84 < A3 65.58；唯一确定收益是时延 34.5 → 21.1 ms/帧 ⇒ **子集不是可靠代理再次应验；DS2 不进交付**（`docs/17` / 活章 §16）。
2b. 🔴 **GT-free 多臂逐帧择优已做（第九波 A，2026-12-14）**：10 条预注册规则在 Dev 全 70 上**无一同时满足 R4 < 3 且 AUC > A3 69.80**；C5a / C5b 首次 R4 PASS（各 2 条）但 AUC 69.09 / 69.02 低于 A3；C4a 69.85（+0.05 pp，噪声内）仍退化 4 条。**根因中间量**：`norm_score` 跨裁剪路径不可比（A3 明显更准的 11 条序列上 A0h 均值 0.600 ≈ A3 0.603，argmax 规则仍选 A0h 50.4% 帧）⇒ **「按分数择优」这条路不通**，未实装（`docs/18` / `docs/19` / 活章 §17）；下一步要换**能判别「跟错」的 GT-free 量**或上**新组件**（陀螺 / IMU 前馈、硬件光流、学习式门控）。
2c. 🔴 **回退 + 几何一致 / 共识已做（第九波 B，2026-12-14）**：7 条预注册规则在 Dev 全 70 上**无一同时满足 R4 < 3 且 AUC > A3 69.80**；**F1 ≡ M1 ≡ A3**（几何连续对主臂粘滞）；F3 69.72 / 退化 3（救回 Animal2、Yacht2）；AUC 最高 M4 70.00 / 退化 4；Blind（只报）F2 68.85(0) / F3 68.88(0) / M4b 69.04(1)。在线成本 k×（F 类 2×、M2 3×、M3/M4 7×）；未实装（`docs/20` / `docs/21` / 活章 §18）⇒ 「多臂择优」的 Dev 上限 = 帕累托 {A3, C4a, M4}，**没有 (AUC > 69.80, 退化 < 3) 的点**。
2d. 🔴 **两条新组件路线已做（第十波，2026-12-14），均否定**：① **序列级健康度回退**（离线，K1–K5）：诊断量里只有 `frozen_rate` 有区分度，但命中 1–2/5、误切 2–11 条，被切序列 A0h−A3 合计 −4.79 ~ −136.20 pp；`gmc_rej_rate` 全 70 条恒为 0（零区分度）；最好 K5 = 68.58 / 退化 3（Dev）但 Blind 68.12(2) ⇒ Dev/Blind 背离。② **两段式 GMC**（`gmc_two_stage`，底座 A3，全 70 真臂）：G1 = G2 = **69.35 / 跟丢 10.69% / 退化 6 条**（救回 Animal3 / Kiting，新打崩 Horse1 / Horse2 / Surfing06）；第一段只被拒 4/15707 帧 ⇒ G1 vs G2 仅差 Skiing1 的 3 帧；第二段残差 p50–p95 = 0.48–3.06 px ⇒ **「DS2 失败是因为低分辨率估不准」被否定**；服务器时延 27.8 → 42.8 ms/帧（板端未测）。回归：A3cur vs A3new **70/70 序列 md5 一致**（`docs/22`~`docs/25` / 活章 §19）。
2e. 🔴 **跟踪器级 TTA 已做（第十一波，2026-12-15），未过门**：响应图级融合（不训练 / 不换权重）。**T1（dual_static）AUC 70.14 ≥ 70.10 ✅ 但 R4 退化 6 > 5 ❌**；T2（dual_refresh）69.88 / 6；T3（flip）54.01 / 59；T4（dual_flip）57.50 / 58；A0t（A0h + dual_static）67.88 = **A0 + 0.67 pp**（但跟丢 14.83% → 15.58%）。**机理**：翻转路与原路**恒定错位 1 格**（`corr(sf, flip(s0))` 在 x 平移 +1 时 r=0.99）⇒ 融合双峰、两路分数负相关 −0.668、44.6% 帧峰被砍 ⇒ 状态机误判低置信 → REDETECT 风暴；双模板两路高度一致（|Δ| p50 0.042，融合峰比 1.013），**失效只在 3.7% 的分歧帧**（非 TRACK 占比 16.5% vs 3.5%）。回归 A3new11 vs A3 **70/70 md5 一致**（`docs/26` / `docs/27` / 活章 §20）。（第十一波遗留的「翻转对齐变体」已在第十二波立臂 T3f ⇒ 见 2g。）
2g. 🔴 **翻转对齐修复 + 一致性门控融合已做（第十二波，2026-12-15），未过门**：T5（两路解码框 IoU ≥ 0.5 才融合）69.76 / 退化 6；T3f（翻回后 x roll +1）68.22 / 6（T3 54.01 → **+14.21 pp**，两路分数相关 −0.668 → +0.951）；T4f 69.08 / 7。**机理**：门控触发率 97.9%（IoU p50 0.949）而分歧帧里仍有 324/446 帧被融合 ⇒「框一致 ≠ 分数一致」；翻转对齐只消除双峰，不消除两路分数口径差。回归 A3new12 vs A3 **70/70 md5 一致**；翻转自检 18/18（修复后 corr 0.9524~0.9969）（`docs/28` / `docs/29` / 活章 §21）。**待用户决定**：TTA 线是否停。
2h. 🔴 **阶段总结已出（2026-12-15，`docs/30` / 活章 §22）**：第八~十二波**无一过门**（AUC 最高 T1 = 70.14 / 退化 6；唯一 R4 PASS = 离线 C5a / C5b 但 AUC 低于 A3）；已否定假设 8 条（带中间量，见 `docs/30` §5）；**候选方向 5 条**：① 高置信帧旁路运动门 / 尺度守卫（最便宜、成功率低）② 授权训练类 ③ 授权换底座 ④ R4 改业务口径（属改判据）⑤ 硬件类（陀螺 / IMU、硬件光流；DTB70 无传感器数据）⇒ **需用户点头后才能继续**。
3. ✅ **路径 C 检测器重捕获已接入（A6）**：`yolov8s` COCO 只推理，AUC 70.16 / 重捕命中 75.86% / 37.91 ms/帧；**但 `v13_rider` 仍未救回**（159/180 帧 REDETECT、0 重捕；候选类别只有 car/motorcycle、**无 person** ⇒ 域不匹配）⇒ 下一步是**换域匹配检测器或加类别/尺度先验**，不是调门限。
4. **受门控的动态模板**（需训练/微调；红外极性翻转必须由**外部信号**触发重置）。
5. **搜索倍率 4.0 → 5.0~6.0 + 可见光/红外 1:1 混训 + 抖动/模糊/极性增强**（必须重训，最贵）。

部署侧并行：RK3588 走 `deploy/export_onnx.py` → `deploy/export_rknn.py --target rk3588` → 板上 demo / benchmark。

⚠️ **换底座需单独评估**：AVTrack / ORTrack 在 DTB70 上比 TaCo 更好，但**导出 + 板端数值对齐验证本轮未做**；
换底座属于 `docs/01` 选型变更，不能只凭 DTB70 指标决定。

## 5. 待用户确认的阻塞项（**别自行假设**）

1. 吊舱是**可见光/红外两路独立切换（单模态）**还是**双光同时输入融合**？
2. ~~**服务器侧 gimbal-sot 工程目录**用哪个？~~ **已定**（2026-12-08）：`/mnt/data/siping/gimbal_sot/{video,frames,weights,code,out}`。
3. **Hi3519A 板卡与工具链**在哪？
4. ~~**R4 容差**怎么标定 + 是否划 blind 子集？~~ **已定**（2026-12-10）：**`< 3 条`（退化 > 5 pp）硬门禁不放宽**；**DTB70 = Dev**、**UAV123 = Blind**（71/123 条），每次发版必须同时报双分数。
5. ~~**上一轮 fork 的越权写盘是否回滚**？~~ **已回滚并复核**（2026-12-10）：md5 = git HEAD（`9cec698b…` / `07c72a43…`）、`install_project_skills.sh --check` **rc=0**、`~/.codex/skills/three-track-gatekeeper/SKILL.md` 未触碰。
6. ~~**业务门**怎么定？~~ **已定**（2026-12-10）：B1 跟丢 ≤10.0% / B2 假重捕·误锁 ≤3.0% / B3 面积膨胀 ≤2.0% / B4 端侧 ≤33.0 ms + 控制环 ≤5 ms；**B4 未测 ⇒ 业务门不完整 ⇒ 任何臂都不得当交付配置**。
7. 🔴 **R4 何时压进 `< 3 条`**：**56 个真臂无一达标**（最优 3 条：W7 / Z2 / Z3 / Z4 / Z5 / Z8 / Z10 / Z11 / Z12 / D2 / D8）；🔴 **结构性冲突**：`Animal2` 需「GMC 开 + 无 kalman/motion_gate/scale_guard」，`Surfing04` 需「GMC 关」⇒ 现有组件集合无法同时满足；**第七波已用逐帧证据证明这是结构性互斥**（`docs/15`）：`Surfing04` 要 GMC 关、`Animal2` 要 GMC 开且不加三件套，逐帧判别器要么不触发、要么误伤 33/65 条非退化序列 ⇒ 需**新组件**（陀螺/IMU 前馈、硬件光流、学习式门控）；Blind 上 A3/A9 各 7 条 ⇒ **R4 仍 FAIL，仍不得当交付配置**（`docs/13` / `docs/14` / `docs/15` / `docs/17`）；**第八波在 DS2 尺度下复核：互斥依旧**；**第九波 A 首次出现 R4 PASS 的配置（离线合成 C5a / C5b 各 2 条），但 AUC 69.09 / 69.02 < A3 69.80 ⇒ 成功判据未达成、未实装**（`docs/19` / 活章 §17）；**第十波两条新组件线（序列级健康度回退 / 两段式 GMC）同样未达成**（`docs/24` / `docs/25` / 活章 §19）；**第十一波（跟踪器级 TTA）仍未达成**（`docs/26` / `docs/27` / 活章 §20）；**第十二波（翻转对齐修复 + 门控融合）仍未达成**（`docs/28` / `docs/29` / 活章 §21）⇒ 视觉 GMC + 现有诊断量 + 跟踪器级 TTA 这三条路都已到头，**是否转向陀螺 / IMU 前馈、硬件光流或业务自训检测器，需用户决定**；**阶段总结（2026-12-15，`docs/30` / 活章 §22）：累计 66 真臂 + 22 离线规则无一过门，判据两套口径是否统一待确认，候选方向 5 条见 `docs/30` §7**。
8. **Blind 覆盖缺口**（UAV123 123 条 → 实际 71 条）是否补齐？**检测器替换路线**（业务自训 + 类别锁 + Z0 门）何时开工？

## 6. 常用命令

```bash
# 记忆库自检（七道闸门）/ 滚动归档 / 重锚
python3 memory/tools/check_memory.py
python3 memory/tools/roll_memory.py --dry
python3 memory/tools/roll_memory.py --rebuild-manifest

# skill 校验 / 部署 / 只比对
python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/<name>
bash skills/install_project_skills.sh
bash skills/install_project_skills.sh --check

# 拉上游
bash scripts/bootstrap.sh

# DTB70 多算法评测（单模型 / 全部 8 个新模型 / 上游复算 / 出表）
MODEL_NAME=AVTrack-deit_tiny TRACKER=avtrack PARAM=deit_tiny_patch16_224 REPO_LOCAL=../AVTrack \
  CKPT=/mnt/data/siping/datasets/manu/AVTrack/Model/deit_tiny_patch16_224/AVTrack_ep0300.pth.tar \
  GPU_ID=0 bash scripts/run_dtb70_repo_eval.sh
PARALLEL=3 GPUS=0,1,2 bash scripts/run_dtb70_multi.sh      # 清单：scripts/dtb70_models.tsv
bash scripts/dtb70_crosscheck.sh                          # 上游 metrics.py 独立复算
python3 scripts/dtb70_report_tables.py --out /tmp/dtb70_tables.md
```
