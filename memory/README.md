# gimbal-sot 记忆库（入口说明）

> **一句话**：`memory/memory.md` 是**入口 + 活章**，**历史正文**在 `memory/archive/` 分卷里。
> **找历史**走 `memory.md` §6 导航表（不要线性读归档）；**写方法**去 `skills/`，不要写进 memory。
> 本文件回答四件事：**这库有什么 / 新条目写哪 / 怎么找 / 怎么验**。

---

## 1. 体系总览

| 路径 | 是什么 | 写什么 |
|:--|:--|:--|
| `memory/memory.md` | **入口 + 活章** | 索引头：§0 铁律速览 / §1 状态快照 / §2 关键真值 / §3 基线 / §4 环境 / §5 最新结论 / **§6 导航表** / §7 专题档 / §8 工具 / §9 文档索引；活章：`## §N（日期）· 标题` |
| `memory/archive/` | **历史正文分卷**（`NN_主档正文_§a-b_<起>-<止>.md`） | **只增不改**；卷首 5 行 HTML 注释 |
| `memory/archive/_roll_manifest.json` | **零丢失基准** | 逐卷 md5 + 归档拼接基准 + 活区 / 索引头锚点 + 章节索引；由 `tools/roll_memory.py` 生成 |
| `memory/rules.md` | **铁律正文**（含服务器 / 板卡 / NFS / 交叉编译环境） | 不可协商约束，动手前必读 |
| `memory/memory_compact.md` | **5 分钟上手卡** | 新会话 5 分钟建立上下文 |
| `memory/<主题>.md` | **专题档**（按需新建） | 单一主题深挖：某条线、某次事故、某工具的完整记录 |
| `memory/tools/` | 校验与滚动工具 | `check_memory.py` / `roll_memory.py` / `_memlib.py` |
| `skills/` | **方法层**（4 个 skill + `REGISTRY.md`） | 「怎么做」：SOP、判据、规程、命令模板 |

### 阅读顺序（新人 / 新会话）

1. `memory/memory_compact.md` —— 5 分钟卡
2. `memory/rules.md` —— 铁律正文（尤其 〇~〇之四、§三 记忆库纪律、§七 端侧纪律、§十一 环境）
3. `memory/memory.md` —— 状态（§1）+ 真值（§2）+ 基线（§3）+ 环境（§4）+ 最新结论（§5）+ **§6 导航表**
4. 需要历史 → 按 **§6.2** 跳到 `archive/NN_*.md` 的对应节（**只读那一节**）
5. 需要「怎么做」 → `skills/REGISTRY.md`

## 2. 新增条目写哪里

| 你要写的东西 | 写到哪 | 怎么写 |
|:--|:--|:--|
| **新章节**（今天做了什么） | `memory/memory.md` **BODY 区** | 在 `<!-- ===== MEMORY BODY START ===== -->` 与 `<!-- ===== MEMORY BODY END ===== -->` **之间**追加 `## §NNN（YYYY-MM-DD）· 标题`；然后跑 `python3 memory/tools/roll_memory.py --rebuild-manifest`（自动补 §6.2 索引行 + 刷新锚点） |
| **专题深挖**（一个主题） | `memory/<主题>.md` | 独立文件，并在 `memory.md` §7 专题档清单登记 |
| **铁律** | `memory/rules.md` | 追加到对应小节；同步在 `memory.md` §0 速览补一行 |
| **SOP / 方法** | `skills/<name>/SKILL.md` | **不写进 memory**；在 `skills/REGISTRY.md` 登记 |
| **汇报产物** | `docs/` 或 `memory/<主题>.md` | memory = 做过什么；docs = 怎么讲；skills = 怎么做 |

### 活章超窗 ⇒ 滚动归档（**不要手改归档卷**）

