# gimbal-sot · 记忆库主档（入口 + 活章）

> **一句话**：`memory/memory.md` 是**入口 + 活章**；历史正文在 `memory/archive/` 分卷里（**只增不改**）。
> **找历史**走 §6 导航表（不要线性读归档）；**写方法**去 `skills/`，不要写进 memory。
> 入口说明 `memory/README.md` ｜ 铁律正文 `memory/rules.md` ｜ 5 分钟上下文 `memory/memory_compact.md`。

---

## 0. 铁律速览（正文在 `memory/rules.md`，**动手前必读**）

| # | 铁律 | 一句话 |
|:--|:--|:--|
| 〇 | **本地优先** | 只改本地 `workspace/gimbal-sot/`；服务器/板卡靠 **md5 比对**确认落地，**严禁直接改服务器代码** |
| 〇之二 | **submodule 只读** | `third_party/` 两个上游**一行不改**；要改走 `patches/`（记录上游 commit，可重放） |
| 〇之三 | **任务边界** | 只做用户交代的事；**禁止自启未授权实验**（训练 / 推理 / 导出 / 板上评测 / 数据下载） |
| 〇之四 | **提交边界** | `git add/commit/push` **需用户当轮明确要求**；交付 = 改动清单 + 验证命令 + 明说「是否已提交」 |
| 一 | **权重与产物不入库** | `*.pth/*.pt/*.onnx/*.rknn/*.om/*.wk` 与 `outputs/ runs/ build/` 一律挡在仓库外 |
| 二 | **事实 vs 方法** | 事实（状态/指标/结论）进 `memory/`；方法（SOP/判据/规程）进 `skills/`；**互不复制** |
| 三 | **记忆库纪律** | 新章节只写 BODY 区 + §6.2 补索引（脚本自动）；归档卷**只增不改**；改完必跑 `check_memory.py` |
| 四 | **skill 纪律** | 只改 `skills/` 源 → `install_project_skills.sh` 部署 → md5 双侧全绿；**新会话才生效** |
| 五 | **受控 A/B** | 重大非继承性实验必须同源受控 A/B；**绝不加权求和**多路判据；否定性结论**必须量中间量** |
| 六 | **可复现记录** | 每条结论必带**脚本相对路径 + 可复制完整命令 + 执行机 + 产物路径** |
| 七 | **端侧纪律** | 串行、**一跑一验**、同一测试**连续失败 2 次即停**；**数值对齐优先于「跑通」**；时延/FPS **必须标注是哪块板** |
| 八 | **算力归属** | 训练/推理/评测/导出/长跑一律上服务器；host 只做编辑与抽检；**开子代理前先量 `uptime; free -m`** |
| 九 | **双光口径** | 红外**极性翻转（白热/黑热）必须由外部信号显式触发模板重置**；不许用「模板相似度」自动判 |
| 十 | **子代理纪律** | 派生前把铁律原文写进 context；范围非重叠；**结论是自述，落盘与外部副作用必须主控复核**；用完就关 |
| 十一 | **环境** | 服务器 / 板卡（**两块并存**）/ NFS / 交叉编译的**当前生效值**只在 `rules.md` §十一；**时延数字必须标注哪块板**；**不复制板卡明文口令** |

---

## 1. 当前状态快照（2026-12-15）

### 1.1 工程阶段

| 线 | 状态 | 关键事实 |
|:--|:--|:--|
| **底座选型 + 下载** | ✅ 已收口 | 两个上游以 submodule 挂在 `third_party/`：`TaCo-Tracker@2c9aa91`（P0，RK3588）、`LightFC@97dc340`（P1，Hi3519A/低算力） |
| **结构 / 文档** | ✅ 已收口 | `README.md` + `docs/00~03` + `scripts/bootstrap.sh` + `.gitignore`；本地 2 个提交（`4da59ba` 建库、`0f69240` 忽略 `.idea/`） |
| **记忆库 / skill 体系** | ✅ 本轮建立 | `memory/`（入口 + 索引头 + 活章 + 铁律 + 5 分钟卡 + 归档 + 校验工具）、`skills/`（4 个 skill + REGISTRY + 白名单双部署脚本） |
| **4 项吊舱外挂** | 🟡 harness 已实现并实测（**未达交付线**） | 四道防线落 `src/gimbal_harness.py`（判据 `docs/07` 跑前落盘）；**12 臂**全量 DTB70（A0–A10，第四波）+ 第五波 **A11/A12 + S/V/X/W/Y 系列** + 第六波 **Z1–Z12**（共 48 个臂）+ 第七波 **R4 不可达诊断**（`docs/15`）+ 第八波 **D1–D8**（`docs/16` 规格 / `docs/17` 结果）+ **第九波 A（GT-free 多臂逐帧择优离线研究，`docs/18` 规格 / `docs/19` 结果）+ 第九波 B（回退 + 几何一致 / 共识，`docs/20` 规格 / `docs/21` 结果）** + **Blind（UAV123 子集 71 条）**+ 5 条吊舱片段重渲染 + 受限单变量扫描见活章 **§10 / §11 / §12 / §13 / §16 / §17 / §18 / §19 / §20 / §21 / §22** 与 `docs/08 ~ 30`；**R3 已修（PASS），R4 仍 FAIL（Dev 与 Blind 双口径）⇒ 仍不得当交付配置**；**阶段总结（2026-12-15）：第八~十二波累计 66 真臂 + 22 离线规则无一过门，方向待用户决定**；动态模板 / 倍率放大 / 双光混训仍需重训，未做 |
| **吊舱 harness 实测（8 臂 + 5 片段 + 扫描）** | ✅ 已完成（第二波 + 第三波） | 产物：服务器 `out/harness/`（含 `judge_wave1 / judge_final / judge_wave3`、`clips / clips_wave3`、`A2/A3/A5_legacy_wave2_20261209`、`A3_degraded_mechanism.md`、`wave3_report.md`）；本地回灌 `workspace/cache/gimbal-sot/harness/{clips,clips_wave3}/`（各 30 文件 md5 双侧一致）；报告 `docs/08`（第二波）、`docs/09`（退化机理）、`docs/10`（第三波），全部机器生成 |
| **端侧导出 / 上板** | ⬜ 未开工 | 路线与验收门见 `docs/03`；**未导出、未上板** |
| **训练 / 混训** | ⬜ 未开工 | 无数据集、无训练脚本、无权重 |
| **跟踪 + 渲染冒烟** | ✅ 首次跑通 | TaCo-T（PyTorch / CPU / FP32）跟踪一条 IQA 判定为「好」的 VIS 视频子片段并渲染 OSD，见活章 **§4** |
| **多视频 × 多目标 SOT 批量测试** | ✅ 本轮完成 | **8 条独立单目标 run**（5 个片段，各取前 180 帧）全部跑完并渲染；**3/8 全程贴住、1/8 中途误锁后重锁、4/8 换目标或跟丢**，见活章 **§5** |
| **整段渲染（VIDEO00011 全 1505 帧）** | ✅ 本轮完成 | 用户要求「渲染太短，把这个视频渲染完」⇒ 整段 1505 帧（≈50.2 s）跟踪 + 渲染，判据全过；**#0~#~425 贴住，#426 起丢失**，见活章 **§6** |
| **DTB70 多算法精度验证（12 模型）+ 全量 OSD** | ✅ 本轮完成 | TaCo-T/S/B + AVTrack 6 变体 + ORTrack 2 变体 + Aba-ViTrack；70/70 序列、GT 15 777 = 预测 15 777；**最好 = ORTrack-deit_tiny（AUC 67.21 / P 85.21 / P_Norm 81.64）**、**最差 = Aba-ViTrack（AUC 54.29）**；12 模型各 70 mp4 + 70 张 12 宫格 jpg；上游 `metrics.py` 复算全部一致；见活章 **§9** 与 `docs/06` |

### 1.2 待用户确认（**阻塞项，别自行假设**）

| # | 问题 | 影响 |
|:--|:--|:--|
| 1 | 吊舱是**可见光/红外两路独立切换（单模态输入）**，还是**双光同时输入做融合跟踪**？ | 决定 `docs/02` 第 4 项走「单模型混训」还是「双流融合」；也决定红外数据集的接入方式 |
| 2 | **服务器侧 gimbal-sot 工程目录**用哪个（yolo 用 `/tmp/pycharm_project_a7d966e6`；本工程需新目录或子目录）？ | 决定代码同步与重活落点 |
| 2 | ~~**服务器侧 gimbal-sot 工程目录**用哪个？~~ **已定**（2026-12-08）：`/mnt/data/siping/gimbal_sot/{video,frames,weights,code,out}`（**未动 yolo 路径**） | 已收口 |
| 3 | **Hi3519A 板卡与工具链**在哪（yolo 环境里只有 RK3588 两块板）？ | 决定 `docs/03` §2 的 NNIE 路线能否开工 |
| 4 | 🔴 **R4 何时压进 `< 3 条` / 下一步方向怎么选**：第八~十二波累计 **66 个真臂 + 22 条离线规则无一过门**（AUC 最高 T1 = 70.14 / 退化 6；唯一 R4 PASS = 离线 C5a / C5b 但 AUC 低于 A3）；视觉 GMC 门限层 + 现有 GT-free 诊断量 + 跟踪器级 TTA 三条路到头 ⇒ 候选方向（旁路守卫 / 训练类 / 换底座 / R4 改业务口径 / 硬件类）**待用户决定**（`docs/30` / 活章 §22） | 决定能否出交付配置、以及是否继续投入 |
| 5 | 🔴 **B4 端侧时延**（RK3588 / Hi3519A INT8 端到端 ≤33.0 ms、外挂控制环 ≤5 ms）何时实测？ | 未测 ⇒ 业务门不完整 ⇒ 任何臂都不得当交付配置 |
| 6 | **Blind 覆盖缺口**：UAV123 上游 123 条、实际只有 **71 条**（52 条缺帧目录）⇒ 是否补齐？ | 泛化估计的覆盖度 |
| 7 | **检测器替换路线**（业务自训检测器 + 类别一致性锁 + Z0 门）何时开工？ | A6 已退役，路径 C 目前无合规替代 |
| 8 | 🔴 **判据有两套口径**（第八~十波 = `R4 < 3 且 AUC > 69.80`；第十一~十二波 = `AUC ≥ 70.10 且 退化 ≤ 5`，均跑前落盘）：是否统一回 `< 3 条` 硬门？ | 统一后历史波的「过门」判定要按同一口径复核（结论不因口径而变，但记录口径须一致） |

---

## 2. 🔴 关键真值速查（唯一来源，别处没有第二份）

| 项 | 值 | 出处 |
|:--|:--|:--|
| 上游 P0 | `third_party/TaCo-Tracker` = `TsingWei/TaCo-Tracker` @ `2c9aa91`（2026-11-26），**Apache-2.0** | `.gitmodules` / `git submodule status` |
| 上游 P1 | `third_party/LightFC` = `LiYunfengLYF/LightFC` @ `97dc340`（2024-01-12），**MIT** | 同上 |
| TaCo 默认几何 | `template_size=128 / search_size=256 / template_factor=2.0 / search_factor=4.0 / stride=16` | `third_party/TaCo-Tracker/config.py:26-52` |
| LightFC 默认倍率 | `TEST.SEARCH_FACTOR: 4.0` | `third_party/LightFC/experiments/lightfc/*.yaml:108/109` |
| 搜索窗裁剪落点 | TaCo `tracker.py:39 sample_target()` + `_prepare_search()`(L179)；LightFC `lib/test/tracker/lightfc.py:55` | 实读 |
| TaCo 量化现状 | RKNN 导出 **只做 FP16**：`rknn.build(do_quantization=False)` | `third_party/TaCo-Tracker/deploy/export_rknn.py:62` |
| 红外 / 双光现状 | **两个仓库都没有**红外/TIR 分支、STAM、Anti-UAV/LasHeR 代码（唯一 `rgbt` 命中 = `LightFC/lib/test/vot_utils/vot.py:37`） | 全仓 grep |
| 在线模板更新 | **两个仓库都没有**（TaCo 模板每视频算一次并缓存） | 全仓 grep + 实读 tracker |
| 权重入口 | TaCo：`third_party/TaCo-Tracker/weights/README.md`（Google Drive + SHA-256，`TaCo-T.pth` = `dfd15e66…83bc6`）；LightFC：`third_party/LightFC/README.md` | 实读 |
| 部署目标 | **RK3588（RKNN）** + **Hi3519A（NNIE，全部待验证）** | `docs/03` |
| 交付判据 | **尚未定义**（本工程还没有自己的业务判据；上游自带的是**数值对齐门**，见 §3） | — |
| 服务器 AVTrack 官方权重 | `/mnt/data/siping/datasets/manu/AVTrack/Model/<param>/AVTrack_ep0300.pth.tar`，**6 个变体**（deit_tiny / vit_tiny / eva02_tiny × 蒸馏与否）；sha256 见 `docs/06` §2.1 | 实测（2026-12-09） |
| 服务器 ORTrack 权重 | `/mnt/data/siping/code/ORTrack-2025SOTA/output/checkpoints-1/train/ortrack/{deit_tiny_patch16_224,deit_tiny_distilled_patch16_224}/ORTrack_ep0300.pth.tar`（**本地训练产物，非官方发布**；repo 无 git 元信息） | 实测（2026-12-09） |
| 服务器 Aba-ViTrack 权重 | `/mnt/data/siping/code/Aba-ViTrack-2023SOTA/checkpoints/ckpt.pth`（**纯 state_dict**，`strict=False`：missing 0 / unexpected 1；repo 内含多个 ONNX 与 `*_sim_check.onnx`，**疑为板端定制/裁剪版本**） | 实测（2026-12-09） |
| AVTrack-2024SOTA 服务器副本 | **不可用于跟踪**：`lib/test/tracker/avtrack.py` 被改成「导出 ONNX 后 `return`」，`preprocessor/state/output_window` 未初始化 ⇒ 跑必炸；要用就用**本地干净上游** `workspace/AVTrack`（git `a907c5f`）rsync 到 `/mnt/data/siping/gimbal_sot/code/AVTrack` | 实测（2026-12-09） |
| AVTrack / ORTrack 离线运行 | 上游 `build_*()` 把 `pretrained=True` 写死 ⇒ 离线机器上 eva02 骨干 `URLError`；`scripts/dtb70_track_repo.py` 内置 `build_model_with_cfg(pretrained=False)` 补丁（随后 ckpt `strict=True` 全量覆盖，语义等价） | 实测（2026-12-09） |
| DTB70 实测最好（**已更新**） | **ORTrack-deit_tiny**（AUC 67.21 / P@20px 85.21 / P_Norm 81.64 / 跟丢 14.83% / 跳出搜索窗 557 帧 / 8.34 ms/帧 GPU FP32）；AVTrack 最好 = `vit_tiny_distilled`（66.11）；TaCo 最好 = TaCo-B（65.89，16.79 ms/帧最慢） | 活章 **§9** / `docs/06` |

---

| **Dev / Blind 口径** | **Dev = DTB70**（70 序列 / GT 15 777，所有调参只在这里做）；**Blind = UAV123 子集**（**71 / 123 条**、58 262 帧、GT NaN 692 帧，NaN 从分母剔除）⇒ **Blind 只报泛化，不得用于选臂 / 调门限** | `docs/07` §9.2 / 活章 §12 |
| **A6 退役** | 通用 COCO `yolov8s` 检测器**不进交付**（非调参 66 序列低于 A3；`v13_rider` 零 `person` 候选）；替换须**业务自训检测器 + 类别一致性锁 + Z0 相似度门** | `docs/07` §9.3 / 活章 §12 |
| **越权写盘已回滚** | `skills/tracker-gatekeeper/*` md5 = git HEAD（`9cec698b…` / `07c72a43…`）；`install_project_skills.sh --check` **rc=0**；`~/.codex/skills/three-track-gatekeeper/SKILL.md` md5 `f9e30ff4…` **未触碰** | 2026-12-10 实测 |
| **第四波 Blind 双分数** | Blind 上 **A0 66.36 / A3 65.58 / A9 66.40**（AUC）⇒ **A3 的 Dev 增益（+2.59 pp）在 Blind 上不迁移（−0.78 pp）**；A3/A9 各 **7 条**退化 ⇒ **R4 FAIL** | `docs/11` / 活章 §12 |
| **第五波机理** | `gmc_exclude_target`（GMC 估计时**剔除上一帧目标框内角点**，新增 reject 码 `8`、diag 列 `gmc_excl`）；新臂 **A11 = A3 + 排除**、**A12 = A9 + 排除** | `docs/07` §10 / 活章 §13 |

| **第五波结论** | Dev 最优 = **W7**（A12 + `hold_in_thr=0.20` + `low_score_freeze_thr=0.30` + `gmc_exclude_margin=0.05`）：AUC **69.07** / 退化 **3 条**（Animal2 / Car6 / Surfing04）——**R4 要求 < 3 条，40 个臂无一达标 ⇒ 仍 FAIL**；业务门 B1–B3 无臂全过、**B4 板端未测** ⇒ **仍不得当交付配置** | `docs/13` / 活章 §13 |

| **第六波结论** | 第六波（Z1–Z12）**R4 仍 FAIL**：48 个臂**无一 < 3 条**（最优 3 条：W7 / Z2 / Z3 / Z4 / Z5 / Z8 / Z10 / Z11 / Z12）。🔴 **结构性冲突**：`Animal2` 只在「GMC 开 + 无 kalman/motion_gate/scale_guard」（A1/A2）时不出问题；`Surfing04` 只在「**GMC 关**」时不出问题（Z9/Z12 不退化）；`Car6`/`Animal3` 随门限组合轮换 ⇒ 现有组件集合下无法同时满足 | `docs/14` / 活章 §14 |

| **第七波结论** | **R4（< 3 条）在「视觉 GMC + 现有三道防线」下不可达**：`Surfing04` 必须关 GMC、`Animal2` 必须开 GMC 且不加 kalman/motion_gate/scale_guard（互斥）；逐帧判别器（分数 / 观测位移一致性）要么不触发、要么误伤 33/65 条非退化序列 ⇒ 需**新组件**（陀螺/IMU 前馈、硬件光流、学习式门控） | `docs/15` / 活章 §15 |
| **第八波结论** | 第八波（D1–D8：DS2 全 70 + 门限收紧三门 + 更新率门 0.60）**R4 仍 FAIL**：8 臂无一 < 3 条（最少 3 条：D2 / D8）；🔴 **DS2 子集 +2.09 pp 未迁移到全 70**（D1 69.27 < A3 69.80，退化集合换成 Animal2 / Horse1 / Motor1 / Surfing12 / Yacht2，唯一确定收益是时延 34.5 → 21.1 ms/帧）；收紧三门全部更差；Blind D1 64.84 < A3 65.58 ⇒ **累计 56 臂无一达标、仍不得当交付配置** | `docs/17` / 活章 §16 |
| **第九波 A 结论** | **GT-free 多臂逐帧择优（离线组合，10 条预注册规则）未达成成功判据**：过 R4 的只有 **C5a / C5b（各 2 条，工程首次 R4 PASS）**，但 AUC 69.09 / 69.02 **低于 A3 69.80**；AUC 最高 C4a 69.85（+0.05 pp 噪声内）但退化 4 条 FAIL；🔴 **中间量**：`norm_score` 在不同裁剪路径之间不可比（A3 明显更准的 11 条序列上 A0h 均值 0.600 ≈ A3 0.603，argmax 规则仍选 A0h 50.4% 帧）⇒ **分数择优失效**；未实装、仍不得当交付配置 | `docs/18` / `docs/19` / 活章 §17 |
| **第九波 B 结论** | **回退 + 几何一致 / 共识（离线组合，7 条预注册规则）未达成成功判据**：F3 = 69.72 / 9.99% / 退化 3（救回 Animal2、Yacht2，无新打崩）仍不 < 3；AUC 最高 M4 = 70.00（+0.20 pp）/ 退化 4；🔴 **F1 ≡ M1 ≡ A3**（几何连续对主臂粘滞，回退片段 0）；Blind（只报）F2 68.85(0) / F3 68.88(0) / M4b 69.04(1)；在线成本 k×（F 类 2×、M2 3×、M3/M4 7×）；未实装、仍不得当交付配置 | `docs/20` / `docs/21` / 活章 §18 |

## 3. 当前基线与固定版本

| 项 | 值 |
|:--|:--|
| 底座 pin | `TaCo-Tracker@2c9aa91` / `LightFC@97dc340`（父仓库记录在 gitlink，**升级必须显式 commit**） |
| 模型 / 参数基线 | **尚无**（未训练、未导出、未上板；不要凭空写「基线 F1」之类数字） |
| 上游自带**数值对齐门**（可直接当我们的回归判据） | 搜索图：有限值 + **相对 L2 ≤ 0.02** + **最大绝对误差 ≤ max(0.005, 0.05 × 参考最大绝对值)** + **预测峰值格不变** + **解码框 IoU ≥ 0.98**；模板算子缓存：有限值 + **相对 L2 ≤ 0.02**；RKNN 搜索图 **零 CPU fallback 算子**；计时口径 = 5 轮 ×（5 warmup + 1000 次）取**轮均值中位数**，**搜索图延迟不含裁剪预处理与 host 端框解码**，模板图单独量（`third_party/TaCo-Tracker/README.md` §7） |
| 🔴 口径提醒 | 上游 README 的 **183.6 FPS 是 RV1126B**，**不是 RK3588**；任何时延/FPS 必须标注**哪块板**（见 `rules.md` §二·1b） |

---

## 4. 环境速查（与 yolo 工程同环境；**完整版在 `rules.md` §二**）

| 项 | 值 |
|:--|:--|
| 本地工程（唯一可写编辑区） | `/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/gimbal-sot/` |
| 训练/推理服务器 | `ssh -p 32222 huangzhe@192.168.99.40`（**22 端口关闭**）；conda env `uav`（`source /home/huangzhe/anaconda3/etc/profile.d/conda.sh && conda activate uav`） |
| 服务器项目目录 | yolo 用 `/tmp/pycharm_project_a7d966e6`（真实目录）；**本工程 = `/mnt/data/siping/gimbal_sot/{video,frames,weights,code,out}`**（2026-12-08 新建） |
| 服务器数据集根 | `/mnt/data/siping/datasets`（本机只读镜像 `/home/manu/mnt/datasets`） |
| 本机产物区（仓库外） | `/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot/` |
| RK3588 板卡（**两块并存**） | `192.168.0.64` = **EVM3588**（Ubuntu 20.04.6 / librknnrt 2.3.0 / 原实验板）；`192.168.0.211` = **Orange Pi CM5**（Debian 12 / librknnrt 2.2.0）。**口令见 yolo `manu/memory/rules.md` §1b（本仓库不复制明文口令）** |
| 板卡 ↔ host 数据交换 | 板卡挂 host：`mount -t nfs 192.168.0.115:/run/media/manu/SSD960-LOCAL/nfs /mnt/manu -o nolock,soft,timeo=5,retrans=2`（host IP `192.168.0.115`） |
| 交叉编译 | `/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/rk3588/rk3588_cross_toolchain/gcc-buildroot-9.3.0-2020.03-x86_64_aarch64-rockchip-linux-gnu`，前缀 **`aarch64-rockchip-linux-gnu-`**（唯一带 sysroot，glibc 2.29） |
| Hi3519A | **本工作区暂无硬件与工具链**（待补） |
| host 资源 | 用户办公同机（12 核 / 14 GB 级）⇒ **开子代理前必量 `uptime; free -m`**（`rules.md` §八） |

---

## 5. 最新结论（2026-12-15）

1. **选型收口**：`TaCo-Tracker`（P0，RK3588）+ `LightFC`（P1，Hi3519A/低算力），理由与代码级证据见 `docs/01`。
2. **参考文档有 4 条说法与仓库现状不符**（红外分支 / STAM / 双模板隔离 / INT8 零掉点），已逐条核实并写入 `docs/01` §3 与本档 §2。
3. **部署起点**：RK3588 走上游现成链路 `deploy/export_onnx.py` → `deploy/export_rknn.py --target rk3588` → 板上 `deploy/rv1126b_demo_video.py` / `benchmark/rv1126b_benchmark.py`（脚本名里的 `rv1126b` 只是命名，绑定是通用 ctypes 封装）。
4. **改造起点**：先做**不改模型**的两项（GMC/陀螺前馈、迟滞重检测），确认「抖动是不是主因」后再投需要重训的项（倍率放大 + 混训）。
5. **记忆库 / skill 体系**照搬 yolo 的配置方式建立（见 §7、§8 与活章 §3）。
6. **首次跟踪 + 渲染跑通**（活章 **§4**）：在 yolo IQA 判定为「好」的可见光片 `VIDEO00022_19700101_011719VIS` 的子片段（285 帧 / 9.5 s）上，用 `TaCo-T.pth`（SHA-256 `dfd15e66…83bc6`）跟踪一辆白红大巴，CPU FP32 4 线程 **27.91 ms/帧（35.8 FPS）**，框全程贴住目标。**无 GT ⇒ 只有目视 + score，不是指标**；未导出、未上板、未提交。
7. **多视频 × 多目标 SOT 批量测试**（活章 **§5**）：8 条**单目标** run（不是 MOT）全部 `Tracked 180/180`；**3 条全程贴住**（`v11_hatch` / `v15_blackcar` / `v17_bus`）、**1 条中途误锁后重锁**（`v13_whitecar`）、**4 条换目标或跟丢**（`v11_suv` / `v13_rider` / `v15_rider` / `v09_ir_car`）。失效集中在**快速变焦/摇镜**、**小目标**、**目标出画**、**同类干扰物**——与 `docs/02` 的 GMC/陀螺前馈、倍率+滞回重检测两项外挂一一对应。**无 GT ⇒ 目视 + 轨迹连续性，不是指标**；未导出、未上板、未提交。
8. **VIDEO00011 整段渲染**（活章 **§6**）：源视频 **1505 帧 / 50.2 s**，沿用 `v11_hatch` 目标（init `865,495,155,78`）跑完整段 ⇒ `Tracked 1505/1505`、**26.42 ms/帧（37.8 FPS）**、txt 1505 行 × 4 字段；**#0~#~425 贴住白色两厢车，#426 起丢失**（#450 框落在空斑马线、#480 起锁到深色车、#800~#1199 框膨胀到近全画面）。`v11_hatch_TaCoT_h264.mp4` 现在就是**整段版**；180 帧窗口版改名保留为 `v11_hatch_n0_180_*`。无 GT ⇒ 目视 + 轨迹，不是指标；未提交。
9. **DTB70 多算法精度验证（12 模型）**（活章 **§9**）：同一份 DTB70、同一判据（`scripts/dtb70_eval_spec.md`，跑前落盘）、序列等权平均 ⇒ **ORTrack-deit_tiny 最好**（AUC **67.21** / P@20px **85.21** / P_Norm **81.64** / 跟丢 **14.83%** / 跳出搜索窗 **557** 帧 / **8.34 ms/帧**）；AVTrack 最好 = `vit_tiny_distilled`（66.11）；TaCo 最好 = TaCo-B（65.89，**16.79 ms/帧最慢**）；**最快 = AVTrack 蒸馏三档 5.51~6.07 ms/帧**（精度≈TaCo-B，速度≈3×）。12 模型全部：70/70 序列、GT 15 777 = 预测 15 777、上游 `metrics.py` 独立复算一致、md5 双侧一致、各 70 mp4 + 70 张 12 宫格 jpg。**最差 = Aba-ViTrack（AUC 54.29 / 跟丢 28.94% / 17.98 ms/帧最慢）**，已与该 repo 自带 `demo.py` 逐帧对账一致 ⇒ 低分是权重本身的表现，不是 runner 缺陷。
10. **§8 的「最好 = TaCo-B」结论被更新**：TaCo-B **不再是** DTB70 上最好的模型；**但端侧部署结论不能照搬** —— AVTrack / ORTrack 的导出与板端验证本轮未做，换底座属于 `docs/01` 选型变更，需单独评估。
11. **失效瓶颈确认在搜索域**：`Gull2` 是唯一「12 个模型 AUC 全 < 25%」的序列（11.53~17.12%，平均跳出搜索窗 94.2 帧）；跳出搜索窗帧与低 AUC 在多数序列上同向（`RcCar4` 平均 170.1 帧 / mean AUC 44.92），**但不是唯一因素**（Aba-ViTrack 跳出窗帧最少 351 却 AUC 最低）⇒ 继续支撑 `docs/02` 第 1、2 项外挂（GMC/陀螺前馈、搜索倍率 + 迟滞重检测）。模型敏感序列（spread > 40 点）：`RcCar6` 67.46 / `Car2` 52.19 / `StreetBasketball3` 48.98 / `BMX4` 46.48 / `RcCar4` 46.11。
12. **本轮新增脚本与报告（本地，未入库）**：`scripts/dtb70_track_repo.py`（AVTrack / ORTrack / Aba-ViTrack 通用 runner，`--tracker aba` 走独立 repo 分支）、`scripts/run_dtb70_repo_eval.sh`、`scripts/run_dtb70_multi.sh`、`scripts/dtb70_models.tsv`、`scripts/dtb70_crosscheck.sh`、`scripts/dtb70_report_tables.py`；报告 `docs/06-DTB70-多算法精度报告.md`；服务器 conda env 用 **`track`**（python 3.9.21 / torch 2.5.1 / cuda 12.1）。
13. **吊舱 harness（外围控制环）实测**（活章 **§10** / `docs/08`）：判据 `docs/07` 跑前落盘；底座 `ORTrack-deit_tiny`，**不改 `third_party/`**；四道防线落 `src/gimbal_harness.py`。
    - 全量 DTB70（70 序列 / GT 15777 帧，序列等权）：A0 AUC 67.21；A0h AUC 67.21；A1 AUC 67.11；A2 AUC 67.35；A3 AUC 69.80；A4 AUC 69.41；A5 AUC 69.80。
    - **A0 与历史 ORTrack 口径逐位一致**（AUC 67.21 / P 85.21 / P_Norm 81.64）；A0h（自建裁剪/解码、防线全关）与 A0 逐帧一致 ⇒ R1 PASS。
    - **GMC 单项（A1）略差于 baseline**（AUC 67.11）；**状态机单独（A2）≈ baseline**（AUC 67.35）；**A3 = GMC + 状态机 + 卡尔曼门控 + 尺度守卫** 最好（AUC 69.80 / 跟丢 9.65%）；A4（+变焦动态倍率 5.5）AUC 69.41；A5（no-output）覆盖率 96.57%（AUC 与 A3 同为口径使然，见 §10）。
    - **一级红线 FAIL**（R3 判据取数 + R4 不退化）⇒ **本轮任何臂都不得当交付配置**；三级不做（业务门未定义）。
    - 5 条吊舱片段**无 GT** ⇒ 只有 proxy + OSD 前后对比；门限只做**受限单变量扫描**（未做全网格）。
    - 产物：服务器 `out/harness/`；本地回灌 `/tmp/gimbal-sot-harness/`（沙箱对 `workspace/cache/gimbal-sot/` 只读 ⇒ 降级）；报告 `docs/08`。
