# Skill Registry · 吊舱单目标跟踪工程方法论（4 个可插拔专业工具包）

> **定位**：本目录是**「怎么做」（SOP）**的唯一真值；`memory/` 是**「做过什么 / 当前是什么」**（事实）。
> 二者严格分工：事实进 memory，方法进 skill。**不要在 skill 里写实验历史，也不要在 memory 里写操作步骤。**
> 单一真值：每个 Skill 的正文都在 `skills/<name>/SKILL.md`，本文件只做**索引与触发入口**，不复制正文。

---

## 1. 四个 Skill 速查

| # | Skill | 一句话能力 | 典型触发语 |
|:--|:--|:--|:--|
| 1 | **`edge-deploy-operator`**<br>（端侧导出与板上验证） | ONNX → RKNN（RK3588）/ NNIE（Hi3519A）导出、上游数值对齐门、串行一跑一验、三个时延口径分开报 | "导出到 RK3588"、"转 rknn"、"上板跑一下"、"跑 benchmark"、"数值对齐过没过"、"板端延时多少" |
| 2 | **`gimbal-adapter-builder`**<br>（吊舱 4 项外挂落地） | GMC / 陀螺前馈引导搜索窗、搜索倍率 + 迟滞重检测、清晰度门控动态模板、RGB+IR 混训增强 | "加 GMC"、"陀螺前馈怎么接"、"搜索倍率调到 5"、"加动态模板"、"做双光混训"、"吊舱改造怎么排" |
| 3 | **`tracker-gatekeeper`**<br>（跟踪评测与门禁） | 数值对齐门 + 逐帧判据（中心误差 / 跟丢 / 跳出窗）+ 同源受控 A/B + 串行漏斗判决 | "这个改动能不能上"、"A-B 判一下"、"跟丢率怎么算"、"出门禁报告"、"复现了没有" |
| 4 | **`tracking-data-curator`**<br>（跟踪数据接入与增强） | RGB + 红外数据集接入、train/val/blind/ignore 划分防泄漏、模态无关增强、GT 分母对账 | "接 Anti-UAV 数据"、"红外怎么混训"、"划分别泄漏"、"GT 分母多少"、"数据怎么增强" |

## 2. 路由指南（**典型任务 → 该调哪个**）

| 任务形态 | 调用链 |
|:--|:--|
| "吊舱跟踪从零做起来" | `tracking-data-curator`（数据）→ `gimbal-adapter-builder`（4 项外挂）→ `edge-deploy-operator`（上板）→ `tracker-gatekeeper`（判决） |
| "先验证抖动是不是主因" | `gimbal-adapter-builder`（第 1 项 GMC / 陀螺前馈，不改模型）→ `tracker-gatekeeper`（三臂 A/B） |
| "模型导到 RK3588 上跑" | `edge-deploy-operator` |
| "这个改动能不能上 / 是不是真的更好" | `tracker-gatekeeper` |
| "接红外数据做混训" | `tracking-data-curator` → `gimbal-adapter-builder`（第 4 项） |
| "这个数字是哪来的 / 之前做过什么" | **不调 skill** → 读 `memory/memory.md`（§6 导航表）+ `memory/archive/` |
| "查资料 / 接口现状 / 官方口径" | **不调本工程 skill** → 用全局工具（如 `mmx search query`）；**搜索结论必须回官方源验证** |

⚠️ **边界**：数据 skill 不负责训练；改造 skill 不负责上线判决；导出 skill 不负责算法设计。
一条完整链路里，**门禁永远是最后一道**，且**门禁不过就不许进下一步**。

## 3. 四个 Skill 的共同铁律（**每个 Skill 正文里都重复了细则**）

