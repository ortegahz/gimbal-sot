# gimbal-sot · 吊舱（机载/车载光电转台）单目标跟踪工程

> 目标平台：**端侧 NPU ARM（RK3588 / Hi3519A）**
> 场景：光电转台下的**单目标跟踪（SOT）**，核心难点是
> **高频角抖动把目标甩出局部搜索窗**、**剧烈晃动造成运动模糊污染模板**、**可见光与红外（白热/黑热）成像机理差异大**。
>
> 本仓库当前阶段 = **底座选型 + 下载 + 结构整理 + 改造/部署清单**（不含权重、不含训练产物、不含自研算法代码）。

## 1. 选型结论（详见 [`docs/01-选型结论与依据.md`](docs/01-选型结论与依据.md)）

| 优先级 | 底座 | 上游 | 固定 commit | 许可 | 定位 |
|:--|:--|:--|:--|:--|:--|
| **P0** | **TaCo-Tracker** | [`TsingWei/TaCo-Tracker`](https://github.com/TsingWei/TaCo-Tracker) | `2c9aa91`（2026-11-26） | Apache-2.0 | **RK3588 主力**：自带 ONNX / ncnn / **RKNN** 导出与数值校验，Rockchip NPU 路径已被作者跑通 |
| **P1** | **LightFC** | [`LiYunfengLYF/LightFC`](https://github.com/LiYunfengLYF/LightFC) | `97dc340`（2024-01-12） | MIT | **Hi3519A / 低算力备选**：纯卷积骨干（MobileNetV2），算子最朴素；也可作精度对照 |

两个上游以 **git submodule** 挂在 `third_party/` 下，**父仓库不改上游任何文件**。

## 2. 目录结构

```
gimbal-sot/
├── README.md                     # 本文件：总览 / 选型 / 结构 / 快速开始 / 下一步
├── AGENTS.md                     # 工程铁律摘要 + 目录约定 + memory/skill 纪律（动手前必读）
├── .gitmodules                   # 两个上游 submodule 的 url 与路径
├── .gitignore                    # 权重 (*.pth/*.pt/*.onnx/*.rknn/*.om/*.wk)、产物、.codex/ 一律不入库
├── docs/
│   ├── 00-参考文档-吊舱SOT选型.md   # 用户提供的选型参考原文（原样留存）
│   ├── 01-选型结论与依据.md         # 选这两个的依据 + 🔴 与参考文档不一致处的代码级核实
│   ├── 02-吊舱改造清单.md           # 4 项必改外挂 → 具体落点文件/函数 + 判据
│   └── 03-端侧部署路线.md           # RK3588(RKNN) / Hi3519A 路线、验收门、待验证清单
├── memory/                       # 🔴 活记忆库（照搬 yolo 配置方式）
│   ├── README.md                 # 入口说明：有什么 / 写哪 / 怎么找 / 怎么验
│   ├── memory.md                 # 索引头（§0 铁律速览 … §6 导航表 … §9 文档索引）+ BODY 活章
│   ├── memory_compact.md         # 5 分钟上手卡
│   ├── rules.md                  # 铁律正文（含服务器 / 板卡 / NFS / 交叉编译环境）
│   ├── archive/                  # 归档卷（只增不改）+ _roll_manifest.json 零丢失基准
│   └── tools/                    # check_memory.py（七道闸门）/ roll_memory.py（幂等滚动）/ _memlib.py
├── skills/                       # 🔴 方法层唯一真值（4 个 skill）
│   ├── REGISTRY.md               # 索引 + 路由指南 + 共同铁律 + 命名约束 + 部署与自检
│   ├── install_project_skills.sh # 白名单双部署（.codex/skills + ~/.codex/skills）+ md5 校验
│   ├── edge-deploy-operator/     # 端侧导出与板上验证（RKNN / NNIE）
│   ├── gimbal-adapter-builder/   # 吊舱 4 项外挂落地
│   ├── tracker-gatekeeper/       # 跟踪评测与门禁
│   └── tracking-data-curator/    # 跟踪数据接入与增强
├── scripts/
│   └── bootstrap.sh              # 一键拉取 submodule 并打印固定 commit
└── third_party/
    ├── TaCo-Tracker/             # submodule @ 2c9aa91（92 文件 / 4.1 MB）
    └── LightFC/                  # submodule @ 97dc340（140 文件 / 1.3 MB）
```

后续自研代码的落位约定（**待建**，不要塞进 `third_party/`）：

```
src/            # 自研：GMC/陀螺前馈、迟滞状态机+重检测、动态模板门控、导出脚本
patches/        # 确需改上游时的补丁（记录上游 commit，可重放）
```

`.codex/skills/` 是 `install_project_skills.sh` 生成的**部署副本**（repo 级，cwd=本仓库根时生效），
**已 gitignore、不入库、禁止直接编辑**；唯一真值永远是 `skills/`。

## 3. 快速开始

```bash
# 克隆本仓库时一并拉取 submodule
git clone --recurse-submodules <本仓库地址> gimbal-sot
# 或在已有克隆里
bash scripts/bootstrap.sh

# 只拉一个底座
git submodule update --init third_party/TaCo-Tracker
```

权重**不在仓库内**（Google Drive，带 SHA-256）：

- TaCo：`third_party/TaCo-Tracker/weights/README.md`（如 `TaCo-T.pth` sha256 `dfd15e66…83bc6`）；ImageNet 骨干见 `pretrained_models/README.md`。
- LightFC：`third_party/LightFC/README.md`（lightfc / lightfc-vit 各一个 Google Drive 链接）。

环境提示：TaCo 推理只需 `numpy / opencv-python / tqdm / onnxruntime`（板上可零 PyTorch）；
LightFC 的 `install.sh` 固定老环境 `torch==1.13.0+cu116`（**不要直接照抄到新机器**，按需自行配）。

## 4. 已核实的关键事实（2026-12-08 代码级核实，别再凭印象）

| 事实 | 证据 |
|:--|:--|
| **两个仓库都没有红外/TIR 分支、STAM、Anti-UAV/LasHeR 数据集代码** ⇒ 双光适配必须自研 | 全仓 grep：唯一 `rgbt` 命中是 `LightFC/lib/test/vot_utils/vot.py:37` |
| **两个仓库都没有在线模板更新**（TaCo 模板每视频算一次并缓存；LightFC tracker 无 update）⇒ 「锚定模板不被模糊污染」天然满足，但**外观自适应为零** | TaCo 全仓无 `update_template` 类实现；`LightFC/lib/test/tracker/lightfc.py` 无 update 逻辑 |
| **TaCo 的 RKNN 导出只做 FP16、无量化**（`do_quantization=False`）⇒ 「INT8 零掉点」目前**无实测依据** | `TaCo-Tracker/deploy/export_rknn.py:62` |
| **TaCo 默认搜索倍率 4.0**（template 128 / search 256 / stride 16） | `TaCo-Tracker/config.py:26-52`、`configs/*.yaml` |
| **LightFC 默认 `TEST.SEARCH_FACTOR: 4.0`** | `LightFC/experiments/lightfc/*.yaml:108/109` |
| **搜索窗裁剪是纯函数、单点可改**（GMC/陀螺前馈的落点） | `TaCo-Tracker/tracker.py:39 sample_target()` + `_prepare_search()`(L179)；`LightFC/lib/test/tracker/lightfc.py:55` |
| **LightFC 没有任何导出脚本**（只有 ONNX 保存路径工具函数）⇒ 导出链路要自己写 | `LightFC/lib/test/utils/deploy.py`；全仓无 `*export*`/`*onnx*`/`*rknn*` 文件 |

## 5. 下一步（按「先便宜后贵」排序，详见 [`docs/02`](docs/02-吊舱改造清单.md)）

1. **GMC / 陀螺前馈引导搜索窗**（不改模型、不重训，最快验证「抖动是不是主因」）。
2. **迟滞状态机 + 局部→全局重检测**（兜住「飞出窗 → 死锁在杂波」这条失败模式）。
3. **受门控的动态模板**（现状两仓库都没有；需防红外极性翻转 → 建议由外部信号显式触发重置）。
4. **搜索倍率 4.0 → 5.0~6.0 + 可见光/红外 1:1 混训 + 抖动/模糊/极性增强**（必须重训，最贵 ⇒ 等前几项证实主因后再投）。

部署侧并行推进（详见 [`docs/03`](docs/03-端侧部署路线.md)）：**RK3588 用 TaCo 的 `export_rknn.py --target rk3588` 起步**；
Hi3519A 先用 LightFC 做算子可行性探路（**全部待验证，先查官方算子文档**）。

## 6. 风险与待验证（🟡 不要写进验收判据）

- 参考文档里的端侧 FPS（RV1126B 183.6 FPS 等）**不是 RK3588 的数**，必须重测，且要分开报「搜索图 / 模板图 / 端到端」。
- 「INT8 量化几乎零掉点」「GMC 可剥离 80% 抖动」「单模型兼容双光切换」——**均无实测依据**，是待验证假设。
- Hi3519A 的算子支持表、量化掉点、双图可行性**全部未验证**。
- 红外极性翻转时「模板相似度」判据失效 ⇒ 模板重置必须由外部信号驱动。

## 7. 许可

- 本仓库的第三方代码各自保留原许可：`third_party/TaCo-Tracker` = **Apache-2.0**，`third_party/LightFC` = **MIT**（见各自 `LICENSE`）。
- 权重与数据集按各自上游/数据集的许可使用，**不入本仓库**。

## 8. 文档索引

| 文档 | 内容 |
|:--|:--|
| [`docs/00-参考文档-吊舱SOT选型.md`](docs/00-参考文档-吊舱SOT选型.md) | 用户提供的选型参考原文（5 个候选 + 4 项必改外挂） |
| [`docs/01-选型结论与依据.md`](docs/01-选型结论与依据.md) | 选 TaCo + LightFC 的依据、与参考文档不一致处的核实、两个仓库的实测文件清单 |
| [`docs/02-吊舱改造清单.md`](docs/02-吊舱改造清单.md) | 4 项外挂 → 具体落点（文件/函数/行号）+ 判据 + 实施顺序 |
| [`docs/03-端侧部署路线.md`](docs/03-端侧部署路线.md) | RK3588 / Hi3519A 部署步骤、上游自带数值验收门、待验证清单 |
| [`AGENTS.md`](AGENTS.md) | 工程铁律摘要 + 目录约定 + memory / skill 纪律（**动手前必读**） |
| [`memory/README.md`](memory/README.md) | 记忆库入口：体系总览 / 新条目写哪 / 怎么找 / 怎么验 / 硬约束 |
| [`memory/memory.md`](memory/memory.md) | 主档：铁律速览、状态快照、关键真值、基线、环境、最新结论、§6 导航表、活章 |
| [`memory/rules.md`](memory/rules.md) | 铁律正文（含服务器 / 板卡 / NFS / 交叉编译环境，与 yolo 同环境） |
| [`memory/memory_compact.md`](memory/memory_compact.md) | 5 分钟上手卡 |
| [`skills/REGISTRY.md`](skills/REGISTRY.md) | 4 个 skill 的索引与路由指南 |

## 9. 记忆库与 skill 体系（照搬 yolo 工程配置方式）

```bash
# 记忆库：七道闸门自检 / 预览滚动 / 执行滚动 / 重锚
python3 memory/tools/check_memory.py
python3 memory/tools/roll_memory.py --dry
python3 memory/tools/roll_memory.py
python3 memory/tools/roll_memory.py --rebuild-manifest

# skill：lint / 部署（双根）/ 只比对
for d in skills/*/; do [ -f "$d/SKILL.md" ] && python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py "$d"; done
bash skills/install_project_skills.sh
bash skills/install_project_skills.sh --check
```

- **事实进 `memory/`，方法进 `skills/`**，互不复制（`memory/rules.md` §二）。
- 新章节写 `memory/memory.md` 的 BODY 区 + `--rebuild-manifest`；活区 > 1500 行跑 `roll_memory.py`；**归档卷只增不改**。
- skill 只改 `skills/` 源，部署副本由脚本生成；🔴 **skill 只在新会话启动时载入**。