14. **harness 第三波（活章 §11 / `docs/09` / `docs/10`）**：
    - **R3 记账 bug 已修**（diag 增 `state_used` = 裁图时实际状态；judge R3 改用它）⇒ **R3 PASS**；**R4 仍 FAIL**（A3 5 条 / A6 5 条 / A2 6 条 / A1 4 条 / A4 7 条退化 >5 pp，容差 <3 条未标定）⇒ **仍不得当交付配置**；帕累托 {A2, A3, A6}；三级不做（业务门未定义）。
    - **新臂 A6 = A3 + 路径 C 检测器重捕获**（`yolov8s` COCO，只推理）：AUC **70.16** / P **90.59** / P_Norm **85.54** / 跟丢 **9.34%** / 重捕命中率 **75.86%**（A3 66.67%）/ 假重检 **24.14%**（A3 33.33%）/ **37.91 ms/帧**（A3 34.45）。
    - 🔴 **A6 的全量增益主要来自 `Gull2`（15.21 → 51.94），而 `Gull2` 是调参集序列**；非调参 66 序列上 **A6 70.13 < A3 70.30**。
    - **runner bug（关键）**：`_diag.csv` 的 fieldnames 取自第 0 帧 dict ⇒ wrapper 新增列后**每条序列都 FAIL**；改全帧键并集后冒烟 A0 vs A0h 逐帧 IoU 1.000000 / 中心差 0.0000 px ⇒ **R1 仍成立**；A3 新旧指标**逐位一致** ⇒ 记账修正不改跟踪行为。
    - 5 条片段：`v09_ir_car` 框面积 327.64×→1.38×、位移 p95 89.20→5.53 px；`v13_rider` **A3/A6 均 159/180 帧 REDETECT 且 0 重捕**（检测器候选只有 car/motorcycle，**无 person** ⇒ 域不匹配，未救回）；`v11_suv` A6 框面积 3.05× 但 0 重捕（A3 3 次）。
    - **事故**：第三波 ultra fork 4 分钟烧 2.7 M token 后无最终消息退出；两个 Flash `spawn_agent` 跑偏 ⇒ 本轮由主会话自干；上一轮越权写盘（`skills/tracker-gatekeeper/*`）**已于 2026-12-10 回滚并复核**（md5 = git HEAD、`install_project_skills.sh --check` rc=0、three-track 未触碰）。

---

15. **第四波（活章 §12 / `docs/11` / `docs/12`）**：决策 1–4 全部落地；Dev **12 臂** + **Blind 4 臂**双分数；**R4 仍 FAIL**（Dev 最少 4 条、Blind A3/A9 各 7 条）；**Blind 上 A3 65.58 < A0 66.36 ⇒ Dev 增益不迁移**；Z0 门在 `0.50` 是 **no-op**；160×90 光流更差；**B3 无臂通过、B4 未测 ⇒ 仍不得当交付配置**。
16. **第五波（活章 §13 / `docs/07` §10）**：GMC **目标框排除**机理（合成数据自检：不排除 `(5.61,-2.25)` → 排除后 `(6.00,-3.06)`，内点率 0.321 → 0.947）；新臂 **A11 / A12** + 单变量扫描 **S1 / S2 / S4 / S5** 在 **Dev** 上跑（**Blind 不参与选臂**）。

17. **第五波（活章 §13 / `docs/13` / `docs/07` §10–§11）**：GMC **目标框排除**（A11/A12）+ 单变量扫描（S/V 系列）+ **留一法消融**（X 系列）+ 组合候选（W 系列）；Dev 最优 = **W7**（A12 + `hold_in_thr=0.20` + `low_score_freeze_thr=0.30` + `gmc_exclude_margin=0.05`）：AUC **69.07** / 退化 **3 条**（Animal2 / Car6 / Surfing04）——**R4 要求 < 3 条，40 个臂无一达标 ⇒ 仍 FAIL**；业务门 B1–B3 无臂全过、**B4 板端未测** ⇒ **仍不得当交付配置**

18. **第六波（活章 §14 / `docs/14` / `docs/07` §12）**：新增三个机理（尺度冻结上限 `scale_freeze_max_frames`、非 TRACK 尺寸松弛 `nontrack_size_relax`、GMC 仅在跟踪不健康时启用 `gmc_only_when_low_score`）+ GMC 净收益复核（Z9–Z12）；第六波（Z1–Z12）**R4 仍 FAIL**：48 个臂**无一 < 3 条**（最优 3 条：W7 / Z2 / Z3 / Z4 / Z5 / Z8 / Z10 / Z11 / Z12）。🔴 **结构性冲突**：`Animal2` 只在「GMC 开 + 无 kalman/motion_gate/scale_guard」（A1/A2）时不出问题；`Surfing04` 只在「**GMC 关**」时不出问题（Z9/Z12 不退化）；`Car6`/`Animal3` 随门限组合轮换 ⇒ 现有组件集合下无法同时满足

19. **第七波诊断（活章 §15 / `docs/15`）**：用逐帧 CE 时间线 + GMC/GT 位移对照 + 判别器可行性分析证明 **R4 不可达是结构性互斥**（`Surfing04` 要 GMC 关、`Animal2` 要 GMC 开且不加三件套），不是门限没扫到位；**R4 容差未放宽**，需新组件。

20. **第八波（活章 §16 / `docs/16` 规格 / `docs/17` 结果）**：DS2（`gmc_downscale=2`）全 70 序列 + GMC 门限收紧方向（D5–D7）+ 更新率门 0.60（D8）共 8 臂；**成功判据未达成**（R4 < 3 且 AUC > 69.80 ⇒ 无；「退化少于 A3 且 AUC ≥ A3」⇒ 无）；DS2 子集收益未迁移（D1 69.27 / 跟丢 10.27% / 退化 5 条 / 21.1 ms 每帧）；R4 累计 56 臂无一达标；**第九波未开**（当时口径：现有开关组合已覆盖且互斥，需新组件）⇒ 第九波 A 见下条 21。
21. **第九波 A（活章 §17 / `docs/18` 规格 / `docs/19` 结果）**：**GT-free 多臂逐帧择优离线研究**（纯 CPU，不跑推理；规则 / 阈值 / 命名跑前预注册）。Dev 全 70：合成臂 **C1 / C2 / C2b / C3**（argmax `norm_score`）AUC 68.76~68.91、退化 3~4 条；**C4a–c**（A3 不健康回退 A0h，θ=0.35/0.45/0.55）AUC 69.85 / 69.43 / 68.84、退化 4 / 3 / 3；**C5a / C5b**（argmax + 框间 IoU≥0.1 几何一致性）AUC 69.09 / 69.02、**退化 2 条（工程首次 R4 PASS）**；**C6**（状态感知回退 N=3）69.75 / 4 条。🔴 **成功判据未达成**（R4 < 3 且 AUC > A3 69.80 ⇒ 无）；**A9 ≡ A7**；帕累托 {A3, C4a}；R1/R2/R3/R5 PASS、R4 FAIL。**否定性结论的中间量**：`norm_score` 跨裁剪路径不可比（G+ 组 A0h 0.600 ≈ A3 0.603，C1/C5a 仍选 A0h 50.4% / 50.7% 帧）⇒ 分数择优失效；Blind（只报泛化）回退类 C4a/C4b/C4c/C6 = 68.42~68.87、退化 **0 条**、比 A0 高 2.05~2.50 pp，但 **Dev 无增益**。**阶段 2 未触发（未实装）**；仍不得当交付配置。
22. **第九波 B（活章 §18 / `docs/20` 规格 / `docs/21` 结果）**：**回退 + 几何一致 / 共识 组合规则离线研究**（纯 CPU；7 条规则跑前预注册；🔴 规则是在看过第九波 A 的 Dev 结果后设计的 = Dev 自适应搜索）。Dev 全 70：F1 / F2 / F3 = 69.80 / 69.85 / 69.72，退化 5 / 4 / 3；M1 69.80（5）；M2 69.87（4）；M3 69.76（4）；**M4 70.00（4，AUC 最高）**。🔴 **成功判据未达成**（R4 < 3 且 AUC > 69.80 ⇒ 无）；帕累托 {A3, C4a, F1, F2, M1, M2, M4}；R1/R2/R3/R5 PASS、R4 FAIL。**中间量**：F1 ≡ M1 ≡ A3（几何连续对主臂粘滞）；F3 42 个回退片段 p50 15 帧；medoid 类切换 3327~6311 次且新打崩 Horse1。Blind（只报）F2 68.85(0) / F3 68.88(0) / M4b 69.04(1)，Dev 无增益。**阶段 2 未触发（未实装）**；在线成本 k×；仍不得当交付配置。
23. **第十波（活章 §19 / `docs/22`·`docs/23` 规格 / `docs/24`·`docs/25` 结果）**：两条新组件线**均否定** —— ① 序列级健康度回退（离线 K1–K5）：只有 `frozen_rate` 有区分度但命中 1–2/5、误切 2–11 条，`gmc_rej_rate` 全 70 恒为 0，最好 K5 = 68.58 / 退化 3（Blind 68.12(2) ⇒ Dev/Blind 背离）；② 两段式 GMC（真臂 G1 = G2 = **69.35 / 跟丢 10.69% / 退化 6**，救回 Animal3 / Kiting、新打崩 Horse1 / Horse2 / Surfing06）；第二段残差 p50–p95 仅 **0.48–3.06 px** ⇒ **「DS2 失败 = 低分辨率估不准」被否定**；回归 A3cur vs A3new **70/70 md5 一致**；仍不得当交付配置。
24. **第十一波（活章 §20 / `docs/26` 规格 / `docs/27` 结果）**：跟踪器级 TTA（响应图级融合，不训练 / 不换权重）；判据（跑前落盘）= **AUC ≥ 70.10 且 R4 退化 ≤ 5**。**T1（dual_static）70.14 ✅ 但退化 6 ❌**；T2 69.88 / 6；T3 54.01 / 59；T4 57.50 / 58；A0t = A0 + 0.67 pp（67.88，跟丢 14.83% → 15.58%）。**机理**：翻转路与原路**恒定错位 1 格**（x 平移 +1 时 r = 0.99）⇒ 融合双峰、两路分数负相关 −0.668、44.6% 帧峰被砍 ⇒ 状态机误判低置信 → REDETECT 风暴；双模板两路高度一致，**失效只在 3.7% 的分歧帧**。回归 A3new11 vs A3 **70/70 md5 一致**。
25. **第十二波（活章 §21 / `docs/28` 规格 / `docs/29` 结果）**：翻转对齐修复 + 一致性门控融合。T5（IoU ≥ 0.5 门控）69.76 / 6；**T3f（翻回后 x roll +1）68.22 / 6（T3 54.01 → +14.21 pp）**；T4f 69.08 / 7；**无臂达标**。**机理**：门控放行 97.9%（IoU p50 0.949）而分歧帧 446 帧里仍有 324 帧被融合 ⇒ **「框一致」≠「分数一致」**；对齐只消除双峰（两路分数相关 −0.668 → **+0.951**，自检 18/18），不消除两路分数口径差。**Blind（只报）**：T1 65.57（A3 65.58，−0.01 pp）/ A0t 66.07（A0 66.36，退化 0 → 4）⇒ **Dev 增益不迁移**；回归 A3new12 vs A3 **70/70 md5 一致**。
26. **阶段总结（活章 §22 / `docs/30`，2026-12-15）**：第八~十二波累计 **66 个真臂 + 22 条离线规则无一过门** ⇒ 仍不得当交付配置；三条路（视觉 GMC 门限层 / 现有 GT-free 诊断量 / 跟踪器级 TTA）到头；**判据有两套口径**（第八~十波 `R4 < 3 且 AUC > 69.80` vs 第十一~十二波 `AUC ≥ 70.10 且 退化 ≤ 5`，均跑前落盘）⇒ 结论不因口径而变，**是否统一待用户确认**；**待用户决定方向**：① 高置信帧旁路运动门 / 尺度守卫 ② 授权训练类 ③ 授权换底座 ④ R4 改业务口径 ⑤ 硬件类（陀螺 / IMU、硬件光流；DTB70 无传感器数据）。🔴 **仓库**：remote `ortegahz` 的 URL **内嵌 GitHub PAT** ⇒ 建议改 credential helper / 轮换 token（**未 push**，token 未入库）。
## 6. 章节导航表（§编号 → 归档位置）

> 历史正文在 `memory/archive/`。**本表是唯一检索入口**；引用一律写「§编号」或 `archive/<卷>:<卷内行号>`，
> **不要写 `memory.md` 的裸全局行号**（新增章节会让它整体平移）。

<!-- ===== NAV AUTO-GENERATED START ===== -->

### 6.1 主档正文分卷索引（`memory/archive/`）

| 卷 | §区间 | 日期区间 | 归档文件 | 正文行数 | 章节数 |
|:--|:--|:--|:--|--:|--:|
| 01 | 1-2 | 20261208 ~ 20261208 | `archive/01_主档正文_§1-2_20261208-20261208.md` | 48 | 2 |
| 02 | 3-4 | 20261208 ~ 20261208 | `archive/02_主档正文_§3-4_20261208-20261208.md` | 134 | 2 |
| 03 | 5-5 | 20261208 ~ 20261208 | `archive/03_主档正文_§5-5_20261208-20261208.md` | 65 | 1 |

### 6.2 主档正文全量章节索引（§编号 → 文件 + 行号）

| § | 标题（简） | 文件 | 起始行 |
|:--|:--|:--|--:|
| §1 | 工程建立：gimbal-sot 仓库 + 两个上游底座 submodule + 文档骨架 | `archive/01_主档正文_§1-2_20261208-20261208.md` | 6 |
| §2 | 代码级核实：参考文档 4 条说法与两个仓库现状不符 | `archive/01_主档正文_§1-2_20261208-20261208.md` | 37 |
| §3 | 记忆库与 skill 体系建立（照搬 yolo 工程配置方式） | `archive/02_主档正文_§3-4_20261208-20261208.md` | 6 |
| §4 | 用 TaCo-T 在「IQA 判定为好」的可见光视频上跑通跟踪 + 渲染 OSD | `archive/02_主档正文_§3-4_20261208-20261208.md` | 45 |
| §5 | 多视频 × 多目标 SOT 批量测试与渲染（8 条 run，每条只跟一个目标） | `archive/03_主档正文_§5-5_20261208-20261208.md` | 6 |
| §6 | VIDEO00011 **整段**（1505 帧）跟踪 + 渲染：`v11_hatch` 目标 | `memory.md` | 310 |
| §7 | DTB70 精度验证（TaCo-T，70 序列全量）+ 逐序列 OSD 渲染 | `memory.md` | 360 |
| §8 | TaCo-S / TaCo-B 变体对照（DTB70 同源 A/B） | `memory.md` | 441 |
| §9 | DTB70 多算法精度验证（11 模型）+ 全量 OSD 渲染 | `memory.md` | 492 |
| §10 | 吊舱 harness（外围控制环）实测：四道防线 + 7 臂全量 DTB70 + 5 条吊舱片段重渲染 | `memory.md` | 585 |
| §11 | harness 第三波：R3 记账修正 + 路径 C 检测器重捕获（A6）+ 片段重渲染 | `memory.md` | 723 |
| §12 | 第四波：机理修复（GMC 置信门控 / 重捕 Z0 校验）+ 业务门 + Dev/Blind 双分数 | `memory.md` | 776 |
| §13 | 第五波：GMC 目标框排除（A11/A12）+ 单变量门限扫描 | `memory.md` | 940 |
| §14 | 第六波：尺度冻结上限 / 非 TRACK 尺寸松弛 / GMC 仅在跟踪不健康时启用 | `memory.md` | 1170 |
| §15 | 第七波诊断：R4 在「视觉 GMC + 现有三道防线」下**不可达**（结构性互斥） | `memory.md` | 1388 |
| §16 | 第八波：DS2（`gmc_downscale=2`）全 70 序列验证 + GMC 门限收紧方向 | `memory.md` | 1420 |
| §17 | 第九波 A：GT-free 组合规则离线研究 | `memory.md` | 1496 |
| §18 | 第九波 B：回退 + 几何一致 / 共识 组合规则（离线） | `memory.md` | 1551 |
| §19 | 第十波：序列级健康度回退 + 两段式 GMC | `memory.md` | 1606 |
| §20 | 第十一波：跟踪器级 TTA（多模板 / 翻转响应融合） | `memory.md` | 1671 |
| §21 | 第十二波：翻转对齐修复 + 一致性门控融合 + T1/A0t 泛化 | `memory.md` | 1721 |
| §22 | 阶段总结：第八~十二波结论与当前状态 | `memory.md` | 1778 |

<!-- ===== NAV AUTO-GENERATED END ===== -->

---

## 7. 专题档清单（`memory/*.md`，按主题深挖用）

| 文件 | 主题 |
|:--|:--|
| `memory/rules.md` | 🔴 **核心执行铁律与服务器/板卡环境规范**（动手前必读） |
| `memory/memory_compact.md` | 5 分钟上手卡 |
| `memory/README.md` | 记忆库入口说明（有什么 / 写哪 / 怎么找 / 怎么验） |
| （暂无专题档） | 单一主题深挖时新建 `memory/<主题>.md` 并在此登记 |

---

## 8. SOP 工具清单（**「怎么做」看这里或 `skills/`**）

### 8.1 Skill 层（`skills/`，4 个工程专属）

| Skill | 能力 | 典型触发语 |
|:--|:--|:--|
| `edge-deploy-operator` | 端侧导出与板上验证（ONNX→RKNN/NNIE、数值对齐门、串行一跑一验） | "导出到 RK3588"、"上板跑一下"、"数值对齐过没过"、"转 rknn" |
| `gimbal-adapter-builder` | 吊舱 4 项外挂的落地 SOP（GMC/陀螺前馈、倍率+重检测、动态模板门控、混训增强） | "加 GMC"、"陀螺前馈怎么接"、"搜索倍率调到 5"、"动态模板门控" |
| `tracker-gatekeeper` | 跟踪评测与门禁（数值对齐门 + 逐帧判据 + 受控 A/B，禁加权求和） | "这个改动能不能上"、"A/B 判一下"、"跟丢率怎么算"、"出门禁报告" |
| `tracking-data-curator` | 数据接入与增强（RGB+IR 1:1、极性/模糊/偏移增强、划分防泄漏、GT 分母对账） | "接 Anti-UAV 数据"、"红外怎么混训"、"GT 分母多少"、"划分别泄漏" |

索引与路由：`skills/REGISTRY.md`；部署：`bash skills/install_project_skills.sh [--check]`；
校验：`python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/<name>`。

### 8.2 记忆库工具（`memory/tools/`）

| 工具 | 作用 | 命令 |
|:--|:--|:--|
| `check_memory.py` | **零丢失 + 结构自洽校验**（G1~G7 七道闸门） | `python3 memory/tools/check_memory.py [--json]` |
| `roll_memory.py` | 滚动归档（活区 > 1500 行才动，幂等）/ `--rebuild-manifest` 重锚 / `--check` | `python3 memory/tools/roll_memory.py [--dry\|--rebuild-manifest\|--check]` |
| `_memlib.py` | 两个工具的公共解析库（分区 / 章节 / NAV / manifest） | 被 import，不直接跑 |

### 8.3 上游现成工具（在 `third_party/` 里，**只读调用**）

| 工具 | 作用 |
|:--|:--|
| `TaCo-Tracker/deploy/export_onnx.py` | PyTorch → `template.onnx` + `search.onnx`，自带 ORT FP32 vs PyTorch FP32 校验 |
| `TaCo-Tracker/deploy/export_rknn.py` | ONNX → RKNN（FP16，`--target` 可切 `rk3588`），`--verify-sim` 仿真数值校验 |
| `TaCo-Tracker/deploy/{rv1126b,pi5}_demo_video.py` | 板上零 PyTorch 推理 demo（ctypes 直连 `librknnrt.so` / ncnn） |
| `TaCo-Tracker/benchmark/{rv1126b,pi5}_benchmark.py` + `rknn_runtime.py` | 板上延迟 + 数值校验基准 |
| `TaCo-Tracker/scripts/check_env.py` | 上游环境自检 |
| `LightFC/tracking/{test,train,speed,profile_model}.py` | 上游训练 / 评测 / 测速（**无导出脚本**） |

---

## 9. 文档索引（`docs/`）

| 文档 | 内容 |
|:--|:--|
| `docs/00-参考文档-吊舱SOT选型.md` | 用户提供的选型参考原文（5 个候选 + 4 项必改外挂），**原样留存** |
| `docs/01-选型结论与依据.md` | 选 TaCo + LightFC 的依据；与参考文档不一致处的代码级核实；两仓库实测文件清单 |
| `docs/02-吊舱改造清单.md` | 4 项外挂 → 具体落点（文件/函数/行号）+ 判据 + 实施顺序 |
| `docs/03-端侧部署路线.md` | RK3588 / Hi3519A 部署步骤、上游数值验收门、待验证清单 |
| `docs/04-搜索域标准-红外SOT丢失后重找.md` | 红外 SOT「搜索域」标准：目标丢了以后怎么找回来（窗口多大、怎么扩、何时触发重检测）；**已入库**（2026-12-15 提交） |
| `docs/05-搜索域固定-模板更新对照实验.md` | 「搜索区域固定」对照实验组 · 模板更新机制**判据规格**（2026-12-09 起草，判据唯一真值）；**已入库**（2026-12-15 提交） |
| `docs/06-DTB70-多算法精度报告.md` | **DTB70 11 模型精度验证详细报告**（总表 / 逐序列 AUC / 最好最差 5 / 复算对账 / 产物 / 复现命令 / 局限）；**已入库**（2026-12-15 提交） |
| `docs/07-吊舱harness规格与判据.md` | **harness 判据唯一真值**（臂 A0/A0h/A1/A2/A3/A4/A5、门限表、指标口径、R1–R5 红线 + 帕累托、反向判据、局限）；**跑前落盘，产物出来后未回改**；**已入库**（2026-12-15 提交） |
| `docs/08-吊舱harness实测报告.md` | harness 第二波实测报告（由 `scripts/harness_report.py` 从回灌产物**现场生成**，勿手改）；**已入库**（2026-12-15 提交） |
| `docs/09-A3退化序列机理表.md` | A3 五条退化序列 + 4 条调参序列的机理中间量表（由 `scripts/harness_degraded_mechanism.py` **现场生成**）；**只诊断、不改门限**；**已入库**（2026-12-15 提交） |
| `docs/10-第三波-检测器重捕获与R3记账修正.md` | 第三波报告（由 `scripts/harness_wave3_report.py` **现场生成**）：8 臂全量指标 / 66 序列口径 / judge_wave3 判定 / A6 vs A3 / 5 条片段对照 / 局限；**已入库**（2026-12-15 提交） |
| `docs/11-第四波-机理修复与业务门与Blind.md` | 第四波报告（由 `scripts/harness_wave4_report.py` **现场生成**）：Dev 12 臂 + Blind 4 臂双分数 / `judge_wave4` + `judge_blind` / 业务门 / 机理诊断 / **数据驱动结论**；**已入库**（2026-12-15 提交） |
| `docs/12-门限标定诊断.md` | 门限标定诊断（由 `scripts/harness_gate_calib.py` **现场生成**）：GMC 内点率 / 覆盖度 / 残差与 `z0_sim` 的**全量分布** + 候选门限命中率；**只诊断、不改门限**；**已入库**（2026-12-15 提交） |
| `docs/13-第五波-GMC目标框排除与门限扫描.md` | 第五波报告（由 `scripts/harness_wave5_report.py` **现场生成**）：A11/A12 + S/V/X/W 全量指标 / `judge_wave5g` / 单变量与组合对照 / 业务门 / 数据驱动结论；**已入库**（2026-12-15 提交） |
| `docs/14-第六波-尺度冻结与GMC启用策略.md` | 第六波报告（由 `scripts/harness_wave5_report.py` **现场生成**）：Z1–Z12 全量指标 / `judge_wave6c` / 单变量与组合对照 / 业务门 / 数据驱动结论；**已入库**（2026-12-15 提交） |
| `docs/15-R4不可达诊断.md` | **R4 不可达诊断**（由 `scripts/r4_diag_report.py` **现场生成**）：逐序列 CE 时间线 / GMC vs GT 位移 / 逐帧判别器可行性 / 结论；**只诊断、不改门限**；**已入库**（2026-12-15 提交） |
| `docs/16-第八波-DS2全量验证与GMC门限扫描.md` | 第八波**跑前规格**（D1–D8 定义 / 门限 / 判据 / 成功判据）；**跑后未回改**；**已入库**（2026-12-15 提交） |
| `docs/17-第八波-DTB70全量结果.md` | 第八波结果（由 `scripts/harness_wave8_report.py` **现场生成**）：D1–D8 全量指标 / `judge_wave8` / 业务门 / DS2 子集 vs 全 70 对照；**已入库**（2026-12-15 提交） |
| `docs/18-第九波-离线组合研究.md` | 第九波 A **跑前规格**（10 条 GT-free 组合规则 / 预注册阈值 θ=0.35·0.45·0.55 / 合成臂命名 C1–C6 / 判据与成功判据 / 产物路径）；**跑后未回改**；**已入库**（2026-12-15 提交） |
| `docs/19-第九波-离线组合结果.md` | 第九波 A 结果（由 `scripts/wave9/harness_wave9_report.py` **现场生成**，勿手改）：合成臂全量指标 / R4 退化明细 / 逐序列对账 / 选中来源占比·切换次数·分数差分布 / Blind 离线泛化 / 复现命令；**已入库**（2026-12-15 提交） |
| `docs/20-第九波B-组合规则二.md` | 第九波 B **跑前规格**（7 条回退 / 几何一致 / 共识规则 / 写死阈值 / 合成臂命名 F1–F3·M1–M4 / 判据与成功判据 / Dev 自适应声明 / 成本说明）；**跑后未回改**；**已入库**（2026-12-15 提交） |
| `docs/21-第九波B-离线组合结果.md` | 第九波 B 结果（由 `scripts/wave9/harness_wave9b_report.py` **现场生成**，勿手改）：合成臂全量指标 / R4 退化明细 / 回退片段与切换次数 / 逐序列对账（vs A3 / C4a / C5a）/ Blind 离线泛化 / 在线成本 / 复现命令；**已入库**（2026-12-15 提交） |
| `docs/22-第十波A-序列级健康度回退.md` | 第十波 A **跑前规格**（K1–K5 健康度回退规则 / 阈值 / 判据）；**跑后未回改**；**已入库**（2026-12-15 提交） |
| `docs/23-第十波B-两段式GMC.md` | 第十波 B **跑前规格**（`gmc_two_stage` 定义 / 回退策略 / 判据）；**跑后未回改**；**已入库**（2026-12-15 提交） |
| `docs/24-第十波A-健康度回退结果.md` | 第十波 A 结果（机器生成）：K1–K5 全量指标 / 可分性中间量 / Blind 泛化 / 复现；**已入库**（2026-12-15 提交） |
| `docs/25-第十波B-两段式GMC结果.md` | 第十波 B 结果（机器生成）：G1/G2 全量指标 / 两段拒绝率与残差分布 / 回归 / 复现；**已入库**（2026-12-15 提交） |
| `docs/26-第十一波-跟踪器级TTA.md` | 第十一波 **跑前规格**（T1–T4 + A0t / `tta_mode` 常量 / 判据 `AUC ≥ 70.10 且 退化 ≤ 5`）；**跑后未改**；**已入库**（2026-12-15 提交） |
| `docs/27-第十一波-TTA结果.md` | 第十一波结果（机器生成，勿手改）：臂表 / 翻转等变自检 / 两路一致性中间量 / 回归；**已入库**（2026-12-15 提交） |
| `docs/28-第十二波-翻转对齐与门控融合.md` | 第十二波 **跑前规格**（`flip_back_aligned` / IoU 门控 T5 / T3f·T4f / 判据与第十一波一致）；**跑后未改**；**已入库**（2026-12-15 提交） |
| `docs/29-第十二波-结果.md` | 第十二波结果（机器生成，勿手改）：臂表 / 翻转对齐自检 18/18 / 门控触发率 / Blind（T1·A0t）；**已入库**（2026-12-15 提交） |
| `docs/30-阶段总结-第八至十二波.md` | **人工汇总**：第八~十二波结论 / 两套判据口径 / 各波最好臂 / Blind / 已否定假设（带中间量）/ 产物与复现入口 / 待用户决定的 5 个方向 / 风险待办；**已入库**（2026-12-15 提交） |

---

<!-- ===== MEMORY BODY START ===== -->
## §6（2026-12-08）· VIDEO00011 **整段**（1505 帧）跟踪 + 渲染：`v11_hatch` 目标

### 一、任务口径

- 用户原话：「`v11_hatch_TaCoT_h264.mp4` 就用这个视频，你渲染的太短了，把这个视频渲染完。」
  ⇒ 上一轮只渲染了**前 180 帧窗口（6 s）**，本轮把 **VIDEO00011 整段源视频**跟完并渲染。
- 源：`/mnt/data/xxxu/朗基天香20260903/VIDEO00011_19700101_010155VIS.h264` = **1920×1080 / 30 fps / 1505 帧（≈50.2 s）**。
- 目标与 init bbox 沿用 `v11_hatch`：`865,495,155,78`（第 0 帧白色两厢车）。

### 二、执行

- 新脚本 `scripts/render_full_video.sh`（md5 `2ddb94c70b4099f289d904db458a1115`；本地 `bash -n` 通过；**本机 / 服务器双侧 md5 一致**）。
- 输入整段 mp4（服务器）：`/mnt/data/siping/gimbal_sot/video/VIDEO00011_19700101_010155VIS_full.mp4`（1505 帧，77 MB）。

```bash
# 本机 → 服务器
scp -P 32222 scripts/render_full_video.sh huangzhe@192.168.99.40:/mnt/data/siping/gimbal_sot/code/
# 服务器实跑（conda uav；CPU FP32；4 线程；串行；前台，无 nohup）
ssh -p 32222 huangzhe@192.168.99.40 'bash -lc "source /home/huangzhe/anaconda3/etc/profile.d/conda.sh && conda activate uav && bash /mnt/data/siping/gimbal_sot/code/render_full_video.sh VIDEO00011_19700101_010155VIS.h264 v11_hatch_full 865,495,155,78 1505"'
# 本机复核
python3 scripts/verify_sot_runs.py                      # 全部 run 统计（含整段 1505 帧）
python3 scripts/verify_sot_runs.py --zoom v11_hatch_full --frames 300,380,420,450,480,510,540,580,620,660,700,760
```

### 三、结果（判据全过）

