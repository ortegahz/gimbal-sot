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

## 1. 当前状态快照（2026-12-08）

### 1.1 工程阶段

| 线 | 状态 | 关键事实 |
|:--|:--|:--|
| **底座选型 + 下载** | ✅ 已收口 | 两个上游以 submodule 挂在 `third_party/`：`TaCo-Tracker@2c9aa91`（P0，RK3588）、`LightFC@97dc340`（P1，Hi3519A/低算力） |
| **结构 / 文档** | ✅ 已收口 | `README.md` + `docs/00~03` + `scripts/bootstrap.sh` + `.gitignore`；本地 2 个提交（`4da59ba` 建库、`0f69240` 忽略 `.idea/`） |
| **记忆库 / skill 体系** | ✅ 本轮建立 | `memory/`（入口 + 索引头 + 活章 + 铁律 + 5 分钟卡 + 归档 + 校验工具）、`skills/`（4 个 skill + REGISTRY + 白名单双部署脚本） |
| **4 项吊舱外挂** | ⬜ 未开工 | 落点已在 `docs/02` 定位到文件/函数；**未写任何自研代码** |
| **端侧导出 / 上板** | ⬜ 未开工 | 路线与验收门见 `docs/03`；**未导出、未上板** |
| **训练 / 混训** | ⬜ 未开工 | 无数据集、无训练脚本、无权重 |

### 1.2 待用户确认（**阻塞项，别自行假设**）

| # | 问题 | 影响 |
|:--|:--|:--|
| 1 | 吊舱是**可见光/红外两路独立切换（单模态输入）**，还是**双光同时输入做融合跟踪**？ | 决定 `docs/02` 第 4 项走「单模型混训」还是「双流融合」；也决定红外数据集的接入方式 |
| 2 | **服务器侧 gimbal-sot 工程目录**用哪个（yolo 用 `/tmp/pycharm_project_a7d966e6`；本工程需新目录或子目录）？ | 决定代码同步与重活落点 |
| 3 | **Hi3519A 板卡与工具链**在哪（yolo 环境里只有 RK3588 两块板）？ | 决定 `docs/03` §2 的 NNIE 路线能否开工 |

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

---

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
| 服务器项目目录 | yolo 用 `/tmp/pycharm_project_a7d966e6`（真实目录）；**本工程目录待用户指定** |
| 服务器数据集根 | `/mnt/data/siping/datasets`（本机只读镜像 `/home/manu/mnt/datasets`） |
| 本机产物区（仓库外） | `/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot/` |
| RK3588 板卡（**两块并存**） | `192.168.0.64` = **EVM3588**（Ubuntu 20.04.6 / librknnrt 2.3.0 / 原实验板）；`192.168.0.211` = **Orange Pi CM5**（Debian 12 / librknnrt 2.2.0）。**口令见 yolo `manu/memory/rules.md` §1b（本仓库不复制明文口令）** |
| 板卡 ↔ host 数据交换 | 板卡挂 host：`mount -t nfs 192.168.0.115:/run/media/manu/SSD960-LOCAL/nfs /mnt/manu -o nolock,soft,timeo=5,retrans=2`（host IP `192.168.0.115`） |
| 交叉编译 | `/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/rk3588/rk3588_cross_toolchain/gcc-buildroot-9.3.0-2020.03-x86_64_aarch64-rockchip-linux-gnu`，前缀 **`aarch64-rockchip-linux-gnu-`**（唯一带 sysroot，glibc 2.29） |
| Hi3519A | **本工作区暂无硬件与工具链**（待补） |
| host 资源 | 用户办公同机（12 核 / 14 GB 级）⇒ **开子代理前必量 `uptime; free -m`**（`rules.md` §八） |

---

## 5. 最新结论（2026-12-08）