- 活区上限 `LIVE_MAX_LINES = 1500`、单卷目标 `VOLUME_TARGET_LINES = 2500`（常量在 `memory/tools/_memlib.py`）。
- 超窗就跑 `python3 memory/tools/roll_memory.py`（先 `--dry` 看计划）：旧节按 `## §N` 边界切进新卷，§6 导航表与 manifest 随之重建。
- **切分点只落在 `## §N` 标题行之前**，绝不把一节劈成两半；脚本**幂等**，重跑不改变结果。
- 归档卷**只增不改**：一律不许原地改写；要补充就新开一卷。
- §6.1 / §6.2 由脚本生成（`NAV AUTO-GENERATED` 标记区），**不要手工编辑**。

## 3. 怎么找

| 你要找 | 去哪 |
|:--|:--|
| 某一节的正文 | `memory.md` **§6.2 章节索引** —— 每节一行 → 文件 + **起始行** |
| 某一节属于哪一卷 | `memory.md` **§6.1 分卷索引** |
| 5 分钟上下文 | `memory/memory_compact.md` |
| 硬规则 | `memory/rules.md` |
| 怎么做 | `skills/REGISTRY.md` |

```bash
grep -n "§12" memory/memory.md            # 找一节（先看 §6.2 的落点）
grep -rn "关键词" memory/memory_compact.md
```

### 🔴 引用格式（硬规定）

- 一律写「**§编号**」；
- 散文引用：`` `archive/NN_主档正文_*.md:卷内行号`（§编号）`` 或 `` `memory/memory.md:<行号>`（§编号）``；
- **不要写 `memory.md` 的裸全局行号** —— 新增章节会让它整体平移，写了必然失效；
- 表格导航行与 §6.1/§6.2 完全同形：文件列写 `` `archive/NN_主档正文_*.md` `` 或 `` `memory.md` ``，「起始行」列是**该文件内的行号**。

## 4. 工具

| 命令 | 作用 | 备注 |
|:--|:--|:--|
| `python3 memory/tools/check_memory.py` | **零丢失 + 结构自洽校验**（退出码 0 = 全绿） | 七道闸门：G1 结构标记 / G2 逐卷 md5 / G3 归档拼接 / G4 索引头锚点 / G5 活区一致 / G6 §6.2 全覆盖可解析 / G7 活区行数（WARN） |
| `python3 memory/tools/check_memory.py --json` | 机器可读输出 | 给判定器 / CI 用 |
| `python3 memory/tools/roll_memory.py --dry` | **预览**一次滚动（只打印计划，不写盘） | 执行前先看计划 |
| `python3 memory/tools/roll_memory.py` | **执行**滚动（活区未超窗 ⇒ 幂等空转） | 幂等；重跑不改变结果 |
| `python3 memory/tools/roll_memory.py --rebuild-manifest` | **重锚**（你**有意**改过索引头正文或活区后用） | 只重算 NAV 块 + manifest 锚点，**不搬章节** |
| `python3 memory/tools/roll_memory.py --check` | 等价于 `check_memory.py` | — |

执行机：**本地**（纯文本 + hash），不碰 GPU / 板卡。

## 5. 硬约束

- `archive/` **只增不改**；分卷 md5 记在 `_roll_manifest.json` 里，改卷即被抓（G2）。
- **不擅自启动重活**：训练 / 推理 / 导出 / 缓存构建 / 板上评测必须用户当轮明确授权。
- **本地优先**：一律改本地 checkout，**严禁直接改服务器 / 板卡代码**；同步判据只能靠 md5 比对。
- **不碰上游 submodule**：`third_party/` 一行不改（要改走 `patches/`）。
- **权重与产物不入库**：见 `memory/rules.md` §一。
- **`git add` / `commit` / `push` 需用户当轮明确要求**：交付 = 改动清单 + 验证命令 + 明说是否已提交。
- 结论必须带**脚本相对路径 + 可复制完整命令 + 执行机 + 产物路径**。
- **单一真值**：事实进 memory，方法进 skills —— 不要在 skill 里写实验历史，也不要在 memory 里写操作步骤。