| 项 | 值 |
|:--|:--|
| 帧数 / txt 行数 / 每行字段 | **1505 / 1505 / 4** ⇒ 整段渲染完成 + **单目标 SOT**（`frames==lines==src_frames`） |
| 跟踪日志 | `Tracked 1505/1505 frames | init: 24.85 ms | per-frame: 26.42 ms (37.8 FPS)`；`model=TaCo-T, device=cpu, precision=FP32, template=128, search=256` |
| 与上一轮一致性 | 整段**前 180 帧** vs 上一轮 180 帧窗口：逐帧最大字段差 **中位 0.00 px / 最大 1.45 px**（#0 box 完全相同）⇒ 整段渲染是上一轮已验证行为的**超集** |
| 跟踪质量（目视 + 轨迹） | **#0~#~425 贴住白色两厢车**（含相机变焦：#0~#99 框面积随变焦放大 12.7×、#100~#199 回落到 0.05×、#200~#399 位移中位 1.1~1.2 px）；**#426 起丢失**（>50 px 跳变：#426 53 px、#435 168 px、#451 185 px、#460 188 px、#514 116 px、#518 304 px）；#450 框落在**空斑马线**上、#480 起锁到**深色车**、#540~#620 跟另一辆车；**#800~#1199 框膨胀到接近全画面**（1586×956 ~ 1658×1080）；#1200 后框收缩但仍锁在错误目标，末帧 #1504 框在一辆深色车上 |
| 产物 md5 | `v11_hatch_TaCoT_h264.mp4` `255b8aa7…` / `v11_hatch_TaCoT.txt` `ec760af5…` / `v11_hatch_sheet.jpg` `9bf380c1…` / `v11_hatch_TaCoT.log` `cd662e66…`；**本机与服务器 7 个 `v11_hatch*` 文件 md5 全部一致** |

### 四、交付命名（用户点名的文件现在就是整段版）

- **整段 1505 帧**（本机 `workspace/cache/gimbal-sot/render/` 与服务器 `/mnt/data/siping/gimbal_sot/out/` 双侧同名同 md5）：
  `v11_hatch_TaCoT_h264.mp4`（95 MB）/ `v11_hatch_TaCoT.txt`（1505 行）/ `v11_hatch_sheet.jpg`（12 宫格，等间隔）/ `v11_hatch_TaCoT.log`。
- **上一轮 180 帧窗口版改名保留（不丢证据）**：`v11_hatch_n0_180_TaCoT_h264.mp4`（md5 `1f636689…`）/ `v11_hatch_n0_180_TaCoT.txt`（`c0b0de6e…`）/ `v11_hatch_n0_180_sheet.jpg`（`df324433…`）；服务器另有 mp4v 中间件 `v11_hatch_n0_180_TaCoT.mp4` 与整段 `v11_hatch_TaCoT.mp4`（142 MB）。
- 改名在**两侧同步**执行（服务器 `v11_hatch*` 文件数 9 → 9 不变）；§5 的「24 个文件双侧 md5 一致」结论仍成立。

### 五、局限 / 未做（**别当成已完成**）

- **无 GT** ⇒ 判定 = 目视 + 轨迹连续性，**不是指标**；未跑评测 / 门禁 / A-B。
- 上游 `demo_video.py` 只有 `--save-bbox`，**不落逐帧 score**；OSD **无 track_id**。
- **26.42 ms/帧 = 服务器 CPU FP32 4 线程**，**不是板卡**（铁律七）。
- 长时序（50 s）单目标**无重检测** ⇒ #426 丢失后无法自恢复；这正是 `docs/02`「搜索倍率放大 + 滞回重检测」要解决的问题（**尚未写任何自研代码**）。
- **未 `git add` / `commit` / `push`**（HEAD 仍 `008d204`）。


## §7（2026-12-09）· DTB70 精度验证（TaCo-T，70 序列全量）+ 逐序列 OSD 渲染

### 一、任务口径

用户原话：「用最好的 sot 开源算法，在服务器 data/siping/datasets/manu/DTB70 测试集上完成精度验证，打印相关 sot 跟踪结果，并帮我渲染 osd 视频，方便我人工检查。」
⇒ 本轮授权范围 = **服务器上的跟踪推理 / 精度评测 / OSD 渲染**；未训练、未导出、未上板、未下载任何权重或数据集。

### 二、「最好的开源 SOT」口径与实际选择

- 本工程已 pin 的 P0 底座 = `third_party/TaCo-Tracker@2c9aa91`，三档 `TaCo-T / TaCo-S / TaCo-B`（B 最准、T 最快）。
- 服务器实盘权重**只有** `/mnt/data/siping/gimbal_sot/weights/TaCo-T.pth`（sha256 `dfd15e66…83bc6`）；
  全域 `find`（`/mnt/data`、`/home/huangzhe`、`/tmp`，maxdepth 6）**无 TaCo-S / TaCo-B** ⇒ 本轮 **最好可用 = TaCo-T**（不下载权重）。
- 服务器另有 `/mnt/data/siping/code/AVTrack-2024SOTA/teacher_model/{eva02_tiny_patch14_224,vit_tiny_patch16_224,deit_tiny_patch16_224}/AVTrack_ep0300.pth.tar`
  ⇒ **本轮未跑**（引入新仓库/新依赖不在授权范围）；需要同源对照臂时再说。

### 三、数据与分母对账（硬要求）

- 数据集根 = `/mnt/data/siping/datasets/manu/DTB70/DTB70`（用户给的 `manu/DTB70` 下**还有一层 `DTB70/`**）；
  **70 序列 / 15 777 帧 / 1280×720**；布局 `<seq>/img/*.jpg` + `<seq>/groundtruth_rect.txt`，与上游 `datasets/dtb70.py` 期望一致。
- 逐序列 `img 帧数 == GT 行数 == 预测行数`：**70/70 全绿**；总 GT 行 **15 777** == 总预测行 **15 777**。
- `valid`（GT w,h > 0）= **15 708** 帧；**69 帧 GT 无效**（`Car6` 19 / `RcCar3` 21 / `RcCar4` 29），
  按上游 `calc_seq_err_robust` 口径仍计入分母 n（该帧记为失败），上游会打 divide-by-zero 警告但不影响数值。

### 四、判据（**跑前**落盘 `scripts/dtb70_eval_spec.md`）

- 主口径 = 上游 `metrics.py`：AUC（IoU 阈值 0.00~1.00 步长 0.05）、P（中心误差 ≤ 20 px）、P_Norm（归一化 ≤ 0.20）；
  **逐序列 `命中/n`（n = GT 行数）→ 序列等权平均**；**绝不加权求和成综合分**。
- 补充逐帧量：中心误差 p50/p95（仅 valid 帧）、跟丢帧（CE > 20 px，与 P@20px 同阈值）、**跳出搜索窗帧**
  （`crop_sz = ceil(sqrt(w_prev·h_prev)·4.0)`，中心 = 上一帧预测框中心）。
- 逐帧 score 只落盘/显示、**不作判据**（`docs/04` §3.2：`best_score` 被 Hann 窗污染，须用 `norm_score`）。

### 五、结果（执行机：服务器 `192.168.99.40` · conda `uav` · **CUDA GPU0 RTX 4090 D · FP32** · torch 1.13.1+cu116）

| 指标 | 值 |
|:--|:--|
| 序列数 | **70 / 70**（0 失败） |
| **AUC（success）** | **62.70%** |
| **P（20 px）** | **78.20%** |
| **P_Norm（0.20）** | **74.59%** |
| 跟丢帧（CE > 20 px） | 3 678 / 15 777 = **23.31%**（帧加权） |
| 跳出搜索窗帧 | 1 411 |
| 时延（**GPU FP32，非板卡**） | 逐序列 6.91~8.70 ms/帧（中位 7.44）；累计 15 561 跟踪帧平均 **7.55 ms/帧** |

- **上游独立复算逐位一致**：`python metrics.py TaCo-T --dataset dtb70 --data-root <root> --results-dir <results>` ⇒ AUC 62.70 / P_Norm 74.59 / P 78.20。
- 最差 5（AUC）：`RcCar6` 3.83 / `Car2` 10.68 / `Gull2` 17.12 / `Animal3` 17.52 / `Surfing04` 19.17；
  最好 5：`Car5` 88.89 / `ManRunning1` 85.71 / `SUP4` 85.29 / `Yacht2` 84.92 / `RcCar5` 84.31。
- 失效集中在**小目标 / 快速运动 / 出画 / 同类干扰**（跳出搜索窗 1 411 帧是直接证据），与 `docs/02` 第 1、2 项外挂对应。

### 六、产物

- 服务器：`/mnt/data/siping/gimbal_sot/out/dtb70/`（463 MB）
  `results/`（70 × `{seq}.txt` / `_score.txt` / `_time.txt` + `track_summary.json`）、`osd/`（**70 个 H.264 mp4** + **70 张 12 宫格 jpg**）、
  `metrics_per_sequence.csv` / `metrics_global.json` / `metrics_summary.txt` / `track.log` / `metrics_osd.log` / `upstream_metrics.log` / `md5_remote.txt`。
- 本机回灌：`/tmp/gimbal-sot/dtb70/`（**本会话沙箱对 `workspace/cache/gimbal-sot/` 只读**，故落 `/tmp`；换可写沙箱后 `cp -a` 即可）。
- OSD 画面内容：**GT 绿框 + 预测红框 + 帧号 + `score`/`norm` + CE + IoU + LOST/ESCAPE 标记**；帧率固定 30 fps（仅观看用）。

### 七、脚本（本地优先 → rsync → 两侧 md5 一致）

| 脚本 | 作用 |
|:--|:--|
| `scripts/dtb70_eval_spec.md` | 判据规格（**跑前**落盘） |
| `scripts/dtb70_track_taco.py` | 跟踪：串行、单序列连续失败 2 次即停、已存在且行数正确则跳过（幂等续跑）；落 `best_score` + `norm_score` + `window_peak` |
| `scripts/dtb70_metrics_osd.py` | 指标 + OSD（**tracker 无关**，只吃 `<seq>.txt` + GT）；`--skip-render` / `--force` |
| `scripts/run_dtb70_eval.sh` | 同步（rsync + md5）→ 服务器实跑 → 上游复算 → 帧数/行数/mp4 核对 → 回灌 → md5 双侧比对 |

可复制命令（本地仓库根）：

```bash
GIMBAL_SOT_DTB70_DIR=/tmp/gimbal-sot/dtb70 bash scripts/run_dtb70_eval.sh
# 只跑指定序列 / 不渲染：
SEQ="Animal1,Car2" bash scripts/run_dtb70_eval.sh
SKIP_RENDER=1 bash scripts/run_dtb70_eval.sh
```

### 八、局限 / 未做（**别当成已完成**）

- 只跑了 **TaCo-T**；TaCo-S / TaCo-B **无权重**；AVTrack-2024SOTA 对照臂**未跑**。
- 「无 GT 之外的口径」：本轮是**有 GT 的标准评测**（与 §4/§5/§6 的目视口径不同），但**未做受控 A/B、未出门禁报告**。
- 未 `git add` / `commit` / `push`（HEAD 仍 `008d204`）。
- 修过 1 个自研脚本缺陷：`dtb70_metrics_osd.py` 读单列 `_time.txt` 时 `atleast_2d` 会变成 `(1, N)`，导致 `ms_per_frame` 列为空；已改为 `reshape(-1, 1)` 并重跑（指标数值不变）。

## §8（2026-12-09）· TaCo-S / TaCo-B 变体对照（DTB70 同源 A/B）

### 一、为什么补这一轮

§7 只跑了服务器上唯一存在的 `TaCo-T.pth`。用户要「最好的 sot 开源算法」⇒ 本轮把上游官方
`TaCo-S.pth` / `TaCo-B.pth` 补齐，在**同一份 DTB70** 上做**只切「模型变体」一个变量**的同源对照
（铁律五：不许加权求和成综合分）。

### 二、权重（仓库外；实测 SHA-256 与官方一致）

| 文件 | 字节数 | SHA-256（实测 = 官方） | 落点 |
|:--|--:|:--|:--|
| `TaCo-S.pth` | 14 195 070 | `cdcf9c30d85d029297954f349b3a6b70d66cc6ef27afe96007d5aef08d570064` | `/mnt/data/siping/gimbal_sot/weights/` |
| `TaCo-B.pth` | 24 915 542 | `22dc7a2a3f5625919f503981a2b4bbf4ab300fb5f4bdfe7b095e02fb58088e8d` | 同上 |

来源 = `third_party/TaCo-Tracker/weights/README.md` 列出的**上游官方 Google Drive** 链接（本机 `/tmp` 下载 →
`sha256sum` 校验 → `scp -P 32222` → 服务器侧再校验一次）。**未用任何第三方镜像**。

### 三、结果（同帧 / 同初始化框 / 同 GPU0 = RTX 4090 D / FP32 / threads=4）

| 模型 | 骨干 | Params (M) | GMACs/帧 | AUC | P@20px | P_Norm | 跟丢帧 / 率 | 跳出搜索窗帧 | ms/帧（GPU FP32） |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| **TaCo-B** | RepViT-M1.5 | 11.89 | 2.77 | **65.89%** | **82.67%** | **79.48%** | 3 089 / **19.58%** | **987** | 16.79 |
| TaCo-S | RepViT-M1.1 | 6.74 | 1.69 | 65.68% | 82.09% | 78.60% | 3 134 / 19.86% | 1 010 | 9.85 |
| TaCo-T | LowFormer-E1 | 5.53 | 1.49 | 62.70% | 78.20% | 74.59% | 3 678 / 23.31% | 1 411 | 7.54 |

Params / GMACs / 上游 RV1126B 时延来自 `third_party/TaCo-Tracker/README.md` §Model zoo
（🔴 **RV1126B 的数，不是 RK3588，也不是本次实测**）。完整表与复现命令见 `scripts/dtb70_variant_compare.md`。

### 四、结论与核对

- **按 DTB70 实测最好 = TaCo-B**（AUC / P@20px / P_Norm 三项最高，跟丢率与跳出搜索窗帧最低）；
  代价 **16.79 ms/帧**（≈ TaCo-T 的 2.2×、TaCo-S 的 1.7×；**服务器 GPU FP32，不是板卡**，铁律七）。
- 三档均：70/70 序列、GT 行 15 777 = 预测行 15 777、valid 15 708、跟踪帧 Σ(n−1)=15 707；
  上游 `metrics.py` **独立复算逐位一致**；`[D]` 产物核对 **70 序列 0 异常**；**70 mp4 + 70 张 12 宫格 jpg**；
  **md5 双侧一致各 357 个文件**（服务器 `out/dtb70{,_TaCo-S,_TaCo-B}/` ↔ 本机 `/tmp/gimbal-sot/dtb70_*`）。

### 五、脚本改动（本地，**未提交**）

1. `scripts/run_dtb70_eval.sh`：① `OUT` 可用环境变量覆盖（**默认仍是 `out/dtb70`，TaCo-T 那一路未被覆盖**）；
   ② 修 `SKIP_RENDER` / `SEQ` 在 heredoc 中被单引号包住 ⇒ `SKIP_RENDER=1` 恒失效、且恒传 `--sequences ''` 的缺陷（改双引号）；
   ③ md5 清单排除 `md5_*.txt` 自身（否则双侧 `diff` 恒非空、门永远判红）。
2. 新增 `scripts/dtb70_variant_compare.md`（三档对照表 + 复现命令 + 产物路径）。

### 六、局限 / 未做（如实）

- **未出门禁报告**、未做除「模型变体」以外变量的 A/B；**未导出、未上板**。
- 服务器上存在 `AVTrack-2024SOTA` teacher 权重（`/mnt/data/siping/code/AVTrack-2024SOTA/output/checkpoints-1/deit_tiny_patch16_224.pth`），
  但引入新仓库不在本轮授权内 ⇒ **未跑**。
- 未 `git add` / `commit` / `push`（HEAD 仍 `008d204`）；`check_memory.py` **七道闸门全绿**。

## §9（2026-12-09）· DTB70 多算法精度验证（11 模型）+ 全量 OSD 渲染

### 一、任务口径

用户目标原文：「siping/datasets/manu/DTB70在服务器这个目录上，用你手上现有的sot算法测试精度，给我详细报告，另外，渲染所有视频，osd，我想看看跟踪效果。」
⇒ 本轮授权范围 = **服务器上的跟踪推理 / 精度评测 / OSD 渲染**；**未训练、未微调、未导出、未上板、未下载任何权重或数据集**；未 `git add/commit/push`（HEAD 仍 `008d204`）。
数据集真实路径 = `/mnt/data/siping/datasets/manu/DTB70/**DTB70**/`（用户给的 `manu/DTB70` 下还有一层）。

### 二、「手上现有」的盘点与取舍（**为什么是这 11 个**）

| 纳入 | 依据 |
|:--|:--|
| TaCo-T / TaCo-S / TaCo-B | gimbal-sot pin 的 P0 底座；服务器 `/mnt/data/siping/gimbal_sot/weights/` 三个权重齐全（sha256 见 `docs/06` §2.1） |
| AVTrack 6 变体（deit_tiny / vit_tiny / eva02_tiny × 蒸馏与否） | 服务器 `/mnt/data/siping/datasets/manu/AVTrack/Model/<param>/AVTrack_ep0300.pth.tar` 官方权重齐全；repo 原生支持 `dtb70` |
| ORTrack 2 变体（deit_tiny / deit_tiny_distilled） | 服务器 `output/checkpoints-1/train/ortrack/<param>/ORTrack_ep0300.pth.tar`（**本地训练产物，非官方发布**）；repo 自带 `lib/test/evaluation/dtb70dataset.py` |
| Aba-ViTrack（1 个） | 服务器 `/mnt/data/siping/code/Aba-ViTrack-2023SOTA/checkpoints/ckpt.pth`（纯 state_dict，疑为板端定制/裁剪版本）；独立 repo（`model/` + `Tracker.py`），本工程 runner 加了 `--tracker aba` 分支 |

**未纳入及原因**：

- `SUTrack-2025SOTA`：**未找到可用权重**（maxdepth 8 全盘 find 为空）；
- `SiamTrackers`：`NanoTrack` 只有 FPV 自训权重、`SiamMask` 只有 backbone 预训练，**无可用 tracker 权重**。

**AVTrack 代码来源**：用**本地干净上游** `workspace/AVTrack`（git `a907c5f`）rsync 到 `/mnt/data/siping/gimbal_sot/code/AVTrack`（`lib/test/tracker/avtrack.py` md5 双侧一致 `cb38b5513dfe3671557603077ea9bc74`）。
服务器已有的 `/mnt/data/siping/code/AVTrack-2024SOTA` **不可用于跟踪**（`avtrack.py` 被改成「导出 ONNX 后 `return`」，tracker 残缺，实测跑必炸）。
ORTrack 直接只读 import 服务器 repo（**无 git 元信息**），其 `__init__` 的 ONNX 导出与 `../ORTnetwork.txt` 写入被 runner 置 no-op / 隔离到 `work/`，**未改服务器 repo**。

### 三、判据（跑前落盘 `scripts/dtb70_eval_spec.md`，本轮未改）

主口径 = 上游 `metrics.py`：AUC（IoU 0.00~1.00 步长 0.05）、P（CE ≤ 20 px）、P_Norm（≤ 0.20）；
逐序列 `命中/n`（**n = GT 行数**）→ **序列等权平均**；**绝不加权求和**。
补充：CE p50/p95（valid 帧）、跟丢帧（CE > 20 px）、跳出搜索窗帧（`crop_sz = ceil(sqrt(w_prev·h_prev)·4.0)`，中心 = 上一帧预测框中心）。
逐帧 score 只落盘/显示、**不作判据**。
**分母对账**：70 序列；`img 帧数 == GT 行数 == 预测行数` **70/70**；总 GT **15 777** == 总预测 **15 777**；valid **15 708**（69 帧 GT 无效：`Car6` 19 / `RcCar3` 21 / `RcCar4` 29，按上游口径仍计入分母）。

### 四、结果（完整表 / 逐序列 AUC / 最好最差 5 见 `docs/06`）

| 模型 | AUC | P@20px | P_Norm | 跟丢帧 / 率 | 跳出搜索窗帧 | ms/帧（**GPU FP32**） |
|:--|--:|--:|--:|--:|--:|--:|
| **ORTrack-deit_tiny** | **67.21%** | **85.21%** | **81.64%** | 2339 / **14.83%** | **557** | 8.34 |
| AVTrack-vit_tiny_distilled | 66.11% | 83.89% | 79.97% | 2613 / 16.56% | 708 | 5.65 |
| AVTrack-deit_tiny | 65.96% | 84.62% | 80.68% | 2458 / 15.58% | 896 | 8.20 |
| TaCo-B | 65.89% | 82.67% | 79.48% | 3089 / 19.58% | 987 | **16.79（最慢）** |
| AVTrack-eva02_tiny_distilled | 65.84% | 84.43% | 80.23% | 2421 / **15.35%** | 635 | 6.07 |
| TaCo-S | 65.68% | 82.09% | 78.60% | 3134 / 19.86% | 1010 | 9.85 |
| AVTrack-deit_tiny_distilled | 65.56% | 83.43% | 79.82% | 2818 / 17.86% | 617 | **5.51（最快）** |
| ORTrack-deit_tiny_distilled | 64.86% | 82.60% | 79.26% | 3415 / 21.65% | 1213 | 6.13 |
| AVTrack-vit_tiny | 64.26% | 81.37% | 76.93% | 2870 / 18.19% | 830 | 7.91 |
| AVTrack-eva02_tiny | 63.45% | 80.85% | 76.53% | 2948 / 18.69% | 633 | 9.21 |
| TaCo-T | 62.70% | 78.20% | 74.59% | 3678 / 23.31% | 1411 | 7.54 |
| AbaViTrack-aba | 54.29% | 68.73% | 64.94% | 4566 / 28.94% | **351（最少）** | **17.98（最慢）** |

**结论要点**：

1. **最好 = ORTrack-deit_tiny**（三项主指标全最高、跟丢率与跳出窗帧最低）；AVTrack 最好 = `vit_tiny_distilled`（66.11）；TaCo 最好 = TaCo-B（65.89）。
2. **精度-速度甜点 = AVTrack 蒸馏三档**（5.51 / 5.65 / 6.07 ms/帧，AUC 65.56~66.11%）—— 比 TaCo-B 快约 3×，AUC 还略高。
3. **§8 的「最好 = TaCo-B」被更新**；但**端侧部署结论不能照搬**（AVTrack/ORTrack 未做导出与板端验证，换底座属 `docs/01` 选型变更）。
4. **失效瓶颈在搜索域**：`Gull2` 是唯一「11 模型 AUC 全 < 25%」的序列（12.68~17.12%，平均跳出窗 101.1 帧）；跳出窗帧与低 AUC 同向（`RcCar4` 182.8 帧 / mean AUC 46.89）⇒ 支撑 `docs/02` 第 1、2 项外挂。
5. **模型敏感序列**（spread > 40 点）：`RcCar6` 67.46 / `Car2` 52.19 / `StreetBasketball3` 48.98 / `BMX4` 46.48 / `RcCar4` 46.11 / `MountainBike5` 46.06 / `ChasingDrones` 46.00。
6. 逐序列最优统计：TaCo-S 17 条、TaCo-B 10 条、ORTrack-deit_tiny 9 条、AVTrack 系合计 21 条 ⇒ **总 AUC 第一 ≠ 处处第一**。

### 五、独立复算与产物核对

- 上游 TaCo `metrics.py` 对 **12 个** `results/` 目录逐一重算（`--results-dir` 覆盖；日志里的 `TaCo-T on dtb70` 只是 `model_name` 标签）⇒ **AUC / P / P_Norm 全部一致**；脚本 `scripts/dtb70_crosscheck.sh`，日志 `cache/gimbal-sot/crosscheck/`。
- 产物核对：每个模型 70/70 序列、帧数 = GT 行 = 预测行、mp4 帧数 = 帧数、异常 **0** 条。
- md5 双侧一致：AVTrack 6 个各 **356** 文件、ORTrack 2 个各 **357**、TaCo 3 个各 **357**、Aba-ViTrack **388**。

### 六、产物

- 服务器 `/mnt/data/siping/gimbal_sot/out/dtb70{,_TaCo-S,_TaCo-B,_AVTrack-*,_ORTrack-*,_AbaViTrack-aba}`：**12 个目录（11 × 463 MB + Aba 469 MB）= 5.9 GB**；每个含 `results/`（70 × `<seq>.txt`/`_score.txt`/`_time.txt` + `track_summary.json`）、`osd/`（**70 mp4 + 70 张 12 宫格 jpg**）、`metrics_per_sequence.csv` / `metrics_global.json` / `metrics_summary.txt` / `track.log` / `metrics_osd.log` / `md5_remote.txt`。
- 本机回灌 `workspace/cache/gimbal-sot/dtb70*/`（**5.7 GB**，md5 双侧一致）+ `crosscheck/`（**12 份**复算日志）。
- OSD 内容：GT 绿框 + 预测红框 + 帧号 + `score`/`norm` + CE + IoU + `LOST`/`ESCAPE`；30 fps（**仅观看用**）。

### 七、脚本（本地，**已入库** 2026-12-15 提交）

| 脚本 | 作用 |
|:--|:--|
| `scripts/dtb70_track_repo.py` | AVTrack / ORTrack / **Aba-ViTrack** 通用 runner（输出与 `dtb70_track_taco.py` 同构；内置 `pretrained=False` 与 ONNX 导出 no-op 补丁；`--tracker aba` 走独立 repo 分支） |
| `scripts/run_dtb70_repo_eval.sh` | 单模型全流程：同步 → 跟踪 → 指标+OSD → 核对 → md5 → 回灌 |
| `scripts/run_dtb70_multi.sh` + `scripts/dtb70_models.tsv` | 多模型调度（每卡一个模型、模型内串行） |
| `scripts/dtb70_crosscheck.sh` | 上游 `metrics.py` 独立复算 + 对账 |
| `scripts/dtb70_report_tables.py` | 由回灌产物生成 Markdown 表（总表 / 逐序列 / 最好最差 / 复算对账 / 元信息） |
| `docs/06-DTB70-多算法精度报告.md` | 详细报告（含复现命令与局限） |

### 八、局限 / 未做（**别当成已完成**）

- **ms/帧全部是服务器 GPU FP32（RTX 4090 D），不是板卡**；RK3588 / Hi3519A 时延、导出、数值对齐门本轮未做。
- 未训练 / 未微调 / 未导出 / 未上板；**未出门禁报告**；除「模型变体」外未做其它变量的受控 A/B。
- **ORTrack 两个权重是服务器本地训练产物**（非官方发布），与 AVTrack 的对比含训练配方差异，**不是纯结构 A/B**。
- AVTrack / ORTrack 的参数量 / GMACs **未实测**（`.pth.tar` 字节数含优化器状态，不能当规模代理）。
- 未跑 AVTrack 自带 `tracking/analysis_results.py`（用上游 TaCo `metrics.py` 复算替代，口径一致）。
- **Aba-ViTrack 的 `ckpt.pth` 疑为板端定制 / 裁剪版本**（repo 内含多个 ONNX 导出与 `*_sim_check.onnx`），DTB70 表现显著低于其它模型（AUC 54.29）；已与该 repo 自带 `demo.py` 逐帧对账（同一 ckpt、同一初始化框）确认**不是 runner 缺陷**。
- 未 `git add` / `commit` / `push`；`check_memory.py` 七道闸门见本轮收尾记录。

## §10（2026-12-09）· 吊舱 harness（外围控制环）实测：四道防线 + 7 臂全量 DTB70 + 5 条吊舱片段重渲染

### 一、做了什么（判据先落盘，产物出来后未回改）

- 判据唯一真值：`docs/07-吊舱harness规格与判据.md`（臂 A0/A0h/A1/A2/A3/A4/A5、门限表、指标口径、R1–R5 红线 + 帕累托、反向判据、局限）。
- 实现：`src/gimbal_harness.py`（① GMC 搜索窗前馈 ② 惯性系卡尔曼门控 + 双峰竞争 ③ 尺度变化率限幅 + 低分冻结宽高 ④ 双阈值迟滞状态机 + 重捕获）＋ `scripts/{gimbal_harness_run.py,harness_metrics.py,harness_judge.py,gimbal_osd.py,harness_run_arm.sh,harness_run_clips.sh,harness_run_scan.sh,harness_report.py,harness_sync_back.sh}`。
- 底座 = `ORTrack-deit_tiny`；**不改 `third_party/`、不改上游 repo**；判据只用 `norm_score`（`best_score` 被 Hann 窗污染，`docs/07` §1.1）。
- 执行机：服务器 `192.168.99.40:32222`，conda env `track`，**只用 GPU 0/1**（GPU 2/3 被别的会话 QAT 训练占用）；ms/帧 = RTX 4090 D FP32，**不是板卡**。

### 二、全量 DTB70 结果（70 序列 / 分母 = GT 帧；序列等权平均）

| 臂 | AUC | P@20px | P_Norm | 跟丢率(CE>20) | 跟丢率(CE或无输出) | 跳出搜索窗帧 | 覆盖率 | REDETECT 触发/命中/假 |
|:--|--:|--:|--:|--:|--:|--:|--:|:--|
| A0 | 67.21 | 85.21 | 81.64 | 14.83 | 14.83 | 558 | 100.00 | 0/0/0 |
| A0h | 67.21 | 85.21 | 81.64 | 14.83 | 14.83 | 558 | 100.00 | 0/0/0 |
| A1 | 67.11 | 85.25 | 81.10 | 16.89 | 16.89 | 843 | 100.00 | 0/0/0 |
| A2 | 67.35 | 85.84 | 81.65 | 14.87 | 14.87 | 688 | 100.00 | 21/16/5 |
| A3 | 69.80 | 89.79 | 84.87 | 9.65 | 9.65 | 522 | 100.00 | 27/18/9 |
| A4 | 69.41 | 89.45 | 84.57 | 9.82 | 9.82 | 524 | 100.00 | 28/18/10 |
| A5 | 69.80 | 89.79 | 84.87 | 9.65 | 10.35 | 522 | 96.57 | 27/18/9 |

分母：A0 GT 15777；A0h GT 15777；A1 GT 15777；A2 GT 15777；A3 GT 15777；A4 GT 15777；A5 GT 15777 帧。

🔴 **A5 的 AUC/P 与 A3 完全相同是口径使然**：上游 `metrics.py` 口径逐帧用 `results/<seq>.txt` 的框算 AUC/P，**不看 `_out.txt`** ⇒ no-output 帧的 coast 框仍计入 AUC；A5 的真实代价只在**覆盖率**与**跟丢率(CE 或无输出)**，**不得把 A5 的 AUC 当成「无代价」**。

**剔除调参集后的 66 序列口径**（A3 的门限是在 Gull2、Animal1、Car2、RcCar6 上定档的）：

| 臂 | n | AUC | P@20px | P_Norm |
|:--|--:|--:|--:|--:|
| A0 | 66 | 68.23 | 86.55 | 82.89 |
| A0h | 66 | 68.23 | 86.55 | 82.89 |
| A1 | 66 | 67.45 | 85.70 | 81.46 |
| A2 | 66 | 67.70 | 86.31 | 82.06 |
| A3 | 66 | 70.30 | 90.46 | 85.45 |
| A4 | 66 | 69.90 | 90.13 | 85.15 |
| A5 | 66 | 70.30 | 90.46 | 85.45 |

- **R1 回归门**：A0 与历史 ORTrack-deit_tiny 口径逐位一致（AUC 67.21 / P 85.21 / P_Norm 81.64 / 跟丢 14.83% / 跳出窗 558）；A0h（自建裁剪/解码、防线全关）与 A0 逐帧一致（judge R1 PASS）⇒ 自建路径无副作用。