1. **选型收口**：`TaCo-Tracker`（P0，RK3588）+ `LightFC`（P1，Hi3519A/低算力），理由与代码级证据见 `docs/01`。
2. **参考文档有 4 条说法与仓库现状不符**（红外分支 / STAM / 双模板隔离 / INT8 零掉点），已逐条核实并写入 `docs/01` §3 与本档 §2。
3. **部署起点**：RK3588 走上游现成链路 `deploy/export_onnx.py` → `deploy/export_rknn.py --target rk3588` → 板上 `deploy/rv1126b_demo_video.py` / `benchmark/rv1126b_benchmark.py`（脚本名里的 `rv1126b` 只是命名，绑定是通用 ctypes 封装）。
4. **改造起点**：先做**不改模型**的两项（GMC/陀螺前馈、迟滞重检测），确认「抖动是不是主因」后再投需要重训的项（倍率放大 + 混训）。
5. **记忆库 / skill 体系**照搬 yolo 的配置方式建立（见 §7、§8 与活章 §3）。

---

## 6. 章节导航表（§编号 → 归档位置）

> 历史正文在 `memory/archive/`。**本表是唯一检索入口**；引用一律写「§编号」或 `archive/<卷>:<卷内行号>`，
> **不要写 `memory.md` 的裸全局行号**（新增章节会让它整体平移）。

<!-- ===== NAV AUTO-GENERATED START ===== -->

### 6.1 主档正文分卷索引（`memory/archive/`）

（暂无归档卷；活章在 `memory.md` 的 BODY 区，见 §6.2）

### 6.2 主档正文全量章节索引（§编号 → 文件 + 行号）

| § | 标题（简） | 文件 | 起始行 |
|:--|:--|:--|--:|
| §1 | 工程建立：gimbal-sot 仓库 + 两个上游底座 submodule + 文档骨架 | `memory.md` | 191 |
| §2 | 代码级核实：参考文档 4 条说法与两个仓库现状不符 | `memory.md` | 222 |
| §3 | 记忆库与 skill 体系建立（照搬 yolo 工程配置方式） | `memory.md` | 239 |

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

---

<!-- ===== MEMORY BODY START ===== -->
## §1（2026-12-08）· 工程建立：gimbal-sot 仓库 + 两个上游底座 submodule + 文档骨架

### 一、做了什么

- 在 workspace 下新建独立 git 仓库 **`gimbal-sot/`**（分支 `main`；workspace 根不是 git 仓库，每个子项目独立）。
- 两个上游以 **git submodule** 挂在 `third_party/`（父仓库不改上游任何文件）：
  `TaCo-Tracker@2c9aa91`（`TsingWei/TaCo-Tracker`，Apache-2.0，92 文件 / 4.1 MB）、
  `LightFC@97dc340`（`LiYunfengLYF/LightFC`，MIT，140 文件 / 1.3 MB）。
- 骨架：`README.md`、`docs/00~03`、`scripts/bootstrap.sh`、`.gitignore`（权重与产物不入库）。
- 提交：`4da59ba`（建库）、`0f69240`（忽略 `.idea/`）。**仅本地提交，无 remote、未 push。**

### 二、验收（实跑）

| 项 | 结果 |
|:--|:--|
| 提交树里两个上游是 gitlink | `git ls-files -s third_party` ⇒ 两条 **mode 160000**，pin 在 `2c9aa91` / `97dc340` |
| 全新克隆端到端 | `git clone --recurse-submodules . /tmp/gimbal-sot-clone-check` ⇒ 两个上游自动从 GitHub 拉回并 checkout 到 pin 的 commit（92 / 140 文件齐全） |
| bootstrap | `bash scripts/bootstrap.sh` 通过；`git status` 干净 |

### 三、选型结论（详见 `docs/01`）

