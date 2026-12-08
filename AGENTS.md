# AGENTS.md — gimbal-sot（吊舱单目标跟踪工程）

> 本文件与 workspace 级 `../AGENTS.md` **合并生效**（workspace 管跨项目通用约定，本文件管本工程）。
> **完整铁律正文**：`memory/rules.md`（**动手前必读**）｜**记忆库入口**：`memory/README.md`｜**方法层**：`skills/REGISTRY.md`。

## 0. 不可协商约束（违反即事故）

| # | 铁律 | 落地动作 |
|:--|:--|:--|
| 〇 | **本地优先** | 只改本地 `workspace/gimbal-sot/`；服务器 / 板卡靠 **md5 比对**确认落地；**严禁直接改服务器代码** |
| 〇之二 | **submodule 只读** | `third_party/` 两个上游**一行不改**；确需改走 `patches/`（记录上游 commit + 重放命令） |
| 〇之三 | **任务边界** | 只做用户当轮交代的事；**禁止自启未授权重活**（训练 / 推理 / 导出 / 板上评测 / 缓存构建 / 数据下载） |
| 〇之四 | **提交边界** | `git add/commit/push` **需用户当轮明确要求**；交付 = 改动清单 + 验证命令 + 明说是否已提交；**不 push** |
| 一 | **权重与产物不入库** | `*.pth/*.pt/*.onnx/*.rknn/*.om/*.wk` 与 `outputs/ runs/ build/` 一律挡在仓库外；产物落 `workspace/cache/gimbal-sot/` |
| 二 | **事实 vs 方法** | 事实进 `memory/`，方法进 `skills/`；**互不复制** |
| 三 | **记忆库纪律** | 新章节只写 `memory.md` 的 BODY 区；归档卷**只增不改**；改完必跑 `python3 memory/tools/check_memory.py`（七道闸门全绿） |
| 四 | **skill 纪律** | 只改 `skills/` 源 → `bash skills/install_project_skills.sh` 部署 → `--check` **exit 0**；改完必跑 `quick_validate.py`；**新会话才生效** |
| 五 | **受控 A/B** | 同源、同帧、同初始化，**只切一个变量**；**绝不加权求和**多路判据；否定性结论**必须量中间量** |
| 六 | **可复现记录** | 结论必带**脚本相对路径 + 可复制完整命令 + 执行机 + 产物路径** |
| 七 | **端侧纪律** | 串行、**一跑一验**、同一测试**连续失败 2 次即停**；**数值对齐优先于「跑通」**；时延三口径分开报；**必须标注哪块板** |
| 八 | **算力归属** | 训练 / 推理 / 评测 / 导出 / 长跑（> 5 min）上服务器 `192.168.99.40`；host 禁 `nohup &` 常驻；**开子代理前先量 `uptime; free -m`** |
| 九 | **双光口径** | 红外**极性翻转必须由外部信号显式触发模板重置**；不许用「模板相似度」自动判；「单模型兼容双光」是**目标**不是现状 |

## 1. 目录约定（什么放哪）

| 路径 | 是什么 | 允许的操作 |
|:--|:--|:--|
| `third_party/TaCo-Tracker` / `third_party/LightFC` | 上游 submodule（pin 在 `2c9aa91` / `97dc340`） | ⛔ **只读**；升级 = 显式 `git submodule update --remote` + 单独 commit |
| `docs/` | 参考文档、选型依据、改造清单、部署路线 | ✅ 编辑 |
| `memory/` | **活记忆库**：`README.md` 入口 / `memory.md` 索引头+活章 / `rules.md` 铁律 / `memory_compact.md` 5 分钟卡 / `archive/` 归档卷 / `tools/` 校验与滚动 | ✅ 编辑（**归档卷只增不改**） |
| `skills/` | **方法层唯一真值**：4 个 skill + `REGISTRY.md` + `install_project_skills.sh` | ✅ 编辑（改完必 lint + 部署校验） |
| `.codex/skills/` | skill **部署副本**（repo 级；已 gitignore） | ⛔ **禁止直接编辑**；只能由 `install_project_skills.sh` 写入 |
| `src/`（待建） | 自研代码：GMC / 陀螺前馈、迟滞状态机 + 重检测、动态模板门控、导出脚本 | ✅ 新建（**不要塞进 `third_party/`**） |
| `patches/`（待建） | 确需改上游时的补丁（上游 commit + diff + 重放命令） | ✅ 新建 |
| `scripts/` | 工程级脚本（`bootstrap.sh` 拉 submodule） | ✅ 编辑 |