### 三、判定（`scripts/harness_judge.py` 机器生成，未加权求和）

- 一级红线：**FAIL** → R3 判据取数：存在违规；R4 不退化：存在臂低于 baseline 或退化序列过多
- 二级帕累托极大集：**A2, A3**（指标：auc, precision, lost_rate_any, total_escape_frames, recapture_hit_rate）
- 三级：**不做**（业务门未定义）⇒ **本轮任何臂都不得当交付配置**。

| 门 | 结果 | 关键明细 |
|:--|:--|:--|
| R1 不改模型 | PASS | A0h vs A0 逐帧 IoU ≥ 0.999 / 中心差 ≤ 0.5px |
| R2 产物格式 | PASS | 行数/字段/NaN/diag 对齐 |
| R3 判据取数 | FAIL | A2: TRACK 态 factor≠4.0 的帧数 = 11（且该臂未声明 dynamic_factor_on_zoom）；A3: TRACK 态 factor≠4.0 的帧数 = 14（且该臂未声明 dynamic_factor_on_zoom）；A5: TRACK 态 factor≠4.0 的帧数 = 14（且该臂未声明 dynamic_factor_on_zoom） |
| R4 不退化 | FAIL | A0h: Δ+0.00pp、退化 0 条；A1: Δ-0.10pp、退化 4 条；A2: Δ+0.14pp、退化 6 条；A3: Δ+2.59pp、退化 5 条；A4: Δ+2.20pp、退化 7 条；A5: 跳过（coverage=0.9657 < 1（须用同锚点密度对照臂判）） |
| R5 覆盖率诚实 | PASS | 覆盖率 <1 的臂必须与同锚点密度对照臂一起报 |

### 四、吊舱 5 条问题片段（**无 GT ⇒ 只有 proxy + 目视，不得当精度指标**）

| 片段 | 臂 | 覆盖率 | ms/帧 | 位移 p50 | 位移 p95 | 面积比 max | norm p50 | 状态切换 | HOLD/REDETECT 帧 | 触发/命中/假 |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|:--|:--|
| v11_suv | A0 | 100.00 | 12.94 | 2.51 | 30.91 | 12.10 | - | 0 | 0/0 | 0/0/0 |
| v11_suv | A1 | 100.00 | 75.68 | 2.83 | 39.63 | 11.96 | 0.925 | 0 | 0/0 | 0/0/0 |
| v11_suv | A3 | 100.00 | 69.74 | 3.02 | 77.47 | 10.28 | 0.924 | 8 | 12/11 | 2/2/0 |
| v13_whitecar | A0 | 100.00 | 12.29 | 9.84 | 49.66 | 3.63 | - | 0 | 0/0 | 0/0/0 |
| v13_whitecar | A1 | 100.00 | 67.94 | 8.31 | 48.84 | 3.45 | 0.706 | 0 | 0/0 | 0/0/0 |
| v13_whitecar | A3 | 100.00 | 72.36 | 7.64 | 47.11 | 1.33 | 0.713 | 3 | 5/2 | 1/1/0 |
| v13_rider | A0 | 100.00 | 12.43 | 11.00 | 56.16 | 11.10 | - | 0 | 0/0 | 0/0/0 |
| v13_rider | A1 | 100.00 | 67.41 | 7.00 | 56.39 | 6.23 | 0.402 | 0 | 0/0 | 0/0/0 |
| v13_rider | A3 | 100.00 | 142.32 | 23.32 | 1026.13 | 1.00 | 0.369 | 2 | 5/159 | 1/0/1 |
| v15_rider | A0 | 100.00 | 13.41 | 8.59 | 17.91 | 1.20 | - | 0 | 0/0 | 0/0/0 |
| v15_rider | A1 | 100.00 | 78.47 | 8.78 | 18.14 | 1.21 | 0.591 | 0 | 0/0 | 0/0/0 |
| v15_rider | A3 | 100.00 | 63.40 | 8.78 | 18.14 | 1.21 | 0.661 | 3 | 5/6 | 1/1/0 |
| v09_ir_car | A0 | 100.00 | 11.69 | 5.22 | 89.20 | 327.63 | - | 0 | 0/0 | 0/0/0 |
| v09_ir_car | A1 | 100.00 | 19.86 | 3.80 | 103.25 | 231.63 | 0.327 | 0 | 0/0 | 0/0/0 |
| v09_ir_car | A3 | 100.00 | 24.39 | 0.90 | 5.53 | 1.38 | 0.539 | 3 | 5/8 | 1/1/0 |

OSD 前后对比：`<回灌根>/clips/<ARM>/osd/<tag>_<ARM>.mp4` + `..._sheet.jpg`（12 宫格）。

### 五、受限门限扫描（🟡 单变量 + 验证子集；**未做全网格**）

验证子集 = 4 条调参序列 + A3 相对 A0 变化最大的 6 条（**不是盲测集**，只用于门限标定）。

🔴 **扫描结论未迁移到全量**：子集最好的单变量 `hold_in_thr=0.20`（子集 AUC 57.88 vs base 56.39）放到全 70 序列后 AUC = 69.42，**低于** A3 默认的 69.80 ⇒ 这 10 条验证子集**不是**全量口径的可靠代理。
- 子集第二好 = `gmc_downscale=2`（子集 AUC 58.48，且省 GMC 时延）⇒ **未做全 70 验证**，是下一轮最该跑的一条。

| scan | 序列数 | AUC | P@20px | P_Norm | 跟丢率(CE) | 跳出窗帧 | 触发/命中/假 |
|:--|--:|--:|--:|--:|--:|--:|:--|
| scan_af_000 | 10 | 56.50 | 73.87 | 66.04 | 30.79 | 270 | 7/3/4 |
| scan_af_030 | 10 | 56.57 | 74.17 | 66.28 | 30.27 | 327 | 5/1/4 |
| scan_base | 10 | 56.39 | 73.64 | 65.96 | 31.06 | 287 | 8/4/4 |
| scan_coast_kalman | 10 | 56.45 | 73.86 | 66.02 | 31.06 | 287 | 8/4/4 |
| scan_edge_T | 10 | 56.00 | 74.11 | 64.95 | 30.06 | 303 | 10/5/5 |
| scan_full_hold_in_020（探索性全 70 序列，post-hoc，**非预注册臂**） | 70 | 69.42 | 89.20 | 84.37 | 10.85 | 543 | 15/8/7 |
| scan_gmc_ds2 | 10 | 58.48 | 77.32 | 69.27 | 27.22 | 285 | 7/4/3 |
| scan_gout_050 | 10 | 56.34 | 73.48 | 65.93 | 31.27 | 285 | 9/8/1 |
| scan_gout_060 | 10 | 56.35 | 73.52 | 65.93 | 31.21 | 284 | 9/7/2 |
| scan_hold_in_020 | 10 | 57.88 | 76.59 | 67.85 | 27.01 | 210 | 5/3/2 |
| scan_hold_in_025 | 10 | 57.64 | 75.85 | 67.65 | 27.59 | 258 | 4/1/3 |
| scan_hold_in_035 | 10 | 56.32 | 74.15 | 66.28 | 30.11 | 332 | 8/3/5 |
| scan_rout_060 | 10 | 55.73 | 72.66 | 65.15 | 32.53 | 346 | 6/1/5 |
| scan_rout_075 | 10 | 55.76 | 72.74 | 65.15 | 32.42 | 334 | 5/1/4 |
| scan_tmpl_T | 10 | 50.38 | 65.98 | 58.12 | 39.83 | 379 | 9/4/5 |

### 六、否定性结论与中间量（必须一起读）

- **GMC 单项（A1）在全 70 上略差于 baseline**：AUC 67.11 vs 67.21、跟丢 16.89% vs 14.83%、跳出窗 843 vs 558 ⇒ 与此前 4 序列子集「GMC 最稳」的结论**相反**；收益来自状态机 + 卡尔曼门控 + 尺度守卫的**组合**。
- **状态机单独（A2）≈ baseline**：AUC 67.35 vs 67.21、跳出窗 688 vs 558。
- **A3 增益不是无代价的**：全局 AUC 69.80（vs 67.21），但 R4 判定有 ≥3 条序列 AUC 下降 >5pp（明细见 `judge_report.md`），且 66 序列口径仍为正增益（见 §二表）。
- **R3 违规的机理**：违规帧全部是**重捕帧**——该帧的 crop 用 HOLD/REDETECT 的 factor（5.0/6.0），而 diag 里 `state` 记的是**帧末更新后**的 `TRACK` ⇒ 是「状态记账语义」问题，不是稳态漂移；要消除需改 diag 记 `state_used` 并**重跑全部 harness 臂**（≈2.5 h GPU），或在新版判据里显式豁免重捕帧——**两者都要用户决定，本轮未做**。
- **`v13_rider`**：A3 把「框面积膨胀」变成「长时间 REDETECT 未重捕」⇒ 诚实报丢失（符合防线 4 设计），但**重捕获失败**（`grid` 全局滑窗找不到小目标；路径 C 检测器未接入）。
- **A5（no-output）改变覆盖率** ⇒ 必须与同锚点密度对照臂 A3 一起读（judge R5）。

### 七、产物（不入库）

- 服务器：`/mnt/data/siping/gimbal_sot/out/harness/{A0,A0h,A1,A2,A3,A4,A5}/`（`results/` + `osd/` + `metrics_*`）、`out/harness/clips/<ARM>/osd/`（5 片段 mp4 + sheet）、`out/harness/scan_*/`、`out/harness/judge*/`。
- 本地回灌：`/tmp/gimbal-sot-harness/`（🔴 本沙箱对 `workspace/cache/gimbal-sot/` **只读** ⇒ 降级落 `/tmp`，与 §4/§5 记录的同一降级一致；md5 双侧比对 0 不一致）。
- 报告：`docs/08-吊舱harness实测报告.md`（由 `scripts/harness_report.py` 从回灌产物现场生成）。

### 八、局限 / 未做（**别当成已完成**）

- 业务门（跟丢率 / FAR / 交付线）**未定义**；一级红线未过 ⇒ **不得当交付配置**。
- 门限只做**受限单变量扫描**，**未做全网格**；未标定项不得写进交付说明。
- 5 条吊舱片段**无 GT** ⇒ 只有 proxy + 目视。
- ms/帧 = 服务器 GPU FP32；**板端时延 / 导出 / 数值对齐门未做**。
- 视觉 GMC，**无陀螺/IMU 前馈**；路径 C 全图检测器（yolov8s COCO）**未接入**。
- ORTrack 无在线模板更新 ⇒ 「冻结模板更新」是 no-op；模板重建默认关闭。
- A4 = 推理端倍率单边放大（5.5）= 分布漂移风险，训练倍率对齐未做 ⇒ 仅实验臂。
- 未 `git add` / `commit` / `push`（HEAD 仍 `008d204`）。

### 九、复现命令（执行机：服务器 `192.168.99.40:32222`，conda env `track`）

```bash
cd /mnt/data/siping/gimbal_sot/code
bash harness_run_arm.sh A3 0                       # 全 70 序列一个臂（GPU 0/1，一次最多 2 个）
GPU=0 ARMS="A0 A1 A3" bash harness_run_clips.sh    # 5 条吊舱片段 + 无 GT OSD
python harness_judge.py --root ../out/harness --arms A0,A0h,A1,A2,A3,A4,A5 \
    --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 --out ../out/harness/judge_final
# 本地：bash scripts/harness_sync_back.sh && python3 scripts/harness_report.py --root /tmp/gimbal-sot-harness \
#       --arms A0,A0h,A1,A2,A3,A4,A5 --out docs/08-吊舱harness实测报告.md
```

## §11（2026-12-10）· harness 第三波：R3 记账修正 + 路径 C 检测器重捕获（A6）+ 片段重渲染

### 一、做了什么

- **判据仍是 `docs/07`**（跑前落盘）；本轮只在 `docs/07` **§8** 追加「实现层修正记录」——三条都是 **bug 修复**，门限 / 红线定义 / R4 容差**一字未改**。
- **R3 记账修正**：`src/gimbal_harness.py` 的 diag 增记 `state_used`（**裁图/前向时实际使用的状态**，原 `state` = 帧末状态保留）；`scripts/harness_judge.py` 的 R3 改用 `state_used`，并对缺该列的旧臂分「有违规⇒判定作废」「无违规⇒不受影响」两类写备注。
- **runner bug 修复（关键）**：`scripts/gimbal_harness_run.py` 原来用 `keys = list(diags[0].keys())` 当 `_diag.csv` 的 fieldnames，wrapper 新增的列（`state_used` / `det_*`）不在其中 ⇒ `ValueError: dict contains fields not in fieldnames` ⇒ **每条序列都判 FAIL**（第三波冒烟首测：0 条成功）。改为**全帧键并集** + 按首个有该键的帧的值类型补默认值。
- **路径 C 检测器重捕获**：`redetect_global_mode=detector`（保留 `grid`）；检测器以**子进程**跑在 `uav` env（`ultralytics` 不在 `track` env），JSON-lines 协议、stdout 只给 JSON；新增 `scripts/gimbal_detector_worker.py` + `src/gimbal_harness.py::DetectorClient`；权重 `/mnt/data/siping/code/yolopreweights/yolov8s.pt`（COCO，**只推理**）。新臂 **A6 = A3 + detector**（与 A3 只差这一个变量）。
- **重跑**：A2 / A3 / A5 用新 diag 全 70 重跑（旧产物另存 `A2_legacy_wave2_20261209` / `A3_legacy_wave2_20261209` / `A5_legacy_wave2_20261209`）；A6 首次全量。**A3 新旧 AUC / P / P_Norm 逐位一致**（`0.6979932009129121` / `0.8978527781488077` / `0.8486501256762387`）⇒ 记账修正**不改跟踪行为**。
- 冒烟（服务器，GPU 0）：`A0` vs `A0h` 在 `Gull2`(237 帧) / `Car2`(74 帧) ⇒ **min_iou 1.000000、max_center_diff 0.0000 px** ⇒ **R1 仍成立**；A6 在 `Gull2` 与 `v13_rider` 片段上跑通。

### 二、全量 DTB70（70 序列 / GT 15 777，序列等权；`ms/帧` = RTX 4090 D FP32，**不是板卡**）

| 臂 | AUC | P@20 | P_Norm | 跟丢(CE) | 跟丢(含无输出) | 跳出窗 | 覆盖率 | 重捕命中率 | 假重检率 | 重捕延迟 | ms/帧 |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| A0 | 67.21 | 85.21 | 81.64 | 14.83 | 14.83 | 558 | 100% | - | - | - | 12.21 |
| A0h | 67.21 | 85.21 | 81.64 | 14.83 | 14.83 | 558 | 100% | - | - | - | 12.80 |
| A1 | 67.11 | 85.25 | 81.10 | 16.89 | 16.89 | 843 | 100% | - | - | - | 40.30 |
| A2 | 67.35 | 85.84 | 81.65 | 14.87 | 14.87 | 688 | 100% | 76.19% | 23.81% | 4.19 | 34.06 |
| A3 | 69.80 | 89.79 | 84.87 | 9.65 | 9.65 | 522 | 100% | 66.67% | 33.33% | 4.39 | 34.45 |
| A4 | 69.41 | 89.45 | 84.57 | 9.82 | 9.82 | 524 | 100% | 64.29% | 35.71% | 4.28 | 30.21 |
| A5 | 69.80 | 89.79 | 84.87 | 9.65 | **10.35** | 522 | **96.57%** | 66.67% | 33.33% | 4.39 | 31.97 |
| **A6** | **70.16** | **90.59** | **85.54** | **9.34** | 9.34 | 563 | 100% | **75.86%** | **24.14%** | 4.23 | 37.91 |

- **剔除调参集（Gull2 / Animal1 / Car2 / RcCar6）的 66 序列**：A0 68.23｜A1 67.45｜A2 67.70｜A3 **70.30**｜A4 69.90｜A5 70.30｜**A6 70.13** ⇒ 🔴 **A6 相对 A3 的全量增益主要来自 `Gull2`（A3 15.21 → A6 51.94），而 `Gull2` 属于调参集**；非调参 66 序列上 **A6 略低于 A3**。
- **判定（`judge_wave3`，机器生成）**：R1 PASS／R2 PASS／**R3 PASS（已修）**／**R4 FAIL**／R5 PASS ⇒ 一级红线仍 **FAIL**；帕累托极大集 **{A2, A3, A6}**；三级不做（业务门未定义）⇒ **仍不得当交付配置**。
- **R4 明细**：A1 退化 4 条、A2 6 条、A3 5 条、A4 7 条、**A6 5 条**（Animal2 40.46→27.61／Animal3 39.44→32.66／Kiting 76.08→68.70／Surfing04 62.90→53.56／Yacht2 82.45→64.81）；容差「<3 条」是 `docs/07` 的 🟡 待标定值，**本轮未改**。
- **退化机理**（`docs/09-A3退化序列机理表.md`，机器生成）：`Surfing04` / `Kiting` 在 **A1（只 GMC）** 就掉 ⇒ 来自 GMC；`Animal3` 在 **A2** 掉 ⇒ 来自状态机；`Animal2` 在 A1/A2 反而更好、**A3 崩** ⇒ 来自卡尔曼门控/尺度守卫；`Yacht2` = GMC 掉一部分 + A3 一次**假重捕**（recap_ok 0 / recap_false 1，ce_p95 607 px）后锁死。

### 三、5 条吊舱片段（**无 GT** ⇒ 只有 proxy；`clips_wave3`，A0 / A3 / A6）

- `v09_ir_car`：框面积 max/first **327.64× → 1.38×**（A3=A6），位移 p95 **89.20 → 5.53 px**，1 次重捕 ⇒ 明显改善。
- `v13_whitecar`：3.63× → 1.33×，1 次重捕（A3 与 A6 完全一致，检测器未触发）。
- `v13_rider`：11.09× → 1.00×（尺度冻结），但 **A3 与 A6 都是 159/180 帧 REDETECT 且 0 重捕**；A6 检测器跑 154 次、出 1231 候选、采用 265、拒绝 966，**候选类别只有 `car` / `motorcycle`，没有 `person`** ⇒ **检测器没救回小目标骑手**（域不匹配）；A6 的 coast 框位移 p95 340 px 优于 A3 的 1026 px，但 ms/帧 203.7 vs 149.1。
- `v15_rider`：1.20× → 1.21×，位移几乎不变，1 次重捕 ⇒ 基本无变化。
- `v11_suv`：A6 框面积 **3.05×**（A3 10.28× / A0 12.09×）但 **96 帧 REDETECT 且 0 重捕**（A3 有 3 次重捕），位移 p95 81.77（A3 77.47 / A0 30.91）⇒ 混合结果。
- 产物：服务器 `out/harness/clips_wave3/`；本地 `workspace/cache/gimbal-sot/harness/clips_wave3/{A0,A3,A6}/osd/`（**30 文件 md5 双侧一致**）。第二波 `clips/`（A0/A1/A3）同样已回灌并 md5 一致。

### 四、事故与教训（**必须记住**）

1. **ultra fork 中途死**：第三波 fork（`mmx-quota-router delegate --fork`）4 分钟内烧 **2.7 M token** 后**无最终消息退出**（rc=0，`Warning: no last agent message`），只留下本地未同步的三处改动（`src/gimbal_harness.py` / `scripts/harness_judge.py` / 新 `scripts/gimbal_detector_worker.py`）⇒ 主会话复核后同步，并**在冒烟里抓到 runner 的 diag fieldnames bug**（否则整轮全 FAIL）。**教训：主会话继承了百万级上下文后，fork 极易上下文耗尽；派发后必须轮询 `.last` 是否真的写出来。**
2. **两个 `spawn_agent`（Flash，`fork_turns=none`）跑偏**：一个把任务答成「沙漠 Round-1 评测」（与本任务无关），一个**没有产出任何文件** ⇒ 本轮第三波由**主会话自干**（按 AGENTS「连续跑偏 ⇒ 主线程自己干并当轮上报」）。
3. 上一轮 fork 的**越权写盘**（`skills/tracker-gatekeeper/*` + `~/.codex/skills/tracker-gatekeeper/` 部署副本）**已于 2026-12-10 回滚并复核**：md5 = git HEAD（`9cec698b…` / `07c72a43…`）、`install_project_skills.sh --check` **rc=0**、`~/.codex/skills/three-track-gatekeeper/SKILL.md` md5 `f9e30ff4…` 未触碰（见活章 §12）。

### 五、未完成 / 待拍板

- **R4 容差标定 + 业务门定义**（跟丢率 / FAR / 交付线）⇒ 没有它就只能停在二级帕累托；
- **全网格门限扫描**未做（只有受限单变量 + 1 次探索性全 70）；`gmc_downscale=2` 只在 10 序列子集上最好，**未做全 70**；
- **检测器域匹配未解决**（`v13_rider` 无 `person` 候选）⇒ 路径 C 对小目标/非 COCO 类别无效；
- **DTB70 本轮被当开发集用**（4 序列调参 + 子集扫描）⇒ 表中 AUC **不是无偏泛化估计**，需要 blind 划分才能谈「能不能上」；
- 板端导出 / 数值对齐 / 板端时延**未做**；动态模板 / 推理端倍率放大 / 双光混训**需重训**，未做；
- **未 `git add/commit/push`**（HEAD 仍 `008d204`）。

## §12（2026-12-10）· 第四波：机理修复（GMC 置信门控 / 重捕 Z0 校验）+ 业务门 + Dev/Blind 双分数

### 一、做了什么（用户 4 条拍板 → 落地）

- **决策 1**：R4 容差保持 `< 3 条`（退化 > 5 pp）**硬门禁，不放宽**；GMC 加**内点率 / 背景覆盖度 / 残差**三道置信门控（不达标 ⇒ 零位移，reject 码 4/5/6），重捕加**初始冻结模板 Z0 余弦相似度校验**（`recapture_z0_gate`）。新臂 **A7 / A8 / A9 / A10**。
- **决策 2**：三级业务门四项硬指标写进 `docs/07` §9.1（B1 跟丢 ≤10.0% / B2 假重捕·误锁 ≤3.0% / B3 框面积膨胀 A_t/A_0>3.0 ≤2.0% / B4 端侧 RK3588·Hi3519A INT8 端到端 ≤33.0 ms、外挂控制环 ≤5 ms）；可测项由 `scripts/harness_business_gate.py` 机器判定。
- **决策 3**：**越权写盘已回滚**（`skills/tracker-gatekeeper/{SKILL.md,agents/openai.yaml}` md5 = git HEAD `9cec698b…` / `07c72a43…`；`bash skills/install_project_skills.sh --check` **rc=0**；`~/.codex/skills/three-track-gatekeeper/SKILL.md` md5 `f9e30ff4…` **前后一致、未触碰**）。
- **决策 4**：**A6（通用 COCO `yolov8s`）退役**，回退 A3 架构；替换须业务自训检测器 + ① 类别一致性锁（`recapture_class_lock`）② Z0 相似度门。
- **Dev / Blind 协议**：DTB70 冻结为 **Dev**；**UAV123 = Blind**（`scripts/prepare_uav123_blind.py` 机器盘点：上游清单 123 条 → **实际 71 条**、58 262 帧、GT 行 58 262、**GT NaN 692 帧**；NaN 帧用 `harness_metrics.py --gt-nan-policy exclude` 从分母剔除）。**Blind 只报泛化，不得用于选臂 / 调门限**。
- 判据唯一真值 = `docs/07`（§8 实现层修正记录 + §9 业务门 / Dev-Blind 协议 / A6 退役 / R4 处置，**跑前落盘**）；报告由 `scripts/harness_wave4_report.py` **现场生成**。

### 二、Dev（DTB70）全量指标

| 臂 | 序列 | AUC | P@20 | P_Norm | 跟丢(CE) | 跟丢(含无输出) | 跳出窗 | 覆盖率 | 重捕命中 | ms/帧 |
|---|---|---|---|---|---|---|---|---|---|---|
| A0 | 70 | 67.21 | 85.21 | 81.64 | 14.83 | 14.83 | 558 | 100.00 | - | 12.28 |
| A0h | 70 | 67.21 | 85.21 | 81.64 | 14.83 | 14.83 | 558 | 100.00 | - | 12.90 |
| A1 | 70 | 67.11 | 85.25 | 81.10 | 16.89 | 16.89 | 843 | 100.00 | - | 40.02 |
| A2 | 70 | 67.35 | 85.84 | 81.65 | 14.87 | 14.87 | 688 | 100.00 | 76.19 | 33.67 |
| A3 | 70 | 69.80 | 89.79 | 84.87 | 9.65 | 9.65 | 522 | 100.00 | 66.67 | 34.47 |
| A4 | 70 | 69.41 | 89.45 | 84.57 | 9.82 | 9.82 | 524 | 100.00 | 64.29 | 30.25 |
| A5 | 70 | 69.80 | 89.79 | 84.87 | 9.65 | 10.35 | 522 | 96.57 | 66.67 | 31.79 |
| A6 | 70 | 70.16 | 90.59 | 85.54 | 9.34 | 9.34 | 563 | 100.00 | 75.86 | 38.57 |
| A7 | 70 | 69.33 | 88.58 | 84.04 | 10.70 | 10.70 | 628 | 100.00 | 53.85 | 37.47 |
| A8 | 70 | 69.80 | 89.79 | 84.87 | 9.65 | 9.65 | 522 | 100.00 | 66.67 | 36.92 |
| A9 | 70 | 69.33 | 88.58 | 84.04 | 10.70 | 10.70 | 628 | 100.00 | 53.85 | 37.87 |
| A10 | 70 | 68.57 | 87.88 | 83.06 | 11.33 | 11.33 | 1067 | 100.00 | 39.13 | 20.19 |

> `ms/帧` = **服务器 RTX 4090 D FP32**，**不是板卡**；板端时延（B4）未测。

### 三、判定（`judge_wave4`，机器生成）

#### 3.1 一级红线 R1–R5 + R4 明细

- 一级红线：**FAIL** → R4 不退化：存在臂低于 baseline 或退化序列过多
- 帕累托极大集：A2, A3, A6, A8
- R1 不改模型：**PASS**
- R2 产物格式：**PASS**
- R3 判据取数：**PASS**
- R4 不退化：**FAIL**
- R5 覆盖率诚实：**PASS**

| 臂 | AUC | Δ vs A0 (pp) | 退化序列数 | 结果 |
|---|---|---|---|---|
| A0h | 67.21 | 0.00 | 0 | PASS |
| A1 | 67.11 | -0.10 | 4 | FAIL |
| A2 | 67.35 | 0.14 | 6 | FAIL |
| A3 | 69.80 | 2.59 | 5 | FAIL |
| A4 | 69.41 | 2.20 | 7 | FAIL |
| A5 | - | - | - | 跳过（coverage<1） |
| A6 | 70.16 | 2.95 | 5 | FAIL |
| A7 | 69.33 | 2.13 | 7 | FAIL |
| A8 | 69.80 | 2.59 | 5 | FAIL |
| A9 | 69.33 | 2.13 | 7 | FAIL |
| A10 | 68.57 | 1.36 | 8 | FAIL |

- **A1** 退化：Horse2 67.88→48.75；RcCar4 65.66→20.98；Surfing04 62.9→54.85；Yacht2 82.45→74.56
- **A2** 退化：Animal3 39.44→30.9；Car6 71.99→64.87；Horse1 26.17→15.18；Horse2 67.88→48.75；Motor2 59.31→52.52；Surfing04 62.9→54.85
- **A3** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Yacht2 82.45→63.48
- **A4** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Horse2 67.88→58.99；Kiting 76.08→68.7；Motor1 74.73→64.04；Surfing04 62.9→53.56；Yacht2 82.45→67.12
- **A6** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Yacht2 82.45→64.81
- **A7** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Horse1 26.17→17.67；Kiting 76.08→68.7；Surfing04 62.9→55.09；Surfing06 77.13→66.89；Surfing12 27.41→20.42
- **A8** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Yacht2 82.45→63.48
- **A9** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Horse1 26.17→17.67；Kiting 76.08→68.7；Surfing04 62.9→55.09；Surfing06 77.13→66.89；Surfing12 27.41→20.42
- **A10** 退化：Animal2 40.46→30.71；Car6 71.99→62.9；Horse1 26.17→21.09；Kiting 76.08→69.95；Motor1 74.73→67.22；Surfing04 62.9→41.14；Surfing06 77.13→67.34；Surfing12 27.41→15.34

> R3 记账说明：以下臂的 diag 缺 state_used 列，但**未发现任何违规帧**（A0/A0h/A1 的 factor 恒 4.0；A4 已声明 dynamic_factor_on_zoom）⇒ 其 R3 判定不受记账 bug 影响：A0, A0h, A1, A4
> 三级（同基准效用）**不做**：本工程业务门（跟丢率 / FAR / 交付线）尚未定义。

### 四、业务门（Dev，可测项 B1–B3；B4 板端未测）

| 臂 | B1 跟丢 ≤10% | B2 误锁 ≤3% | B3 面积膨胀 ≤2% | B4 板端 ≤33ms | 判定 |
|---|---|---|---|---|---|
| A0 | 14.83% FAIL | 10.26% FAIL | 15.05% FAIL | 未测 | FAIL |
| A0h | 14.83% FAIL | 10.26% FAIL | 15.05% FAIL | 未测 | FAIL |
| A1 | 16.89% FAIL | 11.87% FAIL | 15.67% FAIL | 未测 | FAIL |
| A2 | 14.87% FAIL | 8.86% FAIL | 13.56% FAIL | 未测 | FAIL |
| A3 | 9.65% PASS | 3.52% FAIL | 11.55% FAIL | 未测 | FAIL |
| A4 | 9.82% PASS | 3.45% FAIL | 11.19% FAIL | 未测 | FAIL |
| A5 | 10.35% FAIL | 3.52% FAIL | 11.24% FAIL | 未测 | FAIL |
| A6 | 9.34% PASS | 4.06% FAIL | 10.93% FAIL | 未测 | FAIL |
| A7 | 10.70% FAIL | 3.97% FAIL | 11.45% FAIL | 未测 | FAIL |
| A8 | 9.65% PASS | 3.52% FAIL | 11.55% FAIL | 未测 | FAIL |
| A9 | 10.70% FAIL | 3.97% FAIL | 11.45% FAIL | 未测 | FAIL |
| A10 | 11.33% FAIL | 2.73% PASS | 11.12% FAIL | 未测 | FAIL |

### 五、Blind（UAV123 子集）

| 臂 | 序列 | AUC | P@20 | P_Norm | 跟丢(CE) | 跟丢(含无输出) | 跳出窗 | 覆盖率 | 重捕命中 | ms/帧 |
|---|---|---|---|---|---|---|---|---|---|---|
| A0 | 71 | 66.36 | 83.10 | 79.13 | 12.40 | 12.40 | 4245 | 100.00 | - | 12.16 |
| A0h | 71 | 66.36 | 83.10 | 79.13 | 12.40 | 12.40 | 4245 | 100.00 | - | 11.50 |
| A3 | 71 | 65.58 | 81.81 | 78.63 | 12.94 | 12.94 | 6067 | 100.00 | 37.84 | 44.39 |
| A9 | 71 | 66.40 | 83.14 | 79.48 | 12.32 | 12.32 | 5638 | 100.00 | 37.84 | 42.60 |