- **P0 = TaCo-Tracker**：仓库自带 ONNX / ncnn / **RKNN** 导出与数值校验；RV1126B 与 RK3588 同属 Rockchip NPU / RKNN 工具链 ⇒ 迁移成本最低；推理依赖只要 `numpy/opencv/tqdm/onnxruntime`（板上零 PyTorch）。
- **P1 = LightFC**：纯卷积骨干（MobileNetV2）+ PW 相关，算子最朴素，面向 Hi3519A / 低算力；代价是**无任何导出脚本**、环境老（`install.sh` 固定 `torch==1.13.0+cu116`）。
- 暂缓 MixFormerV2 / OSTrack / UETrack·OCTA-SOT（Transformer 算子对受限 NPU 风险高；OSTrack 定位是精度上限/教师模型；UETrack·OCTA-SOT 面向端侧 GPU/异构）。

### 四、留给后续的入口

- 改造落点：`docs/02`（4 项外挂 → 文件/函数/行号）。
- 部署入口：`docs/03`（RK3588 用 `export_rknn.py --target rk3588` 起步；Hi3519A 全部待验证）。
- 权重：Google Drive（`third_party/TaCo-Tracker/weights/README.md` 带 SHA-256；LightFC 见其 README）。

## §2（2026-12-08）· 代码级核实：参考文档 4 条说法与两个仓库现状不符

> 方法：对两个上游当前 commit 做**全仓 grep + 文件清单 + README/脚本实读**。结论以代码为准，参考文档（`docs/00`）里的对应表述**不得直接引用做验收**。

| # | 参考文档说法 | 实测 | 影响 |
|:--|:--|:--|:--|
| 1 | TaCo「支持 RGB 与 TIR 统一训练，单模型兼容双光切换」 | 两个仓库**都没有**红外/TIR 专用分支，也没有 Anti-UAV / LasHeR 数据集代码；唯一 `rgbt` 命中是 `LightFC/lib/test/vot_utils/vot.py:37` 的 VOT 通道选项 | **双光/红外适配必须自研**（modality-agnostic 混训），不是开箱可用 |
| 2 | LightFC「官方提供红外专用分支 LightFC-T 与时空模板聚合 STAM」 | `LiYunfengLYF/LightFC@97dc340` 只有 lightfc(MobileNetV2) 与 lightfc-vit(TinyViT) 两份配置；**无 LightFC-T、无 STAM** | 「STAM 抗模糊」这条优势**当前不成立**；需要时得自己实现或另找仓库 |
| 3 | 「双模板隔离」是必改外挂 | 两个仓库**都没有在线模板更新**：TaCo 模板在 `initialize()` 里算一次并缓存（全仓无 `update_template` 类实现）；LightFC `lib/test/tracker/lightfc.py` 无 update 逻辑 | 锚定模板**天然不被模糊污染**；但**外观自适应为零**（红外极性翻转、姿态/尺度变化无法适应）⇒ 真正要新增的是「**受门控的动态模板**」 |
| 4 | 「INT8 量化几乎零掉点」 | 仓库内**无任何量化脚本/实测**；TaCo 的 RKNN 导出显式 `do_quantization=False`（`deploy/export_rknn.py:62`） | 属**待验证假设**，不能写进验收判据 |

### 附带核实（对后续开发有利）

- 搜索窗裁剪是**纯函数、单点可改**：TaCo `tracker.py:39 sample_target()` + `_prepare_search()`(L179)；LightFC `lib/test/tracker/lightfc.py:55` ⇒ GMC / 陀螺前馈的落点明确，**不需要动模型图**。
- 上游自带**数值对齐门**（相对 L2 ≤ 0.02、峰值格不变、解码框 IoU ≥ 0.98、零 CPU fallback 等）可直接当我们的回归判据（见 §3）。
- 上游 `export_rknn.py` 有 `--target`（默认 `rv1126b`）⇒ RK3588 只需换 target；板上 demo / benchmark 的 `librknnrt.so` 绑定是通用 ctypes 封装。

## §3（2026-12-08）· 记忆库与 skill 体系建立（照搬 yolo 工程配置方式）

### 一、memory 体系（`memory/`）