| 铁律 | 在 Skill 里的体现 |
|:--|:--|
| **本地优先** | 只改本地 `workspace/gimbal-sot/`；同步判据**只能靠 md5 比对** |
| **submodule 只读** | `third_party/` 一行不改；要改走 `patches/`（`memory/rules.md` 〇之二） |
| **禁止自启动未授权重活** | 训练 / 推理 / 导出 / 板上评测 / 数据下载，都必须先有用户当轮授权 |
| **绝不加权求和** | 多路判据是**串行**漏斗（一票否决 → 帕累托 → 同基准效用） |
| **否定性结论必须量中间量** | 统计量抗离群；不给单点当结论；抽样先做权重审计 |
| **结论必带溯源** | 脚本相对路径 + 可复制完整命令 + 执行机 + 产物路径 |
| **端侧口径** | 时延三口径分开报；**必须标注哪块板**；数值对齐优先于「跑通」 |

> 铁律正文只在 `memory/rules.md`；Skill 里只引用不复制（避免两处维护）。

## 4. 命名约束（**踩过，别改回去**）

Codex 的 `quick_validate.py` 强制：skill 名为 **kebab-case**（`/^[a-z0-9-]+$/`，不得以 `-` 开头/结尾、不得连续 `--`、≤ 64 字符）
**且必须与目录同名**；frontmatter **只允许** `name / description / license / allowed-tools / metadata`
（yolo 那套 `descriptions:` / `displayNames:` 键在 Codex 侧会被判 FAIL）；`description` ≤ 1024 字符且**禁尖括号**。

| 原始设想名（下划线，**不可用**） | 实际落地名（kebab-case，**唯一真值**） |
|:--|:--|
| `edge_deploy_operator` | **`edge-deploy-operator`** |
| `gimbal_adapter_builder` | **`gimbal-adapter-builder`** |
| `tracker_gatekeeper` | **`tracker-gatekeeper`** |
| `tracking_data_curator` | **`tracking-data-curator`** |

## 5. 安装与自检

```bash
# 【本地】部署到 Codex 能发现的根（repo 级 + 用户级），逐文件 md5 校验
bash skills/install_project_skills.sh
# 只比对不改（任何不一致 ⇒ 退出码 1）
bash skills/install_project_skills.sh --check

# 【本地】lint 全绿自检
for d in skills/*/; do
  [ -f "$d/SKILL.md" ] || continue
  python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py "$d"
done

# 【本地】记忆体系自检（七道闸门）
python3 memory/tools/check_memory.py
```

安装位置与实测约束：

| 事项 | 结论 |
|:--|:--|
| **Codex 认的根** | `$CODEX_HOME/skills/<name>/`（任意 cwd）、`<cwd>/.codex/skills/<name>/`、`<cwd>/.agents/skills/<name>/`（cwd = repo 根）；`<repo>/skills/` **不生效**；cwd=workspace 时嵌套 repo 的 `.codex/skills` **不生效** ⇒ **必须双部署** |
| **必须用真实目录，不能用符号链接** | 运行时用 `readdir(...).isDirectory()` 枚举，**symlink 会被静默跳过** |
| **部署副本不入库** | `.codex/` 已在 `.gitignore`（与 yolo 一致）；**禁止直接编辑部署副本** |
| **生效时机** | skill 目录在 **Session 启动时**载入 ⇒ **新装/新改的 skill 需新开 Session**；当前 Session 看不到属预期行为 |

## 6. 维护规则

1. **Skill 只写方法，不写历史**：结论、指标、基线一律回 `memory/`。
2. **每个数字都要可溯源**：写进 SKILL.md 前先回代码 / memory 核对，并在正文里标出**文件相对路径 + 行号**。
3. **改完必跑 lint**（`quick_validate.py`）**与部署校验**（`install_project_skills.sh --check` exit 0）才算交付；
   再跑 `python3 memory/tools/check_memory.py` 确认记忆体系没被带坏。
4. **铁律正文只在 `memory/rules.md`**，Skill 里只引用不复制。
5. **归档只增不改**（`memory/archive/`）。
6. **不要在 skill 目录里建 README / CHANGELOG 等脚手架**：skill 目录只放 `SKILL.md` + `agents/openai.yaml`（+ 必要时 `scripts/` / `references/`）。