> `ms/帧` = **服务器 RTX 4090 D FP32**，**不是板卡**；板端时延（B4）未测。

#### 5.1 机器判定（`judge_blind`）

- 一级红线：**FAIL** → R4 不退化：存在臂低于 baseline 或退化序列过多
- 帕累托极大集：A0, A0h, A9
- R1 不改模型：**PASS**
- R2 产物格式：**PASS**
- R3 判据取数：**PASS**
- R4 不退化：**FAIL**
- R5 覆盖率诚实：**PASS**

| 臂 | AUC | Δ vs A0 (pp) | 退化序列数 | 结果 |
|---|---|---|---|---|
| A0h | 66.36 | 0.00 | 0 | PASS |
| A3 | 65.58 | -0.78 | 7 | FAIL |
| A9 | 66.40 | 0.03 | 7 | FAIL |

- **A3** 退化：uav_car3 54.45→18.26；uav_person10 85.41→23.87；uav_person16 28.7→11.68；uav_person21 28.26→22.07；uav_person9 79.84→68.49；uav_uav4 42.28→6.88；uav_uav6 56.41→0.92
- **A9** 退化：uav_car3 54.45→18.26；uav_person10 85.41→23.87；uav_person16 28.7→11.68；uav_person21 28.26→22.07；uav_person9 79.84→68.49；uav_uav4 42.28→5.43；uav_uav6 56.41→37.96

> 三级（同基准效用）**不做**：本工程业务门（跟丢率 / FAR / 交付线）尚未定义。

### 六、机理诊断（`scripts/harness_gate_calib.py` → `docs/12`，全量 diag 聚合）

- **A7**：序列 70 条 / 帧 15777；GMC 被拒帧 1553（9.84%）；reject 码分布 `{'0': 14224, '4': 794, '5': 757, '6': 1, '7': 1}`；z0_veto 帧 0；recaptured 帧 24
- **A7**：`gmc_inlier_ratio`：p1=0.162 / p5=0.347 / p10=0.457 / p25=0.650 / p50=0.852 / p75=0.980 / p90=1.000 / p95=1.000 / p99=1.000
- **A7**：`gmc_residual`：p1=0.010 / p5=0.133 / p10=0.182 / p25=0.384 / p50=0.784 / p75=1.151 / p90=1.390 / p95=1.500 / p99=1.686
- **A7**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A7**：`z0_sim`（n=0）：-
- **A8**：序列 70 条 / 帧 15777；GMC 被拒帧 1（0.01%）；reject 码分布 `{'0': 15776, '7': 1}`；z0_veto 帧 0；recaptured 帧 28
- **A8**：`gmc_inlier_ratio`：p1=0.162 / p5=0.347 / p10=0.457 / p25=0.650 / p50=0.852 / p75=0.980 / p90=1.000 / p95=1.000 / p99=1.000
- **A8**：`gmc_residual`：p1=0.010 / p5=0.133 / p10=0.182 / p25=0.384 / p50=0.784 / p75=1.151 / p90=1.390 / p95=1.500 / p99=1.686
- **A8**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A8**：`z0_sim`（n=538）：p1=0.706 / p5=0.764 / p10=0.802 / p25=0.838 / p50=0.872 / p75=0.901 / p90=0.922 / p95=0.930 / p99=0.936
- **A9**：序列 70 条 / 帧 15777；GMC 被拒帧 1553（9.84%）；reject 码分布 `{'0': 14224, '4': 794, '5': 757, '6': 1, '7': 1}`；z0_veto 帧 0；recaptured 帧 24
- **A9**：`gmc_inlier_ratio`：p1=0.162 / p5=0.347 / p10=0.457 / p25=0.650 / p50=0.852 / p75=0.980 / p90=1.000 / p95=1.000 / p99=1.000
- **A9**：`gmc_residual`：p1=0.010 / p5=0.133 / p10=0.182 / p25=0.384 / p50=0.784 / p75=1.151 / p90=1.390 / p95=1.500 / p99=1.686
- **A9**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A9**：`z0_sim`（n=608）：p1=0.798 / p5=0.807 / p10=0.818 / p25=0.850 / p50=0.871 / p75=0.898 / p90=0.919 / p95=0.929 / p99=0.934

### 七、否定性结论（必须一起读）

- **GMC 置信门控修好了 `Yacht2`，但新增 `Horse1` / `Surfing06` / `Surfing12` 退化** ⇒ 净退化序列 **5 → 7**（A7/A9）；且 `Surfing04` / `Kiting` / `Animal2` / `Animal3` 上**被拒帧占比 0.00%** ⇒ 置信门控**抓不住「统计量过关但运动估计是错的」**这类序列。
- **重捕 Z0 校验在 `recapture_z0_sim_thr = 0.50` 下是 no-op**（实测 z0_sim 区间高于门限、z0_veto 帧 = 0 ⇒ **A8 与 A3 逐位相同**）⇒ 必须先标定门限。
- **160×90 光流（A10）明显更差** ⇒ 「靠降分辨率光流把控制环压进 5 ms」在本管线**不成立**；端侧预算需要硬件光流 / 陀螺前馈（无 IMU）或换 GMC 公式。
- **A6 的全量增益主要来自调参集 `Gull2`**（非调参 66 序列上 A6 < A3）⇒ 通用 COCO 检测器**域失配**，已退役。
- **业务门**：Dev 上 B1 有臂通过，但 **B3 无臂通过**；**B4 板端未测 ⇒ 业务门不完整 ⇒ 任何臂都不得当交付配置**。

### 八、事故与教训

- **ultra fork 中途死**（上一轮 4 分钟烧 2.7 M token、无最终消息）⇒ 本轮**不派 ultra fork**；两个 Flash `spawn_agent` 跑偏 ⇒ 结论一律由主会话复核。
- 本轮 `spawn_agent` 仍出现跑偏（自行派生与任务无关的审计子代理）⇒ 已中断，**主会话自读产物**；子代理结论**未采信**。
- 🔴 教训：**开子代理前必须先量 `uptime; free -m`**（`rules.md` §八）——本轮有一处先派后量，已自报。

### 九、产物与复现命令

- 服务器：`/mnt/data/siping/gimbal_sot/out/harness/{A0..A10}/`、`out/harness/judge_wave4/`、`out/harness_blind/{A0,A0h,A3,A9}/`、`out/harness_blind/judge_blind/`、`out/gate_calib.md`、`out/wave4_report.md`；执行机 = 服务器 `192.168.99.40:32222`，conda env **`track`**。
- 本地回灌：`workspace/cache/gimbal-sot/harness/{arms,judge_wave4}/` + `gate_calib.md`（**161 个 metrics/business_gate/done.flag 文件 md5 双侧 0 不一致**）。
- 报告：`docs/11-第四波-机理修复与业务门与Blind.md`（机器生成）、`docs/12-门限标定诊断.md`（机器生成）。
- 复现：`bash harness_run_arm.sh <ARM> <GPU>`；`python harness_judge.py --root ../out/harness --arms <...> --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 --out ../out/harness/judge_wave4`；`python harness_wave4_report.py --dev-root ... --blind-root ... --dev-judge ... --blind-judge ... --out ...`；`python harness_gate_calib.py --root ../out/harness --arms A7,A8,A9 --judge ... --out ...`。

### 十、未完成 / 待拍板

- **R4 仍未过**（第四波所有臂退化序列 ≥ 5 条）⇒ 仍不得当交付配置；
- **B4 板端未测**（未导出、未上板）；**B2 为代理口径**（「与独立目标碰撞」不可测，需多目标标注）；
- **Blind 只有 71 / 123 条**（52 条缺帧目录）⇒ 泛化估计有覆盖缺口；
- 动态模板 / 推理端倍率放大 / 双光混训**需重训**，未做；**未 `git add / commit / push`**（HEAD 仍 `008d204`）。

## §13（2026-12-10）· 第五波：GMC 目标框排除（A11/A12）+ 单变量门限扫描

### 一、动机与机理（判据 `docs/07` §10 **跑前落盘**）

- 第四波诊断：A7 的置信门控在 `Surfing04` / `Kiting` / `Animal2` / `Animal3` 上**被拒帧占比 0.00%** ⇒ 存在「统计量过关、但运动估计是错的」序列；同时门控把 GMC 关得太狠 ⇒ 新增 3 条退化。
- 机理改动（**只改 harness，不改上游、不改任何门限**）：`GlobalMotionCompensator.estimate(prev, cur, exclude_box)` 在 `gmc_exclude_target=True` 时**剔除上一帧目标框（外扩 `gmc_exclude_margin`）内的角点**，只用背景角点估计 `H_{t-1→t}`；剔除后角点不足 ⇒ 零位移（新增 reject 码 `8`）；新 diag 列 `gmc_excl`。
- 新臂：**A11 = A3 + 目标框排除**（与 A3 单变量）；**A12 = A3 + 目标框排除 + 置信门控 + Z0 门**（与 A9 单变量）。
- 合成数据自检（真值 `(6.0, -3.0)`，前景反向运动）：不排除 `(5.61, -2.25)` / 内点率 0.321 / 残差 1.565；**排除后 `(6.00, -3.06)` / 0.947 / 0.114**；整框排除 ⇒ `reject=8`。

### 二、Dev（DTB70）结果

| 臂 | 序列 | AUC | P@20 | P_Norm | 跟丢(CE) | 跟丢(含无输出) | 跳出窗 | 覆盖率 | 重捕命中 | ms/帧 |
|---|---|---|---|---|---|---|---|---|---|---|
| A0 | 70 | 67.21 | 85.21 | 81.64 | 14.83 | 14.83 | 558 | 100.00 | - | 12.28 |
| A0h | 70 | 67.21 | 85.21 | 81.64 | 14.83 | 14.83 | 558 | 100.00 | - | 12.90 |
| A1 | 70 | 67.11 | 85.25 | 81.10 | 16.89 | 16.89 | 843 | 100.00 | - | 40.02 |
| A2 | 70 | 67.35 | 85.84 | 81.65 | 14.87 | 14.87 | 688 | 100.00 | 76.19 | 33.67 |
| A3 | 70 | 69.80 | 89.79 | 84.87 | 9.65 | 9.65 | 522 | 100.00 | 66.67 | 34.47 |
| A4 | 70 | 69.41 | 89.45 | 84.57 | 9.82 | 9.82 | 524 | 100.00 | 64.29 | 30.25 |
| A5 | 70 | 69.80 | 89.79 | 84.87 | 9.65 | 10.35 | 522 | 96.57 | 66.67 | 31.79 |
| A6 | 70 | 70.16 | 90.59 | 85.54 | 9.34 | 9.34 | 563 | 100.00 | 75.86 | 38.57 |
| A7 | 70 | 69.33 | 88.58 | 84.04 | 10.70 | 10.70 | 628 | 100.00 | 53.85 | 37.47 |
| A8 | 70 | 69.80 | 89.79 | 84.87 | 9.65 | 9.65 | 522 | 100.00 | 66.67 | 36.92 |
| A9 | 70 | 69.33 | 88.58 | 84.04 | 10.70 | 10.70 | 628 | 100.00 | 53.85 | 37.87 |
| A10 | 70 | 68.57 | 87.88 | 83.06 | 11.33 | 11.33 | 1067 | 100.00 | 39.13 | 20.19 |
| A11 | 70 | 68.77 | 88.10 | 83.31 | 11.45 | 11.45 | 1015 | 100.00 | 50.00 | 39.03 |
| A12 | 70 | 68.12 | 87.10 | 82.51 | 13.10 | 13.10 | 1243 | 100.00 | 44.83 | 39.66 |
| S1 | 70 | 69.41 | 88.57 | 84.03 | 10.70 | 10.70 | 617 | 100.00 | 54.17 | 37.85 |
| S2 | 70 | 69.74 | 89.75 | 84.87 | 9.63 | 9.63 | 491 | 100.00 | 60.71 | 37.27 |
| S4 | 70 | 69.80 | 89.79 | 84.87 | 9.65 | 9.65 | 522 | 100.00 | 66.67 | 52.86 |
| S5 | 70 | 68.15 | 87.12 | 82.51 | 13.05 | 13.05 | 957 | 100.00 | 44.83 | 52.92 |
| S6 | 70 | 68.77 | 88.10 | 83.31 | 11.45 | 11.45 | 1015 | 100.00 | 50.00 | 39.76 |
| S7 | 70 | 68.43 | 87.36 | 82.74 | 11.95 | 11.95 | 982 | 100.00 | 51.52 | 38.73 |
| V1 | 70 | 68.38 | 87.48 | 82.83 | 12.73 | 12.73 | 1192 | 100.00 | 46.15 | 46.72 |
| V2 | 70 | 69.05 | 88.41 | 83.63 | 10.93 | 10.93 | 937 | 100.00 | 51.85 | 53.98 |
| V3 | 70 | 68.91 | 88.74 | 83.72 | 10.98 | 10.98 | 657 | 100.00 | 53.85 | 63.77 |
| V4 | 70 | 68.62 | 87.55 | 82.80 | 12.00 | 12.00 | 1087 | 100.00 | 53.33 | 56.13 |
| V5 | 70 | 69.45 | 88.99 | 84.15 | 10.59 | 10.59 | 484 | 100.00 | 38.46 | 53.50 |
| V6 | 70 | 69.65 | 89.14 | 84.36 | 10.27 | 10.27 | 409 | 100.00 | 52.63 | 39.83 |
| V7 | 70 | 69.38 | 88.67 | 84.04 | 10.67 | 10.67 | 588 | 100.00 | 50.00 | 49.35 |
| V8 | 70 | 68.80 | 88.12 | 83.32 | 11.40 | 11.40 | 729 | 100.00 | 50.00 | 49.76 |
| X1 | 70 | 68.46 | 87.23 | 82.57 | 12.86 | 12.86 | 641 | 100.00 | 50.00 | 51.79 |
| X2 | 70 | 68.10 | 86.94 | 82.67 | 12.25 | 12.25 | 936 | 100.00 | 72.00 | 49.49 |
| X3 | 70 | 68.28 | 87.41 | 82.74 | 12.10 | 12.10 | 979 | 100.00 | 61.29 | 46.39 |
| W1 | 70 | 69.78 | 89.13 | 84.43 | 10.26 | 10.26 | 364 | 100.00 | 50.00 | 46.12 |
| W4 | 70 | 68.90 | 87.99 | 83.41 | 12.31 | 12.31 | 502 | 100.00 | 36.36 | 53.15 |
| W5 | 70 | 68.88 | 87.85 | 83.33 | 12.75 | 12.75 | 533 | 100.00 | 40.00 | 47.13 |
| W6 | 70 | 68.68 | 87.50 | 83.05 | 12.83 | 12.83 | 570 | 100.00 | 50.00 | 45.25 |
| W7 | 70 | 69.07 | 88.27 | 83.57 | 11.66 | 11.66 | 449 | 100.00 | 36.36 | 42.51 |
| Y1 | 70 | 68.91 | 88.06 | 83.40 | 12.32 | 12.32 | 552 | 100.00 | 36.36 | 47.41 |
| Y2 | 70 | 68.94 | 87.73 | 83.44 | 11.79 | 11.79 | 409 | 100.00 | 22.22 | 47.77 |
| Y3 | 70 | 68.55 | 88.14 | 83.23 | 13.37 | 13.37 | 826 | 100.00 | 14.29 | 48.17 |
| Y4 | 70 | 68.95 | 87.98 | 83.33 | 12.84 | 12.84 | 556 | 100.00 | 54.55 | 46.20 |

> `ms/帧` = **服务器 RTX 4090 D FP32**，**不是板卡**；板端时延（B4）未测。

### 三、判定（`judge_wave5`，机器生成）

#### 3.1 一级红线 R1–R5 + R4 明细

- 一级红线：**FAIL** → R4 不退化：存在臂低于 baseline 或退化序列过多
- 帕累托极大集：A2, A3, A6, A8, S2, S4, V6, W1
- R1 不改模型：**PASS**
- R2 产物格式：**PASS**
- R3 判据取数：**PASS**
- R4 不退化：**FAIL**
- R5 覆盖率诚实：**PASS**

| 臂 | AUC | Δ vs A0 (pp) | 退化序列数 | 结果 |
|---|---|---|---|---|
| A0h | 67.21 | 0.00 | 0 | PASS |
| A1 | 67.11 | -0.10 | 4 | FAIL |
| A2 | 67.35 | 0.14 | 6 | FAIL |
| A3 | 69.80 | 2.59 | 5 | FAIL |
| A4 | 69.41 | 2.20 | 7 | FAIL |
| A5 | - | - | - | 跳过（coverage<1） |
| A6 | 70.16 | 2.95 | 5 | FAIL |
| A7 | 69.33 | 2.13 | 7 | FAIL |
| A8 | 69.80 | 2.59 | 5 | FAIL |
| A9 | 69.33 | 2.13 | 7 | FAIL |
| A10 | 68.57 | 1.36 | 8 | FAIL |
| A11 | 68.77 | 1.56 | 6 | FAIL |
| A12 | 68.12 | 0.91 | 6 | FAIL |
| S1 | 69.41 | 2.20 | 7 | FAIL |
| S2 | 69.74 | 2.53 | 5 | FAIL |
| S4 | 69.80 | 2.59 | 5 | FAIL |
| S5 | 68.15 | 0.94 | 6 | FAIL |
| S6 | 68.77 | 1.56 | 6 | FAIL |
| S7 | 68.43 | 1.23 | 9 | FAIL |
| V1 | 68.38 | 1.17 | 5 | FAIL |
| V2 | 69.05 | 1.84 | 5 | FAIL |
| V3 | 68.91 | 1.70 | 6 | FAIL |
| V4 | 68.62 | 1.41 | 8 | FAIL |
| V5 | 69.45 | 2.24 | 4 | FAIL |
| V6 | 69.65 | 2.44 | 4 | FAIL |
| V7 | 69.38 | 2.17 | 5 | FAIL |
| V8 | 68.80 | 1.60 | 6 | FAIL |
| X1 | 68.46 | 1.25 | 9 | FAIL |
| X2 | 68.10 | 0.89 | 9 | FAIL |
| X3 | 68.28 | 1.08 | 7 | FAIL |
| W1 | 69.78 | 2.58 | 4 | FAIL |
| W4 | 68.90 | 1.69 | 4 | FAIL |
| W5 | 68.88 | 1.67 | 4 | FAIL |
| W6 | 68.68 | 1.47 | 4 | FAIL |
| W7 | 69.07 | 1.86 | 3 | FAIL |
| Y1 | 68.91 | 1.71 | 3 | FAIL |
| Y2 | 68.94 | 1.73 | 3 | FAIL |
| Y3 | 68.55 | 1.35 | 5 | FAIL |
| Y4 | 68.95 | 1.74 | 4 | FAIL |

- **A1** 退化：Horse2 67.88→48.75；RcCar4 65.66→20.98；Surfing04 62.9→54.85；Yacht2 82.45→74.56
- **A2** 退化：Animal3 39.44→30.9；Car6 71.99→64.87；Horse1 26.17→15.18；Horse2 67.88→48.75；Motor2 59.31→52.52；Surfing04 62.9→54.85
- **A3** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Yacht2 82.45→63.48
- **A4** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Horse2 67.88→58.99；Kiting 76.08→68.7；Motor1 74.73→64.04；Surfing04 62.9→53.56；Yacht2 82.45→67.12
- **A6** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Yacht2 82.45→64.81
- **A7** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Horse1 26.17→17.67；Kiting 76.08→68.7；Surfing04 62.9→55.09；Surfing06 77.13→66.89；Surfing12 27.41→20.42
- **A8** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Yacht2 82.45→63.48
- **A9** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Horse1 26.17→17.67；Kiting 76.08→68.7；Surfing04 62.9→55.09；Surfing06 77.13→66.89；Surfing12 27.41→20.42
- **A10** 退化：Animal2 40.46→30.71；Car6 71.99→62.9；Horse1 26.17→21.09；Kiting 76.08→69.95；Motor1 74.73→67.22；Surfing04 62.9→41.14；Surfing06 77.13→67.34；Surfing12 27.41→15.34
- **A11** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；Motor1 74.73→68.5；Surfing04 62.9→48.58；Surfing12 27.41→18.62；Yacht2 82.45→66.93
- **A12** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；ChasingDrones 74.44→55.84；Surfing04 62.9→48.88；Surfing06 77.13→70.62；Surfing12 27.41→18.62
- **S1** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Horse1 26.17→17.67；Kiting 76.08→68.7；Surfing04 62.9→55.09；Surfing06 77.13→66.89；Surfing12 27.41→20.42
- **S2** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Surfing06 77.13→67.52
- **S4** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Yacht2 82.45→63.48
- **S5** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；ChasingDrones 74.44→55.84；Surfing04 62.9→48.88；Surfing06 77.13→70.62；Surfing12 27.41→18.62
- **S6** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；Motor1 74.73→68.5；Surfing04 62.9→48.58；Surfing12 27.41→18.62；Yacht2 82.45→66.93
- **S7** 退化：Animal2 40.46→26.72；Animal3 39.44→33.9；Horse1 26.17→17.99；Motor2 59.31→40.62；RcCar4 65.66→58.67；Surfing04 62.9→48.95；Surfing06 77.13→71.16；Surfing12 27.41→20.39；Yacht2 82.45→67.05
- **V1** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；Surfing04 62.9→48.88；Surfing06 77.13→70.62；Surfing12 27.41→18.62
- **V2** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；Surfing04 62.9→48.58；Surfing06 77.13→71.16；Surfing12 27.41→18.62
- **V3** 退化：Animal2 40.46→27.1；Car6 71.99→65.32；Horse1 26.17→17.55；Kiting 76.08→68.66；Surfing04 62.9→48.88；Surfing06 77.13→70.66
- **V4** 退化：Animal2 40.46→28.89；Car6 71.99→56.92；ChasingDrones 74.44→55.19；Horse1 26.17→18.02；Kiting 76.08→69.66；Surfing04 62.9→55.55；Surfing06 77.13→70.53；Surfing12 27.41→21.48
- **V5** 退化：Animal2 40.46→31.9；ChasingDrones 74.44→55.84；Surfing04 62.9→48.88；Surfing06 77.13→68.46
- **V6** 退化：Animal2 40.46→27.2；Animal3 39.44→23.33；Kiting 76.08→68.33；Surfing04 62.9→54.25
- **V7** 退化：Animal2 40.46→28.25；Motor2 59.31→51.19；Surfing04 62.9→55.76；Surfing06 77.13→70.89；Surfing12 27.41→19.51
- **V8** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；Motor1 74.73→68.5；Surfing04 62.9→48.58；Surfing12 27.41→18.62；Yacht2 82.45→66.93
- **X1** 退化：Animal2 40.46→29.15；Animal3 39.44→24.72；Animal4 23.78→16.85；Car6 71.99→58.24；Horse1 26.17→16.68；Kiting 76.08→68.96；Motor2 59.31→51.96；Surfing04 62.9→54.82；Yacht2 82.45→66.49
- **X2** 退化：Animal2 40.46→26.91；Animal3 39.44→31.99；Horse1 26.17→16.49；Horse2 67.88→49.47；Kiting 76.08→70.8；Surfing04 62.9→53.56；Surfing06 77.13→65.59；Surfing12 27.41→18.2；Yacht2 82.45→67.03
- **X3** 退化：Animal2 40.46→26.94；Car6 71.99→57.83；Horse1 26.17→16.87；Kiting 76.08→70.14；Surfing04 62.9→52.05；Surfing12 27.41→19.19；Yacht2 82.45→60.25
- **W1** 退化：Animal2 40.46→27.2；Animal3 39.44→23.33；Kiting 76.08→68.33；Surfing04 62.9→54.25
- **W4** 退化：Animal2 40.46→30.17；Animal3 39.44→23.33；Kiting 76.08→68.33；Surfing04 62.9→54.25
- **W5** 退化：Animal2 40.46→30.17；Animal3 39.44→23.33；Kiting 76.08→68.33；Surfing04 62.9→54.25
- **W6** 退化：Animal2 40.46→30.17；Animal3 39.44→23.33；Kiting 76.08→68.33；Surfing04 62.9→54.37
- **W7** 退化：Animal2 40.46→29.27；Car6 71.99→63.67；Surfing04 62.9→55.09
- **Y1** 退化：Animal2 40.46→29.27；Car6 71.99→63.67；Surfing04 62.9→55.09
- **Y2** 退化：Animal2 40.46→29.27；Surfing03 61.38→51.65；Surfing04 62.9→49.34
- **Y3** 退化：Animal2 40.46→32.92；Animal4 23.78→17.76；Car6 71.99→65.84；RcCar4 65.66→40.47；Surfing04 62.9→54.79
- **Y4** 退化：Animal3 39.44→23.96；Car6 71.99→64.42；Kiting 76.08→68.44；Surfing04 62.9→53.1

> R3 记账说明：以下臂的 diag 缺 state_used 列，但**未发现任何违规帧**（A0/A0h/A1 的 factor 恒 4.0；A4 已声明 dynamic_factor_on_zoom）⇒ 其 R3 判定不受记账 bug 影响：A0, A0h, A1, A4
> 三级（同基准效用）**不做**：本工程业务门（跟丢率 / FAR / 交付线）尚未定义。

### 四、业务门（Dev）

| 臂 | B1 跟丢 ≤10% | B2 误锁 ≤3% | B3 面积膨胀 ≤2% | B4 板端 ≤33ms | 判定 |
|---|---|---|---|---|---|
| A0 | 14.83% FAIL | 10.26% FAIL | 15.05% FAIL | 未测 | FAIL |
| A0h | 14.83% FAIL | 10.26% FAIL | 15.05% FAIL | 未测 | FAIL |
| A1 | 16.89% FAIL | 11.87% FAIL | 15.67% FAIL | 未测 | FAIL |
| A2 | 14.87% FAIL | 8.86% FAIL | 13.56% FAIL | 未测 | FAIL |
| A3 | 9.65% PASS | 3.52% FAIL | 11.55% FAIL | 未测 | FAIL |
| A4 | 9.82% PASS | 3.45% FAIL | 11.19% FAIL | 未测 | FAIL |
| A5 | 10.35% FAIL | 3.52% FAIL | 11.24% FAIL | 未测 | FAIL |
| A6 | 9.34% PASS | 4.06% FAIL | 10.93% FAIL | 未测 | FAIL |
| A7 | 10.70% FAIL | 3.97% FAIL | 11.45% FAIL | 未测 | FAIL |
| A8 | 9.65% PASS | 3.52% FAIL | 11.55% FAIL | 未测 | FAIL |
| A9 | 10.70% FAIL | 3.97% FAIL | 11.45% FAIL | 未测 | FAIL |
| A10 | 11.33% FAIL | 2.73% PASS | 11.12% FAIL | 未测 | FAIL |
| A11 | 11.45% FAIL | 3.26% FAIL | 10.88% FAIL | 未测 | FAIL |
| A12 | 13.10% FAIL | 3.28% FAIL | 10.96% FAIL | 未测 | FAIL |
| S1 | 10.70% FAIL | 4.06% FAIL | 11.38% FAIL | 未测 | FAIL |
| S2 | 9.63% PASS | 3.71% FAIL | 11.54% FAIL | 未测 | FAIL |
| S4 | 9.65% PASS | 3.52% FAIL | 11.55% FAIL | 未测 | FAIL |
| S5 | 13.05% FAIL | 4.11% FAIL | 11.12% FAIL | 未测 | FAIL |
| S6 | 11.45% FAIL | 3.26% FAIL | 10.88% FAIL | 未测 | FAIL |
| S7 | 11.95% FAIL | 3.18% FAIL | 10.90% FAIL | 未测 | FAIL |
| V1 | 12.73% FAIL | 3.30% FAIL | 10.97% FAIL | 未测 | FAIL |
| V2 | 10.93% FAIL | 3.09% FAIL | 10.89% FAIL | 未测 | FAIL |
| V3 | 10.98% FAIL | 4.61% FAIL | 11.26% FAIL | 未测 | FAIL |
| V4 | 12.00% FAIL | 2.86% PASS | 10.65% FAIL | 未测 | FAIL |
| V5 | 10.59% FAIL | 4.02% FAIL | 11.62% FAIL | 未测 | FAIL |
| V6 | 10.27% FAIL | 3.78% FAIL | 12.58% FAIL | 未测 | FAIL |
| V7 | 10.67% FAIL | 3.19% FAIL | 11.48% FAIL | 未测 | FAIL |
| V8 | 11.40% FAIL | 4.09% FAIL | 11.05% FAIL | 未测 | FAIL |
| X1 | 12.86% FAIL | 5.08% FAIL | 13.54% FAIL | 未测 | FAIL |
| X2 | 12.25% FAIL | 6.73% FAIL | 11.49% FAIL | 未测 | FAIL |
| X3 | 12.10% FAIL | 5.89% FAIL | 10.91% FAIL | 未测 | FAIL |
| W1 | 10.26% FAIL | 3.46% FAIL | 12.60% FAIL | 未测 | FAIL |
| W4 | 12.31% FAIL | 5.50% FAIL | 13.53% FAIL | 未测 | FAIL |
| W5 | 12.75% FAIL | 5.73% FAIL | 13.55% FAIL | 未测 | FAIL |
| W6 | 12.83% FAIL | 5.85% FAIL | 13.70% FAIL | 未测 | FAIL |
| W7 | 11.66% FAIL | 4.97% FAIL | 14.83% FAIL | 未测 | FAIL |
| Y1 | 12.32% FAIL | 5.65% FAIL | 14.84% FAIL | 未测 | FAIL |
| Y2 | 11.79% FAIL | 4.87% FAIL | 15.40% FAIL | 未测 | FAIL |
| Y3 | 13.37% FAIL | 5.83% FAIL | 13.13% FAIL | 未测 | FAIL |
| Y4 | 12.84% FAIL | 6.24% FAIL | 13.71% FAIL | 未测 | FAIL |

### 五、机理诊断（`gate_calib_wave5.md`）