| 组成 | 文件 | 说明 |
|:--|:--|:--|
| 入口说明 | `memory/README.md` | 有什么 / 新条目写哪 / 怎么找 / 怎么验 / 硬约束 |
| 主档 | `memory/memory.md` | 索引头（§0 铁律速览 / §1 状态 / §2 真值 / §3 基线 / §4 环境 / §5 最新结论 / §6 导航表 / §7 专题档 / §8 工具 / §9 文档索引）+ **BODY 活章** |
| 铁律 | `memory/rules.md` | 〇~十一 条（含服务器 / 板卡 / NFS / 交叉编译环境，**与 yolo 同环境**） |
| 5 分钟卡 | `memory/memory_compact.md` | 新会话 5 分钟建立上下文 |
| 归档 | `memory/archive/` + `_roll_manifest.json` | 卷**只增不改**；manifest = 零丢失基准（逐卷 md5 + 拼接基准 + 活区/索引头锚点） |
| 工具 | `memory/tools/{check_memory.py,roll_memory.py,_memlib.py}` | 七道闸门校验 + 幂等滚动归档 + `--rebuild-manifest` 重锚 |

与 yolo 的**有意差异**（不是遗漏）：

1. 工具放在 `memory/tools/` 且**只有一个校验器** `check_memory.py`（yolo 的 `validate_nav_table.py` / `resolve_ref.py` / `check_memory_roll.py` 是 26 卷历史 + 旧行号换算的产物，新工程不需要）。
2. **不做 `.slim_memory.md`**（yolo 因为主档曾 29,344 行才需要瘦活文档）。
3. 铁律按本工程裁剪（去掉 yolo 的训练/门禁/搜索专属条目，保留本地优先、任务边界、提交边界、记忆库/skill 纪律、端侧纪律、算力归属、双光口径）。
4. **不复制板卡明文口令**（yolo `rules.md` §1b 有；本仓库只引用位置，避免口令进可推送的仓库）。

### 二、skill 体系（`skills/` + `.codex/skills/`）

| 组成 | 位置 | 说明 |
|:--|:--|:--|
| 唯一编辑源 | `skills/<name>/SKILL.md`（+ `agents/openai.yaml`） | 4 个工程专属 skill，kebab-case 且与目录同名 |
| 索引/路由 | `skills/REGISTRY.md` | 速查表 + 路由指南 + 共同铁律 + 命名约束 + 部署与自检 |
| 部署 | `bash skills/install_project_skills.sh [--check]` | 白名单**双部署**：`gimbal-sot/.codex/skills/`（cwd=repo 根生效）+ `~/.codex/skills/`（任意 cwd 生效）；逐文件 md5 校验 |
| 部署副本 | `.codex/skills/<name>/`（**已 gitignore，不入库**） | 与 yolo 一致：部署副本不是源，不进版本库 |
| 校验 | `python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/<name>` | frontmatter 只允许 `name/description/license/allowed-tools/metadata`；描述 ≤1024 字符、禁尖括号 |

🔴 **生效时机**：skill 只在**新会话启动**时载入；本轮建完后当前会话看不到，属预期行为。

### 三、验收（实跑）

- `python3 memory/tools/roll_memory.py --rebuild-manifest` → `python3 memory/tools/check_memory.py` ⇒ **七道闸门全绿**。
- `python3 memory/tools/roll_memory.py`（活区未超窗）⇒ 幂等空转。
- 滚动归档在 `/tmp` 的合成夹具上实跑：超窗 → `--dry` 计划（不写盘）→ 实际滚动 → 七闸门全绿 → 重跑幂等空转；
  另测「篡改归档卷 ⇒ G2 FAIL」「篡改索引头 ⇒ G4 FAIL」「篡改 §6.2 行号 ⇒ G6 FAIL」与「3000 行超大单节整节搬走、绝不劈半」。
- 4 个 skill 全部过 `quick_validate.py`；`install_project_skills.sh` 部署 + `--check` md5 双侧一致。
<!-- ===== MEMORY BODY END ===== -->