## 2. 动手前必读（顺序固定）

1. `memory/memory_compact.md` —— 5 分钟建立上下文（30 秒摘要 / 工作线 / 关键事实 / 下一步）
2. `memory/rules.md` —— 铁律正文（尤其 〇~〇之四、§三 记忆库纪律、§七 端侧纪律、§十一 环境）
3. `memory/memory.md` —— 状态（§1）+ 关键真值（§2）+ 基线（§3）+ 环境（§4）+ 最新结论（§5）+ **§6 导航表**
4. 需要历史 → 按 **§6.2** 跳到 `memory/archive/NN_*.md` 的对应节（**只读那一节**；⛔ 不要线性读归档）
5. 要把工作 SOP 化 → `skills/REGISTRY.md`（路由指南）

🔖 引用一律写「§编号」或 `` `memory/archive/<卷>:<卷内行号>` ``；**不要写 `memory.md` 的裸全局行号**（新增章节会让它整体平移）。

## 3. 记忆库纪律（摘要，正文在 `rules.md` §三）

- 新章节：`memory/memory.md` 的 `<!-- ===== MEMORY BODY START/END ===== -->` 之间追加 `## §N（YYYY-MM-DD）· 标题`；
  然后 `python3 memory/tools/roll_memory.py --rebuild-manifest`（自动补 §6.2 索引 + 刷新锚点）。
- 活区 > 1500 行 ⇒ `python3 memory/tools/roll_memory.py`（先 `--dry` 看计划）。
- **归档卷只增不改**；`NAV AUTO-GENERATED` 块**不要手工编辑**。
- 改完必跑 `python3 memory/tools/check_memory.py` ⇒ **七道闸门全绿**。

## 4. skill 纪律（摘要，正文在 `rules.md` §四）

- **唯一编辑源 = `skills/<name>/`**；⛔ 禁止直接编辑 `.codex/skills/` 与 `~/.codex/skills/`。
- 命名 kebab-case 且与目录同名；frontmatter 只允许 `name / description / license / allowed-tools / metadata`。
- 改完：`python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/<name>` ⇒ `Skill is valid!`；
  再 `bash skills/install_project_skills.sh` 部署 + `bash skills/install_project_skills.sh --check` ⇒ exit 0。
- 🔴 **skill 只在新会话启动时载入**：本会话看不到新 skill 属预期行为。

## 5. 环境（完整版 `rules.md` §十一）

服务器 `ssh -p 32222 huangzhe@192.168.99.40`（22 关闭；conda env `uav`）｜板卡**两块并存**：
`192.168.0.64` = EVM3588（Ubuntu 20.04.6 / librknnrt 2.3.0）、`192.168.0.211` = Orange Pi CM5（Debian 12 / librknnrt 2.2.0）
｜板卡挂 host NFS：`mount -t nfs 192.168.0.115:/run/media/manu/SSD960-LOCAL/nfs /mnt/manu -o nolock,soft,timeo=5,retrans=2`
｜交叉编译前缀 **`aarch64-rockchip-linux-gnu-`**（**严禁 `-I/usr/include`**；`-ffp-contract=off`）。
🔴 **板卡明文口令只在 yolo 工程 `manu/memory/rules.md` §1b**；**本仓库不复制口令**。