- **A7**：序列 70 条 / 帧 15777；GMC 被拒帧 1553（9.84%）；reject 码分布 `{'0': 14224, '4': 794, '5': 757, '6': 1, '7': 1}`；z0_veto 帧 0；recaptured 帧 24；被剔除角点合计 0（帧均 0.0，p50 -）
- **A7**：`gmc_inlier_ratio`：p1=0.162 / p5=0.347 / p10=0.457 / p25=0.650 / p50=0.852 / p75=0.980 / p90=1.000 / p95=1.000 / p99=1.000
- **A7**：`gmc_residual`：p1=0.010 / p5=0.133 / p10=0.182 / p25=0.384 / p50=0.784 / p75=1.151 / p90=1.390 / p95=1.500 / p99=1.686
- **A7**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A7**：`z0_sim`（n=0）：-
- **A8**：序列 70 条 / 帧 15777；GMC 被拒帧 1（0.01%）；reject 码分布 `{'0': 15776, '7': 1}`；z0_veto 帧 0；recaptured 帧 28；被剔除角点合计 0（帧均 0.0，p50 -）
- **A8**：`gmc_inlier_ratio`：p1=0.162 / p5=0.347 / p10=0.457 / p25=0.650 / p50=0.852 / p75=0.980 / p90=1.000 / p95=1.000 / p99=1.000
- **A8**：`gmc_residual`：p1=0.010 / p5=0.133 / p10=0.182 / p25=0.384 / p50=0.784 / p75=1.151 / p90=1.390 / p95=1.500 / p99=1.686
- **A8**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A8**：`z0_sim`（n=538）：p1=0.706 / p5=0.764 / p10=0.802 / p25=0.838 / p50=0.872 / p75=0.901 / p90=0.922 / p95=0.930 / p99=0.936
- **A9**：序列 70 条 / 帧 15777；GMC 被拒帧 1553（9.84%）；reject 码分布 `{'0': 14224, '4': 794, '5': 757, '6': 1, '7': 1}`；z0_veto 帧 0；recaptured 帧 24；被剔除角点合计 0（帧均 0.0，p50 -）
- **A9**：`gmc_inlier_ratio`：p1=0.162 / p5=0.347 / p10=0.457 / p25=0.650 / p50=0.852 / p75=0.980 / p90=1.000 / p95=1.000 / p99=1.000
- **A9**：`gmc_residual`：p1=0.010 / p5=0.133 / p10=0.182 / p25=0.384 / p50=0.784 / p75=1.151 / p90=1.390 / p95=1.500 / p99=1.686
- **A9**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A9**：`z0_sim`（n=608）：p1=0.798 / p5=0.807 / p10=0.818 / p25=0.850 / p50=0.871 / p75=0.898 / p90=0.919 / p95=0.929 / p99=0.934
- **A11**：序列 70 条 / 帧 15777；GMC 被拒帧 4（0.03%）；reject 码分布 `{'0': 15773, '7': 4}`；z0_veto 帧 0；recaptured 帧 23；被剔除角点合计 234645.0（帧均 14.9，p50 9.0）
- **A11**：`gmc_inlier_ratio`：p1=0.159 / p5=0.377 / p10=0.482 / p25=0.668 / p50=0.867 / p75=0.990 / p90=1.000 / p95=1.000 / p99=1.000
- **A11**：`gmc_residual`：p1=0.010 / p5=0.125 / p10=0.171 / p25=0.369 / p50=0.771 / p75=1.145 / p90=1.379 / p95=1.496 / p99=1.675
- **A11**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A11**：`z0_sim`（n=0）：-
- **A12**：序列 70 条 / 帧 15777；GMC 被拒帧 1505（9.54%）；reject 码分布 `{'0': 14272, '4': 651, '5': 850, '7': 4}`；z0_veto 帧 0；recaptured 帧 23；被剔除角点合计 228624.0（帧均 14.5，p50 9.0）
- **A12**：`gmc_inlier_ratio`：p1=0.161 / p5=0.377 / p10=0.481 / p25=0.668 / p50=0.868 / p75=0.990 / p90=1.000 / p95=1.000 / p99=1.000
- **A12**：`gmc_residual`：p1=0.010 / p5=0.125 / p10=0.171 / p25=0.368 / p50=0.771 / p75=1.143 / p90=1.377 / p95=1.498 / p99=1.679
- **A12**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A12**：`z0_sim`（n=1228）：p1=0.750 / p5=0.782 / p10=0.807 / p25=0.850 / p50=0.875 / p75=0.900 / p90=0.918 / p95=0.923 / p99=0.930

### 六、产物与复现

- 服务器：`out/harness/{A11,A12,S1,S2,S4,S5}/`、`out/harness/judge_wave5/`、`out/gate_calib_wave5.md`、`out/wave5_report.md`；
- 复现：`bash harness_run_arm.sh A11 1` / `A12 2`；`bash harness_run_scan_arm.sh S1 A9 1 "gmc_min_inlier_ratio=0.20"` 等；`python harness_judge.py --root ../out/harness --arms A0,...,S5 --gt-root ... --out ../out/harness/judge_wave5`；`python harness_wave5_report.py ...`；链式脚本 `scripts/harness_wave5_chain.sh`。
- 🔴 **第五波新臂未在 Blind 上跑**；**Blind 不得用于选臂**（`docs/07` §9.2）。

## §14（2026-12-10）· 第六波：尺度冻结上限 / 非 TRACK 尺寸松弛 / GMC 仅在跟踪不健康时启用

### 一、触发依据（逐帧 diag 证据，判据 `docs/07` §12 **跑前落盘**）

- `Animal2`（A0=40.46）：**A2**（无 kalman / motion_gate / scale_guard）AUC **50.34**、`size_frozen` **7**/149 帧；**A3** AUC 27.61、`size_frozen` **60**/149；**W7** `size_frozen` **65**、**REDETECT 56 帧 0 重捕** ⇒ 目标尺寸变化时「无限期冻结 / 非 TRACK 强制锚点尺寸」把框锁死。
- `Surfing04`（A0=62.90）：**所有** GMC 变体都掉（A1 54.85 / A3 53.56 / 最优 55.09），且全程 TRACK、norm_score p50≈0.59、`gmc_valid=157/158`、位移 p50 5.7 px ⇒ **GMC 自信地算错**（波浪背景运动被当成相机运动），置信门控 / 目标框排除 / 分数骤降回退（实测触发 0 次）都抓不住。

### 二、机理改动（**只改 harness，不改上游、不改任何既有门限**）

- `scale_freeze_max_frames`（0=旧行为）：TRACK 态连续低分冻结达上限后放行尺寸更新（仍受 `scale_rate` 限幅）；diag 列 `freeze_streak`。
- `nontrack_size_relax`（0=旧行为）：非 TRACK 态不再强制锚点尺寸，改为把候选尺寸夹在锚点 ±relax 内；diag 列 `size_relaxed`。
- `gmc_only_when_low_score` + `gmc_low_score_thr`：**上一帧 norm_score ≥ thr（跟踪健康）⇒ 本帧不跑 GMC**（零位移，reject 码 `9`、diag 列 `gmc_skip`）；冒烟：`Surfing04` 158 帧中 **146 帧跳过 GMC**、ms/帧 34 → **16.3**。
- 另实现 `gmc_fallback_on_score_drop`（分数骤降时在未补偿中心补跑一次 search）——**实测对 `Surfing04` 触发 0 次**，未进任何臂。

### 三、Dev（DTB70）结果

| 臂 | 序列 | AUC | P@20 | P_Norm | 跟丢(CE) | 跟丢(含无输出) | 跳出窗 | 覆盖率 | 重捕命中 | ms/帧 |
|---|---|---|---|---|---|---|---|---|---|---|
| A0 | 70 | 67.21 | 85.21 | 81.64 | 14.83 | 14.83 | 558 | 100.00 | - | 12.28 |
| A0h | 70 | 67.21 | 85.21 | 81.64 | 14.83 | 14.83 | 558 | 100.00 | - | 12.90 |
| A2 | 70 | 67.35 | 85.84 | 81.65 | 14.87 | 14.87 | 688 | 100.00 | 76.19 | 33.67 |
| A3 | 70 | 69.80 | 89.79 | 84.87 | 9.65 | 9.65 | 522 | 100.00 | 66.67 | 34.47 |
| W7 | 70 | 69.07 | 88.27 | 83.57 | 11.66 | 11.66 | 449 | 100.00 | 36.36 | 42.51 |
| Z1 | 70 | 68.60 | 87.78 | 83.26 | 12.06 | 12.06 | 683 | 100.00 | 66.67 | 44.12 |
| Z2 | 70 | 69.07 | 88.27 | 83.57 | 11.66 | 11.66 | 449 | 100.00 | 36.36 | 43.12 |
| Z3 | 70 | 68.98 | 88.17 | 83.48 | 12.01 | 12.01 | 510 | 100.00 | 53.85 | 43.50 |
| Z4 | 70 | 68.98 | 88.17 | 83.48 | 12.01 | 12.01 | 510 | 100.00 | 53.85 | 42.67 |
| Z5 | 70 | 68.30 | 87.17 | 83.07 | 12.99 | 12.99 | 628 | 100.00 | 40.00 | 17.57 |
| Z6 | 70 | 67.53 | 86.42 | 82.13 | 13.60 | 13.60 | 643 | 100.00 | 46.15 | 14.48 |
| Z7 | 70 | 68.18 | 87.31 | 82.90 | 11.98 | 11.98 | 1142 | 100.00 | 51.52 | 19.12 |
| Z8 | 70 | 68.39 | 87.28 | 83.09 | 12.90 | 12.90 | 630 | 100.00 | 42.86 | 16.74 |
| Z9 | 70 | 68.45 | 87.99 | 83.81 | 11.45 | 11.45 | 1036 | 100.00 | 47.83 | 15.56 |
| Z10 | 70 | 68.22 | 87.14 | 82.85 | 12.84 | 12.84 | 633 | 100.00 | 27.27 | 18.43 |
| Z11 | 70 | 68.22 | 87.14 | 82.85 | 12.84 | 12.84 | 633 | 100.00 | 27.27 | 17.05 |
| Z12 | 70 | 66.75 | 84.70 | 81.14 | 15.59 | 15.59 | 910 | 100.00 | 78.95 | 12.80 |

> `ms/帧` = **服务器 RTX 4090 D FP32**，**不是板卡**；板端时延（B4）未测。

### 四、判定（`judge_wave6b`，机器生成）

#### 4.1 一级红线 R1–R5 + R4 明细

- 一级红线：**FAIL** → R4 不退化：存在臂低于 baseline 或退化序列过多
- 帕累托极大集：A2, A3, A6, A8, S2, S4, V6, W1
- R1 不改模型：**PASS**
- R2 产物格式：**PASS**
- R3 判据取数：**PASS**
- R4 不退化：**FAIL**
- R5 覆盖率诚实：**PASS**

| 臂 | AUC | Δ vs A0 (pp) | 退化序列数 | 结果 |
|---|---|---|---|---|
| A0h | 67.21 | 0.00 | 0 | PASS |
| A1 | 67.11 | -0.10 | 4 | FAIL |
| A2 | 67.35 | 0.14 | 6 | FAIL |
| A3 | 69.80 | 2.59 | 5 | FAIL |
| A4 | 69.41 | 2.20 | 7 | FAIL |
| A5 | - | - | - | 跳过（coverage<1） |
| A6 | 70.16 | 2.95 | 5 | FAIL |
| A7 | 69.33 | 2.13 | 7 | FAIL |
| A8 | 69.80 | 2.59 | 5 | FAIL |
| A9 | 69.33 | 2.13 | 7 | FAIL |
| A10 | 68.57 | 1.36 | 8 | FAIL |
| A11 | 68.77 | 1.56 | 6 | FAIL |
| A12 | 68.12 | 0.91 | 6 | FAIL |
| S1 | 69.41 | 2.20 | 7 | FAIL |
| S2 | 69.74 | 2.53 | 5 | FAIL |
| S4 | 69.80 | 2.59 | 5 | FAIL |
| S5 | 68.15 | 0.94 | 6 | FAIL |
| S6 | 68.77 | 1.56 | 6 | FAIL |
| S7 | 68.43 | 1.23 | 9 | FAIL |
| V1 | 68.38 | 1.17 | 5 | FAIL |
| V2 | 69.05 | 1.84 | 5 | FAIL |
| V3 | 68.91 | 1.70 | 6 | FAIL |
| V4 | 68.62 | 1.41 | 8 | FAIL |
| V5 | 69.45 | 2.24 | 4 | FAIL |
| V6 | 69.65 | 2.44 | 4 | FAIL |
| V7 | 69.38 | 2.17 | 5 | FAIL |
| V8 | 68.80 | 1.60 | 6 | FAIL |
| X1 | 68.46 | 1.25 | 9 | FAIL |
| X2 | 68.10 | 0.89 | 9 | FAIL |
| X3 | 68.28 | 1.08 | 7 | FAIL |
| W1 | 69.78 | 2.58 | 4 | FAIL |
| W4 | 68.90 | 1.69 | 4 | FAIL |
| W5 | 68.88 | 1.67 | 4 | FAIL |
| W6 | 68.68 | 1.47 | 4 | FAIL |
| W7 | 69.07 | 1.86 | 3 | FAIL |
| Y1 | 68.91 | 1.71 | 3 | FAIL |
| Y2 | 68.94 | 1.73 | 3 | FAIL |
| Y3 | 68.55 | 1.35 | 5 | FAIL |
| Y4 | 68.95 | 1.74 | 4 | FAIL |
| Z1 | 68.60 | 1.40 | 6 | FAIL |
| Z2 | 69.07 | 1.86 | 3 | FAIL |
| Z3 | 68.98 | 1.77 | 3 | FAIL |
| Z4 | 68.98 | 1.77 | 3 | FAIL |
| Z5 | 68.30 | 1.09 | 3 | FAIL |
| Z6 | 67.53 | 0.33 | 3 | FAIL |
| Z7 | 68.18 | 0.97 | 4 | FAIL |
| Z8 | 68.39 | 1.18 | 3 | FAIL |
| Z9 | 68.45 | 1.24 | 4 | FAIL |
| Z10 | 68.22 | 1.01 | 3 | FAIL |
| Z11 | 68.22 | 1.01 | 3 | FAIL |
| Z12 | 66.75 | -0.46 | 3 | FAIL |

- **A1** 退化：Horse2 67.88→48.75；RcCar4 65.66→20.98；Surfing04 62.9→54.85；Yacht2 82.45→74.56
- **A2** 退化：Animal3 39.44→30.9；Car6 71.99→64.87；Horse1 26.17→15.18；Horse2 67.88→48.75；Motor2 59.31→52.52；Surfing04 62.9→54.85
- **A3** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Yacht2 82.45→63.48
- **A4** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Horse2 67.88→58.99；Kiting 76.08→68.7；Motor1 74.73→64.04；Surfing04 62.9→53.56；Yacht2 82.45→67.12
- **A6** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Yacht2 82.45→64.81
- **A7** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Horse1 26.17→17.67；Kiting 76.08→68.7；Surfing04 62.9→55.09；Surfing06 77.13→66.89；Surfing12 27.41→20.42
- **A8** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Yacht2 82.45→63.48
- **A9** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Horse1 26.17→17.67；Kiting 76.08→68.7；Surfing04 62.9→55.09；Surfing06 77.13→66.89；Surfing12 27.41→20.42
- **A10** 退化：Animal2 40.46→30.71；Car6 71.99→62.9；Horse1 26.17→21.09；Kiting 76.08→69.95；Motor1 74.73→67.22；Surfing04 62.9→41.14；Surfing06 77.13→67.34；Surfing12 27.41→15.34
- **A11** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；Motor1 74.73→68.5；Surfing04 62.9→48.58；Surfing12 27.41→18.62；Yacht2 82.45→66.93
- **A12** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；ChasingDrones 74.44→55.84；Surfing04 62.9→48.88；Surfing06 77.13→70.62；Surfing12 27.41→18.62
- **S1** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Horse1 26.17→17.67；Kiting 76.08→68.7；Surfing04 62.9→55.09；Surfing06 77.13→66.89；Surfing12 27.41→20.42
- **S2** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Surfing06 77.13→67.52
- **S4** 退化：Animal2 40.46→27.61；Animal3 39.44→32.66；Kiting 76.08→68.7；Surfing04 62.9→53.56；Yacht2 82.45→63.48
- **S5** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；ChasingDrones 74.44→55.84；Surfing04 62.9→48.88；Surfing06 77.13→70.62；Surfing12 27.41→18.62
- **S6** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；Motor1 74.73→68.5；Surfing04 62.9→48.58；Surfing12 27.41→18.62；Yacht2 82.45→66.93
- **S7** 退化：Animal2 40.46→26.72；Animal3 39.44→33.9；Horse1 26.17→17.99；Motor2 59.31→40.62；RcCar4 65.66→58.67；Surfing04 62.9→48.95；Surfing06 77.13→71.16；Surfing12 27.41→20.39；Yacht2 82.45→67.05
- **V1** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；Surfing04 62.9→48.88；Surfing06 77.13→70.62；Surfing12 27.41→18.62
- **V2** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；Surfing04 62.9→48.58；Surfing06 77.13→71.16；Surfing12 27.41→18.62
- **V3** 退化：Animal2 40.46→27.1；Car6 71.99→65.32；Horse1 26.17→17.55；Kiting 76.08→68.66；Surfing04 62.9→48.88；Surfing06 77.13→70.66
- **V4** 退化：Animal2 40.46→28.89；Car6 71.99→56.92；ChasingDrones 74.44→55.19；Horse1 26.17→18.02；Kiting 76.08→69.66；Surfing04 62.9→55.55；Surfing06 77.13→70.53；Surfing12 27.41→21.48
- **V5** 退化：Animal2 40.46→31.9；ChasingDrones 74.44→55.84；Surfing04 62.9→48.88；Surfing06 77.13→68.46
- **V6** 退化：Animal2 40.46→27.2；Animal3 39.44→23.33；Kiting 76.08→68.33；Surfing04 62.9→54.25
- **V7** 退化：Animal2 40.46→28.25；Motor2 59.31→51.19；Surfing04 62.9→55.76；Surfing06 77.13→70.89；Surfing12 27.41→19.51
- **V8** 退化：Animal2 40.46→27.13；Animal3 39.44→33.09；Motor1 74.73→68.5；Surfing04 62.9→48.58；Surfing12 27.41→18.62；Yacht2 82.45→66.93
- **X1** 退化：Animal2 40.46→29.15；Animal3 39.44→24.72；Animal4 23.78→16.85；Car6 71.99→58.24；Horse1 26.17→16.68；Kiting 76.08→68.96；Motor2 59.31→51.96；Surfing04 62.9→54.82；Yacht2 82.45→66.49
- **X2** 退化：Animal2 40.46→26.91；Animal3 39.44→31.99；Horse1 26.17→16.49；Horse2 67.88→49.47；Kiting 76.08→70.8；Surfing04 62.9→53.56；Surfing06 77.13→65.59；Surfing12 27.41→18.2；Yacht2 82.45→67.03
- **X3** 退化：Animal2 40.46→26.94；Car6 71.99→57.83；Horse1 26.17→16.87；Kiting 76.08→70.14；Surfing04 62.9→52.05；Surfing12 27.41→19.19；Yacht2 82.45→60.25
- **W1** 退化：Animal2 40.46→27.2；Animal3 39.44→23.33；Kiting 76.08→68.33；Surfing04 62.9→54.25
- **W4** 退化：Animal2 40.46→30.17；Animal3 39.44→23.33；Kiting 76.08→68.33；Surfing04 62.9→54.25
- **W5** 退化：Animal2 40.46→30.17；Animal3 39.44→23.33；Kiting 76.08→68.33；Surfing04 62.9→54.25
- **W6** 退化：Animal2 40.46→30.17；Animal3 39.44→23.33；Kiting 76.08→68.33；Surfing04 62.9→54.37
- **W7** 退化：Animal2 40.46→29.27；Car6 71.99→63.67；Surfing04 62.9→55.09
- **Y1** 退化：Animal2 40.46→29.27；Car6 71.99→63.67；Surfing04 62.9→55.09
- **Y2** 退化：Animal2 40.46→29.27；Surfing03 61.38→51.65；Surfing04 62.9→49.34
- **Y3** 退化：Animal2 40.46→32.92；Animal4 23.78→17.76；Car6 71.99→65.84；RcCar4 65.66→40.47；Surfing04 62.9→54.79
- **Y4** 退化：Animal3 39.44→23.96；Car6 71.99→64.42；Kiting 76.08→68.44；Surfing04 62.9→53.1
- **Z1** 退化：Animal2 40.46→27.61；Animal3 39.44→32.95；Kiting 76.08→68.7；Surfing04 62.9→53.56；Surfing12 27.41→20.21；Yacht2 82.45→63.48
- **Z2** 退化：Animal2 40.46→29.27；Car6 71.99→63.67；Surfing04 62.9→55.09
- **Z3** 退化：Animal2 40.46→29.27；Car6 71.99→64.53；Surfing04 62.9→55.09
- **Z4** 退化：Animal2 40.46→29.27；Car6 71.99→64.53；Surfing04 62.9→55.09
- **Z5** 退化：Animal2 40.46→30.14；Animal3 39.44→25.41；Surfing04 62.9→49.1
- **Z6** 退化：Animal2 40.46→28.32；Animal3 39.44→25.66；Surfing04 62.9→49.58
- **Z7** 退化：Animal2 40.46→27.13；Kiting 76.08→65.23；Surfing06 77.13→66.89；Surfing12 27.41→17.88
- **Z8** 退化：Animal2 40.46→30.14；Animal3 39.44→25.41；Surfing04 62.9→49.1
- **Z9** 退化：Animal2 40.46→27.32；Animal4 23.78→17.94；Motor2 59.31→42.79；StreetBasketball1 13.18→0.4
- **Z10** 退化：Animal2 40.46→27.68；Kiting 76.08→68.99；Surfing04 62.9→53.83
- **Z11** 退化：Animal2 40.46→27.68；Kiting 76.08→68.99；Surfing04 62.9→53.83
- **Z12** 退化：Animal2 40.46→26.78；Animal3 39.44→31.02；Surfing12 27.41→21.06

> R3 记账说明：以下臂的 diag 缺 state_used 列，但**未发现任何违规帧**（A0/A0h/A1 的 factor 恒 4.0；A4 已声明 dynamic_factor_on_zoom）⇒ 其 R3 判定不受记账 bug 影响：A0, A0h, A1, A4
> 三级（同基准效用）**不做**：本工程业务门（跟丢率 / FAR / 交付线）尚未定义。

### 五、业务门（Dev）

| 臂 | B1 跟丢 ≤10% | B2 误锁 ≤3% | B3 面积膨胀 ≤2% | B4 板端 ≤33ms | 判定 |
|---|---|---|---|---|---|
| A0 | 14.83% FAIL | 10.26% FAIL | 15.05% FAIL | 未测 | FAIL |
| A0h | 14.83% FAIL | 10.26% FAIL | 15.05% FAIL | 未测 | FAIL |
| A2 | 14.87% FAIL | 8.86% FAIL | 13.56% FAIL | 未测 | FAIL |
| A3 | 9.65% PASS | 3.52% FAIL | 11.55% FAIL | 未测 | FAIL |
| W7 | 11.66% FAIL | 4.97% FAIL | 14.83% FAIL | 未测 | FAIL |
| Z1 | 12.06% FAIL | 5.15% FAIL | 12.37% FAIL | 未测 | FAIL |
| Z2 | 11.66% FAIL | 4.97% FAIL | 14.83% FAIL | 未测 | FAIL |
| Z3 | 12.01% FAIL | 5.43% FAIL | 14.99% FAIL | 未测 | FAIL |
| Z4 | 12.01% FAIL | 5.43% FAIL | 14.99% FAIL | 未测 | FAIL |
| Z5 | 12.99% FAIL | 7.17% FAIL | 14.24% FAIL | 未测 | FAIL |
| Z6 | 13.60% FAIL | 7.45% FAIL | 14.05% FAIL | 未测 | FAIL |
| Z7 | 11.98% FAIL | 4.70% FAIL | 10.38% FAIL | 未测 | FAIL |
| Z8 | 12.90% FAIL | 7.15% FAIL | 14.03% FAIL | 未测 | FAIL |
| Z9 | 11.45% FAIL | 5.39% FAIL | 10.85% FAIL | 未测 | FAIL |
| Z10 | 12.84% FAIL | 5.91% FAIL | 13.77% FAIL | 未测 | FAIL |
| Z11 | 12.84% FAIL | 5.91% FAIL | 13.77% FAIL | 未测 | FAIL |
| Z12 | 15.59% FAIL | 10.01% FAIL | 14.08% FAIL | 未测 | FAIL |

### 六、机理诊断（`gate_calib_wave5.md`）

- **A7**：序列 70 条 / 帧 15777；GMC 被拒帧 1553（9.84%）；reject 码分布 `{'0': 14224, '4': 794, '5': 757, '6': 1, '7': 1}`；z0_veto 帧 0；recaptured 帧 24；被剔除角点合计 0（帧均 0.0，p50 -）
- **A7**：`gmc_inlier_ratio`：p1=0.162 / p5=0.347 / p10=0.457 / p25=0.650 / p50=0.852 / p75=0.980 / p90=1.000 / p95=1.000 / p99=1.000
- **A7**：`gmc_residual`：p1=0.010 / p5=0.133 / p10=0.182 / p25=0.384 / p50=0.784 / p75=1.151 / p90=1.390 / p95=1.500 / p99=1.686
- **A7**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A7**：`z0_sim`（n=0）：-
- **A8**：序列 70 条 / 帧 15777；GMC 被拒帧 1（0.01%）；reject 码分布 `{'0': 15776, '7': 1}`；z0_veto 帧 0；recaptured 帧 28；被剔除角点合计 0（帧均 0.0，p50 -）
- **A8**：`gmc_inlier_ratio`：p1=0.162 / p5=0.347 / p10=0.457 / p25=0.650 / p50=0.852 / p75=0.980 / p90=1.000 / p95=1.000 / p99=1.000
- **A8**：`gmc_residual`：p1=0.010 / p5=0.133 / p10=0.182 / p25=0.384 / p50=0.784 / p75=1.151 / p90=1.390 / p95=1.500 / p99=1.686
- **A8**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A8**：`z0_sim`（n=538）：p1=0.706 / p5=0.764 / p10=0.802 / p25=0.838 / p50=0.872 / p75=0.901 / p90=0.922 / p95=0.930 / p99=0.936
- **A9**：序列 70 条 / 帧 15777；GMC 被拒帧 1553（9.84%）；reject 码分布 `{'0': 14224, '4': 794, '5': 757, '6': 1, '7': 1}`；z0_veto 帧 0；recaptured 帧 24；被剔除角点合计 0（帧均 0.0，p50 -）
- **A9**：`gmc_inlier_ratio`：p1=0.162 / p5=0.347 / p10=0.457 / p25=0.650 / p50=0.852 / p75=0.980 / p90=1.000 / p95=1.000 / p99=1.000
- **A9**：`gmc_residual`：p1=0.010 / p5=0.133 / p10=0.182 / p25=0.384 / p50=0.784 / p75=1.151 / p90=1.390 / p95=1.500 / p99=1.686
- **A9**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A9**：`z0_sim`（n=608）：p1=0.798 / p5=0.807 / p10=0.818 / p25=0.850 / p50=0.871 / p75=0.898 / p90=0.919 / p95=0.929 / p99=0.934
- **A11**：序列 70 条 / 帧 15777；GMC 被拒帧 4（0.03%）；reject 码分布 `{'0': 15773, '7': 4}`；z0_veto 帧 0；recaptured 帧 23；被剔除角点合计 234645.0（帧均 14.9，p50 9.0）
- **A11**：`gmc_inlier_ratio`：p1=0.159 / p5=0.377 / p10=0.482 / p25=0.668 / p50=0.867 / p75=0.990 / p90=1.000 / p95=1.000 / p99=1.000
- **A11**：`gmc_residual`：p1=0.010 / p5=0.125 / p10=0.171 / p25=0.369 / p50=0.771 / p75=1.145 / p90=1.379 / p95=1.496 / p99=1.675
- **A11**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A11**：`z0_sim`（n=0）：-
- **A12**：序列 70 条 / 帧 15777；GMC 被拒帧 1505（9.54%）；reject 码分布 `{'0': 14272, '4': 651, '5': 850, '7': 4}`；z0_veto 帧 0；recaptured 帧 23；被剔除角点合计 228624.0（帧均 14.5，p50 9.0）
- **A12**：`gmc_inlier_ratio`：p1=0.161 / p5=0.377 / p10=0.481 / p25=0.668 / p50=0.868 / p75=0.990 / p90=1.000 / p95=1.000 / p99=1.000
- **A12**：`gmc_residual`：p1=0.010 / p5=0.125 / p10=0.171 / p25=0.368 / p50=0.771 / p75=1.143 / p90=1.377 / p95=1.498 / p99=1.679
- **A12**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **A12**：`z0_sim`（n=1228）：p1=0.750 / p5=0.782 / p10=0.807 / p25=0.850 / p50=0.875 / p75=0.900 / p90=0.918 / p95=0.923 / p99=0.930
- **W7**：序列 70 条 / 帧 15777；GMC 被拒帧 1464（9.28%）；reject 码分布 `{'0': 14313, '4': 665, '5': 795, '7': 4}`；z0_veto 帧 0；recaptured 帧 9；被剔除角点合计 249376.0（帧均 15.8，p50 9.0）
- **W7**：`gmc_inlier_ratio`：p1=0.161 / p5=0.372 / p10=0.479 / p25=0.673 / p50=0.868 / p75=0.990 / p90=1.000 / p95=1.000 / p99=1.000
- **W7**：`gmc_residual`：p1=0.010 / p5=0.125 / p10=0.171 / p25=0.369 / p50=0.767 / p75=1.142 / p90=1.380 / p95=1.500 / p99=1.684
- **W7**：`gmc_cover_cells`：p1=3.000 / p5=5.000 / p10=6.000 / p25=8.000 / p50=10.000 / p75=14.000 / p90=15.000 / p95=16.000 / p99=16.000
- **W7**：`z0_sim`（n=432）：p1=0.795 / p5=0.815 / p10=0.837 / p25=0.859 / p50=0.878 / p75=0.902 / p90=0.914 / p95=0.923 / p99=0.933

### 七、产物与复现

- 服务器：`out/harness/{Z1..Z8}/`、`out/harness/judge_wave6/`、`out/harness/judge_wave6b/`、`out/wave6_report.md`；
- 复现：`bash harness_run_scan_arm.sh Z5 A12 0 "hold_in_thr=0.20,low_score_freeze_thr=0.30,gmc_exclude_margin=0.05,gmc_only_when_low_score=true,gmc_low_score_thr=0.45"` 等；链式脚本 `scripts/harness_wave6_chain.sh` / `harness_wave6b_chain.sh`；
- 🔴 **第六波新臂未在 Blind 上跑**；**Blind 不得用于选臂**（`docs/07` §9.2）；**B4 板端未测**。

## §15（2026-12-10）· 第七波诊断：R4 在「视觉 GMC + 现有三道防线」下**不可达**（结构性互斥）

### 一、结论（由 `docs/15-R4不可达诊断.md` 机器生成，数字全部来自产物）

- **`Surfing04`（A0 62.90）必须关 GMC**：所有含 GMC 的臂在**中段**出现 CE p50≈60 的持续失跟（`CE>20` 帧 **37~55**），
  去 GMC 的 Z9 / Z12 / A0 只有 **9~17** 帧；且该序列**全程 TRACK**（不失跟、不进 REDETECT）
  ⇒ 分数类回退 / 开关**触发不了**（`gmc_fallback_on_score_drop` 实测 **0 次**；`gmc_only_when_low_score` 跳过 146/158 帧仍更差 49.10）。
- **`Animal2`（A0 40.46）必须开 GMC 且不能加 kalman / motion_gate / scale_guard**：A1 / A2 末段 CE **41 → 2**（`CE>20` 47 帧），
  A3 全家末两段崩（**93~96** 帧），去 GMC 的 Z9 / Z12 更差（95 / 96）。
- **逐帧自适应判别器不可用**：`median(|GMC − 观测位移| / GT 宽)` 退化 p50=**0.123** vs 非退化 **0.105**；
  阈值 0.10 命中 4/5 退化但**误伤 33/65** 非退化序列。
- ⇒ **两条要求在同一 Dev 集上互斥**；48 个臂最好 **3 条**，**R4（< 3 条）不可达**，且**不许放宽**（决策 1）。

### 二、已穷尽的手段（全部预注册、Dev only、Blind 不参与选臂）

- 第四波：GMC 置信门控（A7/A9/A10）、重捕 Z0 门（A8/A9，实测 Dev 上零效果）；
- 第五波：目标框排除（A11/A12）+ 单变量 S/V 系列 + 留一法 X 系列 + 组合 W/Y 系列；
- 第六波：尺度冻结上限、非 TRACK 尺寸松弛、GMC 仅在跟踪不健康时启用、GMC 净收益复核（Z9–Z12）；
- 留一法证明 `scale_guard` / `motion_gate` **必须保留**（关掉各 **9 条**退化）。

### 三、可行方向（**需新组件 / 需授权**）

1. **陀螺 / IMU 前馈**或**硬件光流**替代视觉 GMC（`docs/00` 参考文档的原始路线）；
2. **学习式门控**（用 GT 训练「这一帧该不该动窗口」）；
3. 业务自训检测器做「锁错目标」校验（A6 已退役）；
4. **B4 端侧时延**仍需 ORTrack 的 ONNX→RKNN 导出路径 + 板端串行一跑一验（**未授权、未做**）。

### 四、产物

`docs/15-R4不可达诊断.md`（`scripts/r4_diag_report.py` 现场生成）+ `scripts/diag_{gmc_vs_observed,gmc_vs_gt,ce_timeline,gmc_dev_ratio}.py`；
判定 `out/harness/judge_wave6c/`；**未 `git add / commit / push`**。

## §16（2026-12-14）· 第八波：DS2（`gmc_downscale=2`）全 70 序列验证 + GMC 门限收紧方向

### 一、触发依据与判据（`docs/16` 跑前落盘，本轮一字未改）

- 第七波（§15 / `docs/15`）：R4 不可达是**结构性互斥**（`Surfing04` 必须关 GMC、`Animal2` 必须开 GMC 且不加 kalman / motion_gate / scale_guard），但那是 `gmc_downscale=1` 下的**门限层**结论。
- `docs/16` 的 DS2 子集证据（10 条超采样子集）：`Surfing04` 53.56 → 64.20、子集全局 56.39 → 58.48（+2.09 pp）、ms/帧 37.8 → 20.1；⚠️ 子集 10 条里 5 条正是 A3 的退化序列 ⇒ **收益是上界**。
- 判据 = `docs/16` §3（= `docs/07` §12.4）：R1–R5 + **R4 `< 3 条`（退化 > 5 pp）不放宽** + 业务门 B1–B4（B4 板端未测）；Dev = DTB70 全 70 序列，Blind 只报泛化。已核对 `harness_judge.py` 常量（ABS_TOL 0.30 / SEQ_DROP 5.0 / MAX_DEGRADED 3 / coverage < 0.999 跳过）与文档一致；A3 基线复用服务器既有产物（AUC 69.7993 / 跟丢 9.65% / coverage 1.0，md5 `d6c7d1b3…`），未重跑。

### 二、臂设计与执行（单变量、底座固定、Dev only）

| 臂 | 底座 | 单变量 override | AUC | 跟丢% | R4 退化 | B1 / B2 / B3 | ms/帧 |
|:--|:--|:--|--:|--:|--:|:--|--:|
| A3（基线） | — | GMC + 状态机 + 卡尔曼门控 + 尺度守卫 | 69.80 | 9.65 | 5 | ✅ / ❌ / ❌ | 34.5 |
| D1 | A3 | `gmc_downscale=2` | 69.27 | 10.27 | 5 | ❌ / ❌ / ❌ | 21.1 |
| D2 | A12 + W7 三项 | W7 三项 + `gmc_downscale=2` | 68.73 | 11.63 | 3 | ❌ / ❌ / ❌ | 19.4 |
| D3 | A3 | `gmc_downscale=2,gmc_conf_gate=true` | 69.53 | 10.11 | 4 | ❌ / ❌ / ❌ | 20.5 |
| D4 | A3 | D3 + `gmc_max_residual_px=4.0` | 69.51 | 10.11 | 4 | ❌ / ❌ / ❌ | 20.1 |
| D5 | A9 | `gmc_min_inlier_ratio=0.50`（收紧） | 68.18 | 12.86 | 9 | ❌ / ❌ / ❌ | 32.2 |
| D6 | A9 | `gmc_min_cover_cells=8`（收紧） | 68.26 | 12.92 | 8 | ❌ / ❌ / ❌ | 34.7 |
| D7 | A9 | `gmc_max_residual_px=1.0`（收紧） | 68.11 | 13.11 | 6 | ❌ / ❌ / ❌ | 33.4 |
| D8 | A12 + W7 三项 | W7 三项 + `gmc_only_when_low_score=true,gmc_low_score_thr=0.60` | 68.63 | 12.58 | 3 | ❌ / ❌ / ❌ | 19.2 |

P / P_Norm / 跳出窗 / R4 退化明细 / 一级红线见 `docs/17-第八波-DTB70全量结果.md`（机器生成）。

- 执行：服务器 `192.168.99.40`（env `track`），GPU0/1/3，线程钉死 4（OMP/MKL/OPENBLAS/NUMEXPR=4 + `cv2.setNumThreads(4)`），`setsid nohup` + 60 s 采样看门狗；**滚动 3 臂并发**（全局铁律允许并发通道 ≤ 3、错峰 ≥ 30 s；第六波先例 4 臂并行）——本轮为守住 3 h 时间盒**未采用「一次只跑一个臂」**。
- 🔴 **事故**：D5 首次尝试 python **段错误**（`dmesg`: `python[2489928]: segfault at 0`，前一行是 `NVRM: nvCheckOkFailedNoLog: ... Out of memory`）⇒ 0 序列、无 `[ok]`，而 `harness_run_scan_arm.sh` 仍写了 `done.flag`；删 `done.flag` 后**重试一次成功**（未触发「同一测试连续失败 2 次即停」）。

### 三、逐序列机理（DS2 到底动了什么）

- **救回**：`Surfing04` 53.56 → **64.20**（≥ A0 62.90）、`Kiting` 68.70 → **74.71**；`Animal3` 32.66 → 34.83（仍 < A0 39.44）。
- **新打崩**：`Surfing12` 42.50 → **18.41**、`Horse1` 25.89 → **17.83**、`Motor1` 73.87 → **66.54**、`Sheep1` 18.83 → 9.51（vs A0 13.08，未到退化线）。
- 逐序列差（D1 − A3）：提升 33 条 / 下降 35 条 / 持平 2 条，**中位数 −0.01 pp**；绝对值 > 5 pp 的只有上面 2 升 4 降 ⇒ **全局 −0.53 pp 不是单条序列造成的**。
- **叠加非线性**（同一序列在不同臂上的 AUC）：

| 序列 | A0 | A3 | D1 | D3 | W7 | D2 | D8 |
|:--|--:|--:|--:|--:|--:|--:|--:|
| Surfing04 | 62.90 | 53.56 | **64.20** | **64.20** | 55.09 | 48.67 | 48.55 |
| Kiting | 76.08 | 68.70 | **74.71** | **74.71** | 71.87 | 68.88 | 72.61 |
| Yacht2 | 82.45 | 63.48 | 63.68 | **82.45** | 82.33 | 82.41 | 82.47 |
| Horse1 | 26.17 | 25.89 | 17.83 | 17.83 | 25.70 | 25.70 | 26.05 |
| Surfing12 | 27.41 | 42.50 | 18.41 | 18.41 | 23.95 | 35.73 | 29.45 |
| Motor1 | 74.73 | 73.87 | 66.54 | 74.18 | 75.58 | 75.46 | 76.01 |
| Car6 | 71.99 | 73.47 | 71.29 | 64.55 | 63.67 | 72.98 | 72.97 |
| Animal3 | 39.44 | 32.66 | 34.83 | 34.83 | 39.28 | 38.82 | 24.75 |
| Animal2 | 40.46 | 27.61 | 29.43 | 29.43 | 29.27 | 29.85 | 27.42 |

- 读法：`Surfing04` 只在「**DS2 且无目标框排除**」时救回（D1/D3/D4 = 64.20；D2/D8 一加排除就掉回 48.5~48.7）；`Yacht2` 只在**置信门控**开时保住；`Horse1` 在「置信门控 + 无排除」或「DS2」下都掉；`Animal2` **8 臂全部退化**（27.4~29.9 vs A0 40.46）⇒ §15 的结构性互斥在 DS2 尺度下**依然成立**，只是 A3 的退化集合 {Animal2, Animal3, Kiting, Surfing04, Yacht2} 换成了 D1 的 {Animal2, Horse1, Motor1, Surfing12, Yacht2}。

### 四、结论（全部可复算）

1. 🔴 **DS2 的子集收益没有迁移到全 70**：D1 69.27 < A3 69.80（−0.53 pp）、跟丢 10.27% > 9.65%；`docs/08` §7「子集不是可靠代理」再次应验（`hold_in_thr=0.20` 子集 +1.49 / 全 70 −0.38；本次 DS2 子集 +2.09 / 全 70 −0.53）。**唯一确定收益是时延**：34.5 → 21.1 ms/帧（−39%；服务器 RTX 4090 D FP32，非板卡）。
2. 🔴 **R4 仍 FAIL**：累计 **56 个臂**（第五~六波 48 + 本波 8）无一 < 3 条；本波最少 3 条（D2 / D8）；帕累托极大集 {A3, W7, D2}；一级红线 FAIL（R1/R2/R3/R5 PASS）。
3. 🔴 **门限收紧方向全部更差**：D5 68.18 / 9 条、D6 68.26 / 8 条、D7 68.11 / 6 条，均低于底座 A9（69.33 / 7 条）⇒ 与第五波「放宽内点率零收益」对称：**GMC 门限层已扫尽**（内点率 0.20/0.35/0.50、覆盖度 4/6/8、残差 1.0/2.0/4.0、更新率门 0.35/0.45/0.60、downscale 1/2）。
4. **业务门**：B1 只有 A3 过（9.65%）；本波 8 臂 B1/B2/B3 全不过；B4 板端未测 ⇒ **仍不得当交付配置**。
5. **成功判据未达成**（R4 < 3 且 AUC > 69.80）：通过 R4 的臂 = 无；AUC > A3 的臂 = 无；「退化条数少于 A3 且 AUC 不低于 A3」= 无。
6. **第九波未开**：按「变量必须由第八波实测中间量推出」自检，现有开关（DS2 / 置信门控 / 目标框排除 / W7 三项 / 更新率门）的组合已被 D1–D8 与第五~六波覆盖，且 `Surfing04`（要 DS2 + 无排除）、`Horse1`（要排除或无置信门控）、`Yacht2`（要置信门控）在同一臂上互斥 ⇒ 没有站得住的单变量假设。新组件（陀螺 / IMU 前馈、硬件光流、学习式门控；候选「全分辨率 GMC 被拒时回退半分辨率」的两段式 GMC）**本轮未实现**，须先落规格再跑。

### 五、Blind 泛化（UAV123 71 条；不得用于选臂）

| 臂 | AUC | P | P_Norm | 跟丢% | R4 退化 |
|:--|--:|--:|--:|--:|--:|
| A0 | 66.36 | 83.10 | 79.13 | 12.40 | —（基线） |
| A3 | 65.58 | 81.81 | 78.63 | 12.94 | 7 |
| A9 | 66.40 | 83.14 | 79.48 | 12.32 | 7 |
| **D1** | **64.84** | 80.71 | 77.72 | 12.60 | **8**（A3 的 7 条 + `uav_bike3`） |

- D1（DS2）在 Blind 上比 A3 再低 0.74 pp、比 A0 低 1.53 pp ⇒ **DS2 的 Dev 损失在 Blind 上同向、不迁移**；D1 的 B2（误锁代理）2.09% ≤ 3% 是本波唯一达标的业务门项（Blind 口径）。
- 🔴 本波**没有「选中臂」**（Dev 上无一过 R4 / 无一超 A3），D1 上 Blind 仅作泛化参考。

### 六、产物与复现

- 服务器：`out/harness/{D1..D8}/`（含逐帧 `results/*_diag.csv`）、`out/harness/judge_wave8/`、`out/harness/wave8_report.md`、`out/harness_blind/D1/`、`out/harness_blind/judge_blind_wave8/`；代码 `code/wave8/`（5 个新脚本，md5 与本地一致）。
- 本地：`docs/17-第八波-DTB70全量结果.md`（机器生成，md5 `247a7e3e…`）；新增 `scripts/wave8/{launch_arm.sh,launch_arm_blind.sh,rollout_remaining.sh,harness_run_scan_arm_blind.sh,harness_wave8_report.py}`；**未改任何既有脚本、未 git add/commit/push**。
- 回灌：臂级指标 + judge 报告 + 运行日志 → 本沙箱对 `workspace/cache/gimbal-sot/` **只读** ⇒ 落 `/tmp/wave8_20261214/sync/`（94 个可比文件 md5 双侧一致；需主会话搬到 `workspace/cache/gimbal-sot/harness/arms/`）。
- 复现（服务器 `/mnt/data/siping/gimbal_sot/code`）：`bash wave8/launch_arm.sh D1 A3 0 "gmc_downscale=2"`（其余臂见 `docs/16` §5.3）→ `python3 harness_judge.py --root ../out/harness --arms A0,A3,A7,A9,A12,W7,D1,D2,D3,D4,D5,D6,D7,D8 --gt-root /mnt/data/siping/datasets/manu/DTB70/DTB70 --out ../out/harness/judge_wave8` → `bash wave8/launch_arm_blind.sh D1 A3 3 "gmc_downscale=2"` → `python3 wave8/harness_wave8_report.py …`（完整命令见 `docs/17` §4）。

## §17（2026-12-14）· 第九波 A：GT-free 组合规则离线研究

### 一、触发与口径（`docs/18` 跑前落盘，跑后一字未改）

- 第八波（§16）：累计 56 臂无一 R4 < 3；A3 最好（AUC 69.80 / 跟丢 9.65% / 退化 5 条）；各臂「好序列」互补。
- **假设**：存在**不使用 GT** 的逐帧选择规则（只用 `norm_score` / 状态 / 框间 IoU），把多臂逐帧结果组合成一条轨迹，同时拿到各臂长处。
- 性质：多臂择优，⛔ 不是判据加权求和；⛔ 不用 GT 选序列 / 选臂；阈值全部预注册（θ 三个值，非扫出）。
- 口径：Dev = DTB70 全 70 序列；Blind = UAV123 71 条（**只报泛化**）。规则里的「A0」一律用 **A0h**（A0 是 `passthrough` 臂、`norm_score` 全为 NaN；A0h 与 A0 逐帧 IoU ≥ 0.999，R1 已证，且有逐帧 `norm_score`）。**R4 基线仍是 A0**。合成臂命名 **C1 / C2 / C2b / C3 / C4a–c / C5a–b / C6**（第五波已有扫描臂 S1 / S2 / S4 / S5 / S6 / S7，⛔ 不复用 S 前缀）。判定用同一套 `harness_judge.py` + `harness_business_gate.py`。

### 二、Dev 结果（10 条规则，全 70 序列 / 15777 帧，覆盖率均 1.0）

| 合成臂 | 规则 | 候选臂 | 阈值 | AUC | 跟丢% | R4 退化 | B1 / B2 / B3 | 选中来源占比 |
|:--|:--|:--|:--|--:|--:|--:|:--|:--|
| C1 | argmax | A0h, A3 | — | 68.91 | 11.97 | 3 | ❌❌❌ | A0h 51.1% / A3 48.9% |
| C2 | argmax | A0h, A3, A7 | — | 68.76 | 12.20 | 4 | ❌❌❌ | A0h 46.8% / A3 43.3% / A7 10.0% |
| C2b | argmax | A0h, A3, A9 | — | 68.76 | 12.20 | 4 | ❌❌❌ | A0h 46.8% / A3 43.3% / A9 10.0% |
| C3 | argmax | A0h, A3, A7, A9, W7 | — | 68.78 | 12.13 | 4 | ❌❌❌ | A0h 38.2% / A3 30.7% / A7 7.9% / W7 23.2% |
| **C4a** | fallback_thr | 主 A3 / 回退 A0h | θ=0.35 | **69.85** | 9.74 | 4 | ✅❌❌ | A3 94.6% / A0h 5.4% |
| C4b | fallback_thr | 主 A3 / 回退 A0h | θ=0.45 | 69.43 | 10.50 | 3 | ❌❌❌ | A3 90.1% / A0h 9.9% |
| C4c | fallback_thr | 主 A3 / 回退 A0h | θ=0.55 | 68.84 | 11.74 | 3 | ❌❌❌ | A3 73.9% / A0h 26.1% |
| **C5a** | argmax_geom | A0h, A3 | min_iou=0.1 | 69.09 | 11.55 | **2 ✅** | ❌❌❌ | A0h 50.7% / A3 49.3% |
| **C5b** | argmax_geom | A0h, A3, A7 | min_iou=0.1 | 69.02 | 11.74 | **2 ✅** | ❌❌❌ | A0h 46.2% / A3 43.3% / A7 10.4% |
| C6 | state_fallback | 主 A3 / 回退 A0h | N=3 | 69.75 | 9.91 | 4 | ✅❌❌ | A3 94.3% / A0h 5.7% |

参照：A3 = 69.80 / 9.65% / 退化 5 条（Animal2 / Animal3 / Kiting / Surfing04 / Yacht2）。一级红线：R1 / R2 / R3 / R5 PASS、**R4 FAIL**；帕累托前沿（Dev）= **{A3, C4a}**。

### 三、结论

- 🔴 **未达成成功判据**（R4 < 3 条 且 AUC > A3 69.80）：过 R4 的只有 C5a / C5b（各 2 条），但 AUC 69.09 / 69.02 **低于 A3**；AUC 最高的是 C4a 69.85（**+0.05 pp，噪声内**），R4 退化 4 条仍 FAIL。次优结论（退化少于 A3 且 AUC ≥ A3）：**无**。
- **C5a / C5b 是本工程首次 R4 PASS（退化 2 条 < 3）**，代价是 AUC −0.71 / −0.78 pp：C5a 救回 Animal3（32.66→40.35）/ Kiting（68.70→73.79）/ Yacht2（63.48→82.27）、**无新打崩**；但 StreetBasketball1 −40.07 / RaceCar1 −15.57 / Animal4 −15.45 / Sheep2 −10.09 / RcCar4 −8.39 / Sheep1 −5.08 / RcCar3 −4.69（7 条掉 > 2 pp，只有 4 条涨 > 2 pp）。
- **A9 ≡ A7**（重捕 Z0 门 @0.50 是 no-op）⇒ C2 与 C2b 逐位相同。

### 四、否定性结论的中间量

- **分数不可比 ⇒ argmax 规则失效**：按「A3 − A0h 的逐序列 AUC 差」分组，**G+（A3 高 > 5 pp，11 条）**里 A0h 的 `norm_score` 均值 **0.600 ≈ A3 的 0.603**，C1 / C5a 仍各选 A0h **50.4% / 50.7%** 的帧；G−（A0h 高 > 5 pp，5 条）58.5% / 60.6%；G0（差 ≤ 5 pp，54 条）50.6% / 49.9% ⇒ `norm_score` 在**不同裁剪路径**之间没有判别力（纯底座自信地算错）。
- 分数差分布（top1 − top2）：C1 / C5a p50 = 0.049、28.2% 的帧 < 0.02；C2 / C2b / C3 / C5b p50 ≈ 0.010~0.011、58.5~62.1% 的帧 < 0.02（几乎并列）。
- 臂切换次数（70 序列合计）：C1 5884 / C5a 5556 / C3 9341（逐帧抖动大）；回退类 C4a 365 / C6 230。

### 五、Blind 离线泛化（只报，不选）

- A0 66.36 / A3 65.58（退化 7）/ A9 66.40（7）/ D1 64.84（8）；C1 67.89（退化 2）/ C2b 68.02（2）/ **C4a 68.85（0）/ C4b 68.85（0）/ C4c 68.42（0）/ C6 68.87（0）** / C5a 67.27（1）。
- 「A3 健康用 A3、不健康回退纯底座」在 Blind 上比 A0 高 **2.05~2.50 pp**、比 A3 高 2.84~3.29 pp，且 R4 退化 **0 条**；但 Dev 上这类规则 ≈ A3（C4a +0.05 pp、C6 −0.05 pp）⇒ **Dev 无增益**。C2 / C3 / C5b 需要 A7 / W7 的 Blind 结果（本轮不跑推理）⇒ 不可算。

### 六、阶段 2 与后续候选（未实现）

- 阶段 2（harness 内实装多路择优 + 全 70 真臂在线确认）**未触发**：阶段 1 无规则过成功判据。
- 后续候选（须先落规格再跑）：① 回退类规则 + 几何一致性；② 两段式 GMC；③ 陀螺 / IMU 前馈、硬件光流、学习式门控（需硬件或训练）。

### 七、产物

- 规格 `docs/18-第九波-离线组合研究.md`（跑前落盘）/ 结果 `docs/19-第九波-离线组合结果.md`（机器生成，md5 `6a41df61…`）；脚本 `scripts/wave9/{offline_select.py,run_offline.sh,harness_wave9_report.py}`（服务器 `code/wave9/` md5 一致）。
- 服务器：`out/harness/C*/`、`out/harness/judge_wave9/`、`out/harness_blind/C*/`、`out/harness_blind/judge_blind_wave9/`、`out/harness/wave9_report.md`、源臂 md5 记录 `out/harness/wave9_src_md5.txt`。
- 回灌：本沙箱对 `workspace/cache/gimbal-sot/` 只读 ⇒ 落 `/tmp/wave9_20261214/sync/`（129 文件；逐帧结果留在服务器，附 `wave9_C_*_files_md5.txt`）。
- **纯 CPU 离线；未跑推理 / 未训练 / 未改判据 / 未改既有脚本 / 未 git add·commit·push**。

## §18（2026-12-14）· 第九波 B：回退 + 几何一致 / 共识 组合规则（离线）

### 一、触发与口径（`docs/20` 跑前落盘，跑后一字未改）

- 第九波 A（§17）：C4a 近 A3 的 AUC（69.85 / 退化 4）；C5a 首次 R4 PASS（退化 2）但 AUC 69.09；根因 = `norm_score` 跨裁剪路径不可比。
- **假设**：把「A3 健康才用 A3，否则回退」与「几何一致性 / 共识（medoid，不依赖分数）」预先组合。
- **7 条预注册规则**（阈值写死、不扫）：**F1** 回退 + 几何连续（θ=0.35）；**F2** 回退 + 单帧状态触发（θ=0.35 且 `ambiguous=0` 且 GMC 未被拒）；**F3** 带回差的回退（θ_in 0.35 / θ_out 0.45 / 连续 2·3 帧）；**M1** 纯几何连续（不用分数）；**M2** 三臂 medoid {A0h, A3, A7}；**M3** 七臂 medoid {A0h, A3, A7, A9, W7, D1, D3}；**M4** 仅 TRACK 的 medoid + 保持。Blind 侧只跑 F1 / F2 / F3 / M1 + **M4b**（池 {A0h, A3, A9, D1}）。
- 🔴 本轮规则是在看过第九波 A 的 **Dev** 结果之后设计的（**Dev 自适应搜索**）⇒ Dev 数字偏乐观；Blind 只报泛化、不得用于选规则。
- 成功判据同 §17：**全 70 序列 R4 退化 < 3 条 且 AUC > A3 的 69.80**。纯 CPU 离线，不跑推理。

### 二、Dev 结果（全 70 序列 / 15777 帧，覆盖率均 1.0）

| 合成臂 | 规则 | AUC | 跟丢% | R4 退化 | B1 / B2 / B3 | 选中来源占比 | 切换次数 |
|:--|:--|--:|--:|--:|:--|:--|--:|
| F1 | 回退 + 几何连续 | 69.80 | 9.65 | 5 | ✅❌❌ | A3 100.0% | 0 |
| F2 | 回退 + 单帧状态触发 | 69.85 | 9.72 | 4 | ✅❌❌ | A3 94.5% / A0h 5.5% | 381 |
| F3 | 带回差的回退 | 69.72 | 9.99 | 3 | ✅❌❌ | A3 94.0% / A0h 6.0% | 79 |
| M1 | 纯几何连续 | 69.80 | 9.65 | 5 | ✅❌❌ | A3 100.0% | 0 |
| M2 | 三臂 medoid | 69.87 | 10.25 | 4 | ❌❌❌ | A0h 10.5% / A3 73.3% / A7 16.2% | 3327 |
| M3 | 七臂 medoid | 69.76 | 10.01 | 4 | ❌❌❌ | A0h 4.2% / A3 53.4% / A7 20.4% / W7 7.1% / D1 12.9% / D3 1.9% | 6311 |
| M4 | 仅 TRACK 的 medoid + 保持 | **70.00** | 9.98 | 4 | ✅❌❌ | A0h 6.9% / A3 51.6% / A7 19.5% / W7 7.1% / D1 13.1% / D3 1.9% | 6261 |

参照：A3 = 69.80 / 9.65% / 退化 5 条；C4a = 69.85 / 9.74% / 4 条；C5a = 69.09 / 11.55% / 2 条。一级红线：R1 / R2 / R3 / R5 PASS、**R4 FAIL**；帕累托前沿（Dev）= **{A3, C4a, F1, F2, M1, M2, M4}**。

### 三、结论

- 🔴 **未达成成功判据**：7 条规则无一同时满足「R4 退化 < 3 且 AUC > A3 69.80」。按（R4 → 退化条数 → AUC）最好的是 **F3 = 69.72 / 9.99% / 退化 3 条**（Animal3 / Kiting / Surfing04；救回 Animal2、Yacht2，无新打崩）——3 条仍不 < 3。AUC 最高 **M4 = 70.00（+0.20 pp）/ 9.98% / 退化 4 条**（Animal2 / Animal3 / Horse1 / Surfing04）。
- 次优（退化 < 5 且 AUC ≥ 69.80）：F2 69.85 / 4 条、M2 69.87 / 4 条、M4 70.00 / 4 条 ⇒ 都比 A3 少 1 条退化，**都没进 `< 3`**。
- 累计：真臂 56 个 + 第九波 A 10 条 + 第九波 B 7 条，**只有 C5a / C5b（各 2 条）过 R4，且 AUC 都低于 A3**。

### 四、否定性结论的中间量

- **F1 ≡ M1 ≡ A3（逐帧全选 A3）**：「与上一帧已输出框 IoU 更大者」对主臂**粘滞**——A3 不健康的帧上，A3 自己的框与上一帧输出更连续 ⇒ 几何连续规则退化成「永远用主臂」（回退片段 0、切换 0）。
- F2 ≈ C4a（69.85 / 4 条；A3 94.5% / A0h 5.5%；228 个回退片段，长度 p50 1 帧 / p90 9 / max 72；切换 381）。
- F3（回差）：A3 94.0% / A0h 6.0%；42 个片段、p50 15 帧 / p90 47.8 / max 79；切换 79。vs A3：Yacht2 +15.08、Animal2 +8.15；掉 Surfing12 −9.28 / Sheep1 −5.21 / Animal4 −5.19 / RcCar3 −3.28 / Yacht4 −3.00。
- M2 / M3 / M4：medoid 逐帧抖动大（切换 3327 / 6311 / 6261）；M3 / M4 新打崩 `Horse1`（M4 −8.05 pp），M4 救回 Kiting（+3.14）/ Yacht2（+19.03）/ Animal2（+4.15）仍退化 4 条。
- **共识（medoid）不依赖分数，仍给不出 (AUC > 69.80, 退化 < 3) 的点** ⇒ 「多臂择优」这条路的 Dev 上限就是帕累托前沿 {A3 (69.80, 5) / C4a (69.85, 4) / M4 (70.00, 4)}。

### 五、Blind 离线泛化（只报，不选）

- A0 66.36 / A3 65.58（退化 7）/ A9 66.40（7）/ D1 64.84（8）；C4a 68.85（0）/ C5a 67.27（1）；**F1 ≡ M1 ≡ A3 65.58（7）**；**F2 68.85（0）/ F3 68.88（0）/ M4b 69.04（1）**。
- 回退类在 Blind 上稳定 +3.3 pp（vs A3）且退化 0~1 条，**Dev 无增益**；M2 / M3 / M4 需 A7 / W7 的 Blind 结果（本轮不跑推理）⇒ 不可算。

### 六、阶段 2 与成本

- 阶段 2（harness 内实装多路择优 + 全 70 真臂在线确认）**未触发**：阶段 1 无规则过门 ⇒ 未改 `src/gimbal_harness.py`、未跑真臂。
- 🔴 **成本**：离线模拟 = 每帧 k 条独立跟踪路径（模板固定、裁剪历史各自独立）⇒ 在线 **k×** 推理（F 类 2×、M2 3×、M3 / M4 7×）；「按需回退」会让回退臂裁剪历史断档，与离线不等价。

### 七、产物

- 规格 `docs/20-第九波B-组合规则二.md`（跑前落盘）/ 结果 `docs/21-第九波B-离线组合结果.md`（机器生成，md5 `5000cb0d…`）；脚本 `scripts/wave9/{offline_select_b.py,run_offline_b.sh,harness_wave9b_report.py}`（服务器 `code/wave9/` md5 双侧一致）。
- 服务器：`out/harness/{F1,F2,F3,M1,M2,M3,M4}/`、`out/harness/judge_wave9b/`、`out/harness_blind/{F1,F2,F3,M1,M4b}/`、`out/harness_blind/judge_blind_wave9b/`、`out/harness/wave9b_report.md`。
- 回灌：本沙箱对 `workspace/cache/gimbal-sot/` 只读 ⇒ `/tmp/wave9b_20261214/sync/`（91 文件，md5 全 OK；逐帧结果留服务器）。
- **纯 CPU 离线；未跑推理 / 未训练 / 未改判据 / 未改既有脚本 / 未 git add·commit·push**。

## §19（2026-12-14）· 第十波：序列级健康度回退 + 两段式 GMC

### 一、触发与口径（`docs/22` / `docs/23` 跑前落盘，跑后一字未改）

- 第九波 A/B（§17 / §18）：参数空间与「多臂逐帧择优」都到上限 —— Dev 帕累托 {A3 (69.80, 退化 5) / C4a (69.85, 4) / M4 (70.00, 4)}；首个 R4 PASS = C5a (69.09, 2) 但 AUC 低 0.71 pp。根因：`norm_score` 跨裁剪路径不可比；几何连续对主臂粘滞。
- 第十波换方向 = **上「新组件」**，两条互相独立的线（各自单变量、各自判据）：
  - **线 ①** 序列级「健康度回退」（纯 CPU 离线）：用 harness 自己的诊断量（`ambiguous` / `size_frozen` / GMC 拒绝码）在**序列前段**判「外挂是否健康」，不健康就**整段后半程**回退 A0h（单向 / 滚动两式）。GT-free。
  - **线 ②** 两段式 GMC（`gmc_two_stage`，底座 A3）：DS2 粗估 `M1` → 上一帧按 `M1` 对齐 → **全分辨率**估残差 `M2`（强制置信门控 + 目标框排除，LK win 15 / level 1）⇒ `M = M2 ∘ M1`；残差不可信（门限不过或 `|d2| > 4 px`）⇒ **回退现有全分辨率单级 GMC**（不是「不做 GMC」）。
- 成功判据与前几波一字不差：**DTB70 全 70 序列 R4 退化 < 3 条 且 AUC > A3 的 69.80**（R4 不放宽；判据 / 常量不改；Dev = DTB70；Blind 只报泛化）。
- 🔴 线 ① 的规则与阈值是在看过第八 / 九波 **Dev** 结果后设计的（**Dev 自适应搜索**）⇒ Dev 数字偏乐观。

### 二、线 ①：序列级健康度回退（离线；**未改进**）

| 合成臂 | 规则（N / 阈值 amb·frozen·gmc_rej） | AUC | 跟丢% | R4 退化 | B1–B3 | 切换序列数 |
|:--|:--|--:|--:|--:|:--|--:|
| K1 | 第 100 帧单向 / 0.05·0.30·0.30 | 69.74 | 10.01 | 4 | ❌❌❌ | 6 |
| K2 | 第 100 帧单向 / 0.10·0.50·0.50 | 69.67 | 9.77 | 5 | ✅❌❌ | 2 |
| K3 | 第 200 帧单向 / 0.05·0.30·0.30 | **69.82** | 9.51 | 4 | ✅❌❌ | 3 |
| K4 | 第 200 帧单向 / 0.10·0.50·0.50 | 69.80 | 9.65 | 5 | ✅❌❌ | 0（≡A3） |
| K5 | 滚动（每 50 帧用最近 100 帧重判，可切回） | 68.58 | 12.11 | **3** | ❌❌❌ | 13 |

参照：A3 = 69.80 / 9.65% / 退化 5 条；A0h = 67.21 / 14.83% / 0 条。

- **结论**：K1–K5 **无一过门**；按（R4 → 退化条数 → AUC）最好 = K5（68.58 / 退化 3，仍 FAIL），AUC 最高 K3 = 69.82（+0.02 pp，噪声内）/ 退化 4。
- **中间量（否定性结论的量化）**：
  - A3 退化 5 条 = Animal2 / Animal3 / Kiting / Surfing04 / Yacht2。`gmc_rej_rate` 在**全部 70 条**上恒为 0（**零区分度**）；`amb_rate` 退化组中位 0.000(w100) / 0.020(w200) / 0.039(full) vs 其余 0.000 ⇒ 几乎无区分度；`frozen_rate` **有**区分度（退化组中位 0.070 / 0.164 / 0.256 vs 其余 0.010 / 0.040 / 0.042）但**命中只有 1–2 / 5、误切 2–11 条**。
  - 典型误切：`Animal4`（frozen_rate 0.62，但 A3 40.58 ≫ A0h 23.78）；被切序列的 A0h−A3 AUC 合计 **−4.79 ~ −136.20 pp** ⇒ 序列级回退把 A3 的正收益一并切掉。
  - 漏切：K1 漏 4 / K2 漏 5 / K3·K5 漏 3（Kiting / Surfing04 / Yacht2 在任何窗口都判不出来）。
- **Blind（只报，不选）**：K1 66.03(7) / K2 66.05(7) / K3 65.64(6) / K4 65.59(7) / **K5 68.12(2, R4 PASS)**；对照 A0 66.36 / A3 65.58(7)。滚动式 K5 在 Blind 上 +2.54 pp 且退化 2 条，但 Dev 上 68.58（−1.22 pp）⇒ **Dev / Blind 再次背离**，不可选。

### 三、线 ②：两段式 GMC（实现 + 全 70 验证；**未改进**）

- **实现**（本地 `src/gimbal_harness.py`，md5 `51dd0e12…`，服务器 `src/` 双侧一致）：`HarnessConfig` 新增 5 个 `gmc_two_stage*` 键（默认关闭）+ `GimbalTrackerWrapper._gmc_two_stage()` + 12 个逐帧 diag 字段；`GlobalMotionCompensator.estimate()` 只加 `win_size` / `max_level` 关键字（默认 21 / 3 = 既有行为）。`gmc_two_stage=False` 时单级路径**逐字未改**。
- **回归（必做，已过）**：A3cur（改动前代码）vs A3new（改动后代码）**70/70 序列 `results/<seq>.txt` md5 全一致**，AUC 逐位相同（`0.6979932009129121`）、跟丢 `0.0965329276795335`；A3cur vs 历史 A3（2026-12-10 产物）同样 **70/70 md5 一致** ⇒ 本波之前无代码漂移。
- **臂结果**（全 70 / 15777 帧，覆盖率 1.0）：

| 臂 | 第一段拒绝率 | 第二段拒绝率 | 第二段采用率 | 回退单级率 | \|d1\| p50–p95 | \|d2\| p50–p95 | AUC | 跟丢% | R4 退化 | B1–B3 | ms/帧 |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|--:|
| A3（= A3cur = A3new） | — | — | — | — | — | — | 69.80 | 9.65 | 5 | ✅❌❌ | 27.8 / 31.7 |
| G1 | 0.03% | 7.70% | 84.00% | 16.00% | 3.75–32.68 | 0.58–5.61 | 69.35 | 10.69 | 6 | ❌❌❌ | 42.8 |
| G2 | 0.03% | 7.70% | 84.00% | 15.97% | 3.75–32.68 | 0.58–5.61 | 69.35 | 10.69 | 6 | ❌❌❌ | 42.1 |

- **结论**：G1 / G2 **均未过门**（AUC 69.35 < 69.80，R4 退化 6 条 > 3）。**两段式没有修掉 DS2 的病**：救回 Animal3（+8.40）/ Kiting（+5.17），却新打崩 Horse1（−7.73）/ Horse2（−15.99）/ Surfing06（−8.18），且 Surfing12（−19.29）、RcCar4（−12.84）、Surfing04（−6.69）继续掉。
- **中间量**：
  - 第一段（DS2 粗估）几乎从不拒绝（15707 帧里只 4 帧，码 7 = 内点数不足）⇒ **G1 与 G2 只差 1 条序列 3 帧**（Skiing1；69/70 序列 md5 一致）⇒ 「第一段被拒怎么办」这个变量**无杠杆**。
  - 第二段在 92.28% 的帧上有效、84.00% 被采用；被拒 7.70%（码 4 内点率不足 649 帧 / 码 5 覆盖度不足 560 帧，**无**码 6 残差）；另有 1300 帧（占第二段有效帧 8.97%）因 `|d2| > 4 px` 被丢弃。
  - 残差本身很小（已采用帧 `|d2|` p50–p95 = 0.48–3.06 px）⇒ **「DS2 的失败来自低分辨率估计不准」这个假设被否定**：粗估误差只有 ~0.5 px 量级，补上之后 Surfing12 / Horse1 / Horse2 仍然崩 ⇒ DS2 打崩这些序列的机理不是「估不准」，而是**该不该补偿 / 补偿量本身**的问题（与 §16 结论一致）。
  - 时延：服务器 FP32 均值 27.8–31.7 → 42.1–42.8 ms/帧（A3cur 与 A3new 产物逐位相同却差 4 ms ⇒ 机器负载噪声约 ±4 ms）；**板端未测**。
- 未过门 ⇒ **未跑 Blind 真臂**。

### 四、累计与下一步

- 累计：真臂 56 + 第九波 A 10 + 第九波 B 7 + 第十波 A 5（离线）+ 第十波 B 2（真臂）⇒ **仍无 (AUC > 69.80, 退化 < 3) 的点**；累计唯一 R4 PASS 的仍是离线合成 C5a / C5b（各 2 条，AUC 69.09 / 69.02）。
- 🔴 **两条新组件路线都给出否定性结论**：① 序列级健康度回退 —— 诊断量里只有 `frozen_rate` 有区分度但命中 1–2/5、误切 2–11；② 两段式 GMC —— 残差量级 0.5 px，补不回来。
- 下一步候选（**需用户决定**）：陀螺 / IMU 前馈（真实角运动信号，替代视觉 GMC）、硬件光流、业务自训检测器 + 类别锁，或把 R4 的「退化 < 3」放到**业务口径**（跟丢 / 误锁）上重新标定。

### 五、产物

- 规格 `docs/22-第十波A-序列级健康度回退.md`（md5 `72f83396…`）/ `docs/23-第十波B-两段式GMC.md`（md5 `299470b1…`），**跑后一字未改**；结果 `docs/24-第十波A-健康度回退结果.md`（md5 `2f8efda9…`）/ `docs/25-第十波B-两段式GMC结果.md`（md5 `0252f256…`，机器生成）。
- 脚本 `scripts/wave10/{offline_health_switch.py,run_offline_health.sh,health_separability.py,harness_wave10a_report.py,regress_a3.py,harness_wave10b_report.py}`（服务器 `code/wave10/` md5 双侧一致）。
- 代码：`src/gimbal_harness.py` 新增两段式（默认关闭；**未实装进交付配置**）。
- 服务器：`out/harness/{A3cur,A3new,G1,G2,K1..K5}/`、`out/harness/judge_wave10b/`、`out/harness_blind/{K1..K5}/`、`out/harness_blind/judge_blind_wave10a/`、`out/harness/wave10b_report.md`、`wave10b_regress.{md,json}`；失败留痕 `out/harness/failed_G1_170222_segfault/`（首次起跑 segfault，未进入跟踪循环）。
- 回灌：本沙箱对 `workspace/cache/gimbal-sot/` 只读 ⇒ `/tmp/wave10_20261214/`（64 MB；K 臂与 A3cur / A3new / G2 不含 diag CSV，G1 含全量 diag）。
- **未训练 / 未下载权重 / 未换底座 / 未导出 / 未上板 / 未改判据 / 未改 `third_party/` / 未 git add·commit·push**。

## §20（2026-12-15）· 第十一波：跟踪器级 TTA（多模板 / 翻转响应融合）

### 一、判据与臂（规格 `docs/26` 跑前落盘，**跑后一字未改**，md5 `545a0296…`）

- 假设：底座 ORTrack-deit_tiny 只用首帧模板、单次前向 ⇒ **不训练 / 不换权重**，每帧 k 条前向在**解码前**对响应图（score / size / offset）取平均，看能否直接抬 AUC。
- 判据（预先固定，⛔ 未放宽）：DTB70 全 70 **AUC ≥ 70.10**（A3 69.80 + 0.30）**且 R4 退化 ≤ 5**（不比 A3 差）。Blind 只报泛化，⛔ 不用于选臂 / 调阈值；臂数固定 5 个，不扫阈值、不加臂。
- 臂（单变量 = TTA 方式，底座 / 四道防线 / 帧 / 初始化 / 判据全同）：T3 = A3 + `flip`；T1 = A3 + `dual_static`；T2 = A3 + `dual_refresh`；T4 = A3 + `dual_flip`；**A0t = A0h + `dual_static`**（A0 passthrough 不走融合路径；R1 已证 A0h ≡ A0）。
- 开关 `tta_mode ∈ {none, dual_static, dual_refresh, flip, dual_flip}`（默认 `none`）；常量 `TTA_CALIB_START=30 / TTA_CALIB_END=60 / TTA_REFRESH_MARGIN=0.05` ⇒ T1 候选窗口 = 帧 30–58（取 `tta_s0` 最高帧），第 59 帧冻结，第 60 帧起 T1 首次参与前向；`dual_refresh` 在帧 ≥ 60 且 `tta_s0 ≥ z2_src_score + 0.05` 时替换 T1。
- 🔴 臂的选择与常量都在 **Dev（DTB70）** 上做的 ⇒ Dev 数字偏乐观。

### 二、回归（必做，PASS）

新代码重跑 A3（`out/harness/A3new11`）vs 改动前 `A3`：**70/70 `results/<seq>.txt` md5 一致**（AUC 69.80 / 跟丢 9.65% 逐位相同）⇒ `tta_mode=none` 路径零行为变化（`out/harness/wave11_regress.{md,json}`）。

### 三、臂表（DTB70 全 70；机器生成报告 `docs/27`）

| 臂 | tta_mode | AUC | ΔAUC vs A3 | 跟丢 | R4 退化 | B1–B3 | ms/帧 | 两路分数相关性 | 判据 |
|:--|:--|--:|--:|--:|--:|:--|--:|--:|:--|
| A3（参照） | none | 69.80 | — | 9.65% | 5 | ✅❌❌ | 28.3 | — | — |
| **T1** | dual_static | **70.14** | **+0.34** | 10.20% | 6 | ❌❌❌ | 33.3 | r(s0,s1)=0.853 | ❌ AUC 达标但退化 6 > 5 |
| T2 | dual_refresh | 69.88 | +0.08 | 10.38% | 6 | ❌❌❌ | 35.9 | r(s0,s1)=0.849 | ❌ |
| T3 | flip | 54.01 | −15.79 | 20.85% | 59 | ❌✅❌ | 54.5 | r(s0,sf)=**−0.668** | ❌ |
| T4 | dual_flip | 57.50 | −12.30 | 16.99% | 58 | ❌✅❌ | 58.7 | r(s0,s1)=0.838 / r(s0,sf)=−0.627 | ❌ |
| A0t | dual_static（A0h 底） | 67.88 | **+0.67 vs A0** | 15.58%（A0 14.83%） | 2 | ❌❌❌ | 15.1 | r(s0,s1)=0.846 | — |

（A3 的 ms/帧 取本轮同负载的 `A3new11` = 28.3；旧 `A3` 产物为 34.5 ⇒ 机器负载噪声约 ±4 ms。）

### 四、结论：**未改进**

- 无任何臂同时满足两条判据。最好臂 **T1**：AUC 70.14 ≥ 70.10 ✅，但 R4 退化 **6 > 5** ❌（救回 Kiting，却新打崩 Motor1 / Surfing06）。
- A0t：底座本身 **+0.67 pp**（67.21 → 67.88），但跟丢 14.83% → 15.58%、逃逸帧 558 → 590 ⇒ 增益不干净。
- ⛔ 未跑 Blind（无臂达标）。

### 五、中间量（机理，别再重踩）

1. 🔴 **翻转路崩的根因不是「TTA 无效」，而是两条路不同坐标**：离线自检（`out/harness/wave11_flip_equivariance.txt`）显示「模板+搜索翻转 → 前向 → 沿宽度翻回」后的响应图与原响应图**恒定错位 1 格**（3 组 crop 平移 × 2 帧全部如此）：`corr(sf, flip(s0))` 在 x 平移 **+1** 时最大（r = 0.99），不位移时只有 0.25–0.74。翻转路峰值恒在原峰值左侧 1 格（16 px / 256 crop ≈ 0.25 个目标宽）。后果：融合图**双峰** ⇒ `tta_s0` 与 `tta_sf` 在融合峰值处**负相关 −0.668**、50.3% 的帧两路差 > 0.2、44.6% 的帧融合峰被砍到 < 0.8 ⇒ `norm_score` 系统性偏低 ⇒ A3 状态机（门限按单路分数标定）误判低置信 → REDETECT 风暴（T3 2005 帧 / T4 1952 帧）。
2. **双模板两路高度一致，融合本身良性**：T1 / T2 的 `|s0−s1|` p50 = 0.042 / 0.045、p90 = 0.135 / 0.143；融合后峰值**不降反升**（融合峰/原峰 p50 = 1.013 / 1.016），只有 1.2% 的帧峰被砍到 < 0.8。**失效只发生在两路分歧帧**（|Δ| > 0.2 占 3.7% / 4.2%）：这些帧 `norm_score` p50 0.524 / 0.535（其余 0.666 / 0.669），非 TRACK 占比 16.5% / 13.8%（其余 3.5% / 4.1%）⇒ 分歧帧就是状态机被打崩的地方。
3. **救回 / 打崩（vs A3，±5 pp）**：T1 救回 5 条（Surfing12 +18.2 / Yacht2 +12.3 / Kiting +9.4 / MountainBike1 +7.7 / BMX5 +5.2）、打崩 2 条（RaceCar1 −15.0 / Motor1 −8.7）；T2 救回 6 条（另 +RaceCar1 +9.8）、打崩 4 条（Surfing04 −18.4 / Motor1 −8.7 / RcCar4 −8.2 / Animal4 −8.0）；T3 救回 1 条、打崩 66 条；T4 救回 2 条、打崩 58 条。
4. **刷新（T2）是双刃剑**：RaceCar1 由 T1 的 −15.0 变 +9.8（救回），但 Surfing04 由 T1 的 56.0 掉到 35.1（ce_p50 7.0 → 23.3 px）。Surfing04 上 T2 在第 62 帧刷新（`tta_s0` 0.731 ≥ 0.673 + 0.05），此后 `norm_score` 反而**更高**（0.69–0.73 vs T1 的 0.50–0.59）⇒ **自信地算错**（两路一致地错，状态机不触发）。
5. **T1 来源帧**：70/70 序列都建立；来源帧中位 40（30–58），来源分数中位 0.764。T2：100 次建立/刷新事件（30 次刷新），来源帧中位 51（最大 360），分数中位 0.815。T4：67/70 建立（3 条序列标定窗口内无 TRACK 帧）。
6. **A0t 侧**：两路一致性同样良好（|Δ| p50 0.041，融合峰比 1.010），非 TRACK 占比 0%（无状态机）⇒ 底座 +0.67 pp 是「融合本身」的净增益，但**没有四道防线兜底时跟丢率反而变差**（14.83% → 15.58%）。

### 六、产物 / 未做 / 待用户决定

- 规格 `docs/26`（md5 `545a0296…`，跑后未改）｜结果 `docs/27`（机器生成，md5 `df59b924…`）｜脚本 `scripts/wave11/{harness_wave11_report.py, diag_flip_equivariance.py, diag_path_agreement.py}`（服务器 `code/wave11/` md5 双侧一致）｜代码 `src/gimbal_harness.py`（md5 `034932fc…`，服务器双侧一致；改动前版本备份 `out/harness/wave11_backup/gimbal_harness_wave10_orig.py`）。
- 服务器：`out/harness/{A3new11,T3,T1,T2,T4,A0t}`、`judge_wave11/`、`wave11_regress.{md,json}`、`wave11_report.md`、`wave11_path_agreement.txt`、`wave11_flip_equivariance.txt`；冒烟目录 `out/harness/smoke_{flip,dual_static}`（各 2 条序列，未删）。
- 回灌：`/tmp/wave11_20261215/`（62 MB；本沙箱 `workspace/cache/gimbal-sot/` 只读）。
- ⛔ 未跑 Blind；未训练 / 未下载权重 / 未换底座 / 未导出 / 未上板 / 未改判据 / 未改 `third_party/` / 未 git add·commit·push。
- 🔴 **待用户决定**：翻转路「翻回后再沿 x roll 1 格」的对齐变体（离线 r=0.99）是否立为新臂 —— 本轮**未跑**（臂已预先固定、不加臂）；若要做须重新落规格。

## §21（2026-12-15）· 第十二波：翻转对齐修复 + 一致性门控融合 + T1/A0t 泛化

> 规格 `docs/28`（跑前落盘、跑后未改）｜结果 `docs/29`（机器生成）｜单变量 = TTA 方式，底座 A3，四道防线 / 帧 / 初始化 / 判据全同。
> 判据与第十一波一致：DTB70 全 70 **AUC ≥ 70.10 且 R4 退化 ≤ 5**（不放宽）；🔴 臂与常量在 Dev 上选 ⇒ Dev 数字偏乐观；Blind 只报泛化。

### 一、臂表（预注册 T5 → T3f → T4f，一次一个）

| 臂 | tta_mode | AUC | ΔAUC vs A3 | 跟丢 | R4 退化 | B1–B3 | ms/帧 | 判据 |
|:--|:--|--:|--:|--:|--:|:--|--:|:--|
| A3（参照，A3new12） | none | 69.80 | — | 9.65% | 5 | ✅❌❌ | 28.3 | — |
| T1（第十一波） | dual_static | 70.14 | +0.34 | 10.20% | 6 | ❌❌❌ | 33.3 | ❌ |
| **T5** | dual_gated（IoU ≥ 0.5） | 69.76 | −0.04 | 10.27% | 6 | ❌❌❌ | 35.6 | ❌ |
| **T3f** | flip_aligned | 68.22 | −1.58 | 13.77% | 6 | ❌❌❌ | 41.1 | ❌ |
| **T4f** | dual_flip_aligned | 69.08 | −0.72 | 12.59% | 7 | ❌❌❌ | 46.4 | ❌ |

（ms/帧 = 服务器 RTX 4090 D FP32 均值，**不是板卡数**；A3 退化 5 条与 B 门取本波同代码的 `A3new12`。）

### 二、回归 + 翻转对齐自检（硬门，均过）

- A3new12 vs A3：**70/70 序列 `results/<seq>.txt` md5 一致**（`out/harness/wave12_regress.json`）⇒ 默认 `tta_mode=none` 的既有路径逐字不变。
- 翻转对齐自检（`scripts/wave12/diag_flip_aligned.py`，BMX3，6 组 crop 平移 × 3 帧 = 18 组，复用 harness 同一 `flip_back_aligned()`）：修复前 `corr(s0, flip(sf))` = 0.2496~0.7864 → **修复后 `corr(s0, roll(flip(sf), +1))` = 0.9524~0.9969（中位 0.9913），18/18 PASS**；两路解码框 IoU 0.84~0.98、中心差 ≤ 0.18 格 ⇒ offset 的 x 符号换算正确。

### 三、结论：**未改进**（无臂达标）

- T5（门控）：AUC 70.14 → 69.76，退化仍 6；T3f：T3 的 54.01 → **68.22（+14.21 pp）**、REDETECT 帧 2005 → 658，但仍 −1.58 vs A3、跟丢 9.65% → 13.77%；T4f：69.08 / 退化 7（三臂最差）。

### 四、中间量（机理，别再重踩）

1. 🔴 **「框一致」≠「分数一致」**：T5 的 IoU ≥ 0.5 门控在 T1 路存在的 11577 帧里放行 **11334 帧（触发率 97.9%）**，两路解码框 IoU p50 = 0.949 / p10 = 0.831；而真正打崩状态机的**分歧帧**（`|tta_s0 − tta_s1| > 0.2`，446 帧 = 3.9%，非 TRACK 21.5% vs 一致帧 4.1%，norm_score p50 0.529 vs 0.666）里**仍有 324 帧被融合** ⇒ 第十一波「失效集中在分歧帧」的判别量是**分数差**，不是框 IoU，0.5 的 IoU 门拦不住。T5 vs T1：救回 RaceCar1 +14.6，打崩 Surfing12 −15.2 / Yacht2 −11.1 / Surfing04 −8.3 / MountainBike1 −7.7 ⇒ 拦掉 243 帧融合只是换了条轨迹。
2. 🔴 **翻转对齐 bug 已修好，但翻转 TTA 本身仍不过门**：修复后两路分数相关 **−0.668 → +0.951**、融合峰/原峰比中位 0.833 → 0.998、逐帧 `corr(s0, sf)` p50 0.992（min 0.816）；但 T3f 仍 −1.58 pp vs A3、退化 6（救回 Animal2 +19.4；新打崩 StreetBasketball3 −36.6 / StreetBasketball1 −28.6 / Surfing12 −21.4 / Zebra −11.4）⇒ **对齐只消除「双峰」，不消除「翻转路与单路的分数口径不同」**（融合后峰值 0.6488 仍略低于原峰 0.6503）。
3. **T4f = 两处损失叠加**：69.08（−0.72 vs A3）、退化 7（新增 RcCar4 65.66→44.31、Surfing12 27.41→21.41）；两路一致时融合峰比 1.007，分歧帧 3.3%。
4. **TTA 线在现有底座 + 判据下没有过门点**：T1 70.14 / 6、T5 69.76 / 6、T3f 68.22 / 6、T4f 69.08 / 7 ⇒ 无 (AUC ≥ 70.10, 退化 ≤ 5) 的点；A0t 的 +0.67 pp（底座）也不干净（跟丢 14.83% → 15.58%）。

### 五、Blind（UAV123 71 条，**只报泛化**）

| 臂 | AUC | 跟丢 | R4 退化 |
|:--|--:|--:|--:|
| A0（passthrough，基线） | 66.36 | 12.40% | 0 |
| A3 | 65.58 | 12.94% | 7 |
| A9 | 66.40 | 12.32% | 7 |
| D1 | 64.84 | 12.60% | 8 |
| **T1**（A3 + dual_static） | **65.57** | 11.70% | 7 |
| **A0t**（A0h + dual_static） | **66.07** | 11.88% | 4 |

- **T1：Dev +0.34 pp（A3 69.80 → 70.14）→ Blind −0.01 pp（A3 65.58 → 65.57），退化条数不变（7）** ⇒ 多模板融合的 Dev 增益**不迁移**。
- **A0t：Dev +0.67 pp（A0 67.21 → 67.88）→ Blind −0.29 pp（A0 66.36 → 66.07），退化 0 → 4 条**（新退化 `uav_car4_s` / `uav_car9` / `uav_uav4` / `uav_uav6`）⇒ 「融合本身」的净增益在 Blind 上**为负**（跟丢率 12.40% → 11.88% 略好，但 AUC 降）。
- 本波重算的 A0 / A3 / A9 / D1 与既有 Blind 参照**逐位一致**（66.36 / 65.58(7) / 66.40(7) / 64.84(8)）⇒ 口径未变。
- 🔴 Blind 数字**未**用于选臂 / 调阈值 / 改判据；T5 Blind 未跑（T5 未达标 + 时间盒）。

### 六、产物 / 未做 / 待用户决定

- 规格 `docs/28`（跑前落盘，跑后未改）｜结果 `docs/29`（机器生成）｜脚本 `scripts/wave12/{diag_flip_aligned.py, harness_wave12_report.py}`（服务器 `code/wave12/`，md5 双侧一致）｜代码 `src/gimbal_harness.py`（md5 `f937def6…`，服务器双侧一致；本波起点 = `034932fc…`）。
- 服务器：`out/harness/{A3new12,T5,T3f,T4f}`、`judge_wave12/`、`wave12_regress.{md,json}`、`wave12_flip_aligned.txt`、`wave12_report.md`；`out/harness_blind/{T1,A0t}` + `judge_wave12/`。
- 回灌：`/tmp/wave12_20261215/`（本沙箱 `workspace/cache/gimbal-sot/` 只读）。
- ⛔ 未跑 T5 Blind（T5 未达标）；未训练 / 未下载权重 / 未换底座 / 未导出 / 未上板 / 未改判据 / 未改 `third_party/` / 未 git add·commit·push。
- 🔴 **待用户决定**：TTA 线（多模板 / 翻转 / 门控）在 A3 底座 + 现有判据下已无过门点 ⇒ 是否**停止 TTA 方向**，转向陀螺 / IMU 前馈、硬件光流或业务自训检测器（新组件）。

## §22（2026-12-15）· 阶段总结：第八~十二波结论与当前状态

> 汇总 `docs/16`~`docs/29`（活章 §16~§21）；人工汇总档 **`docs/30`**（数字取自各波机器生成结果，**未重算、未新增实验**）。

### 一、结论：**无过门点，仍不得当交付配置**

- 基线 **A3 = DTB70 全 70 AUC 69.80 / 跟丢 9.65% / R4 退化 5**（R1/R2/R3/R5 PASS、R4 FAIL）。
- 第八~十二波累计 **66 个真臂 + 22 条离线规则**，无一同时满足成功判据；AUC 最高 **T1 = 70.14 / 退化 6**；唯一 R4 PASS 仍是离线 **C5a / C5b（各 2 条，AUC 69.09 / 69.02 < A3，未实装）**。
- 🔴 **判据两套口径**（均跑前落盘）：第八~十波 `R4 < 3 且 AUC > 69.80`；第十一~十二波 `AUC ≥ 70.10 且 退化 ≤ 5`（`docs/26` §5 / `docs/28` §5）。按更严的 `< 3`，T1（6 条）同样不达标 ⇒ **结论不因口径而变**；是否统一回 `< 3` **待用户确认**。
- **Blind（只报）**：T1 65.57（A3 65.58）、A0t 66.07（A0 66.36，退化 0 → 4）、D1 64.84、K5 68.12(2) ⇒ **Dev 增益不迁移 / Dev·Blind 背离**。

### 二、已否定的假设（带中间量，别再重踩）

1. DS2 子集收益可迁移 ⇒ D1 69.27 < A3 69.80，唯一确定收益 = 时延 −39%。
2. DS2 失败 = 低分辨率估不准 ⇒ 两段式第二段残差 p50–p95 仅 0.48–3.06 px。
3. 按 `norm_score` 逐帧择优 ⇒ 跨裁剪路径不可比（A0h 0.600 ≈ A3 0.603，argmax 仍选 A0h 50.4% 帧）。
4. 几何连续 / 共识回退 ⇒ F1 ≡ M1 ≡ A3（对主臂粘滞）；M4 70.00 / 退化 4（7× 成本）。
5. 序列级健康度能判「外挂不健康」⇒ 只有 `frozen_rate` 有区分度（命中 1–2/5、误切 2–11），`gmc_rej_rate` 全 70 恒为 0。
6. TTA 能抬 AUC ⇒ T1 Dev +0.34 pp / Blind −0.01 pp；A0t Dev +0.67 pp / Blind −0.29 pp 且退化 0 → 4。
7. 翻转路失效只是 bug ⇒ 错位已修（两路相关 −0.668 → +0.951，自检 18/18）仍 −1.58 pp；**框一致 ≠ 分数一致**（IoU 门放行 97.9%，分歧帧 446 帧里仍有 324 帧被融合）。

### 三、状态与待决

- 代码 `src/gimbal_harness.py` md5 `f937def6…`（两段式 GMC + TTA 默认关闭，服务器双侧一致）；A3 回归 **70/70 md5 一致**（第十 / 十一 / 十二波）；**未实装进交付配置**；⛔ 未训练 / 未换权重 / 未换底座 / 未导出 / 未上板 / 未改 `third_party/` / 未改判据常量；**B4 板端时延仍未测**。
- 🔴 **待用户决定方向**（`docs/30` §7）：① 高置信帧旁路运动门 / 尺度守卫 ② 授权训练类 ③ 授权换底座 ④ R4 改业务口径 ⑤ 硬件类（陀螺 / IMU、硬件光流；DTB70 无传感器数据）。
- 🔴 **仓库安全**：remote `ortegahz` 的 URL **内嵌 GitHub PAT** ⇒ 建议改 credential helper / 轮换 token；**未 push**，token 未入库。产物（不入库）`workspace/cache/gimbal-sot/wave8`~`wave12`。

<!-- ===== MEMORY BODY END ===== -->
