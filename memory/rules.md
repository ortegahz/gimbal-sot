# gimbal-sot · 核心执行铁律与环境规范（Rules & Environment）

> **文档定位**：约束 Agent 与用户协作边界、保障资产安全、标准化服务器 / 板卡环境。**动手前必读**。
> **来源**：骨架照搬 yolo 工程 `manu/memory/rules.md`（**同环境、同纪律**），条目按本工程裁剪：
> 去掉训练 / 三轨门禁 / Optuna 搜索专属条目，保留协作边界、记忆库与 skill 纪律、端侧纪律、算力归属、双光口径。
> **本文件是铁律正文**；`skills/` 里只引用不复制（避免两处维护）。

---

## 〇、【最高优先级】本地优先：只改本地，服务器/板卡靠 md5 确认落地

- **正文**：任何代码、脚本、配置、文档（含 `memory/` 全部文件）的修改，**一律先在本地 `workspace/gimbal-sot/` 完成**；
  **严禁把服务器 / SSHFS 挂载目录 / 板卡当作编辑目标直接改写**。
- **落地动作**：本地改完 → 本地自检（`grep`/`diff`/语法/校验脚本）→ 同步 → **`md5sum` 双侧比对**确认落地。
- **判据**：**「已同步」≠「本地已改」**（yolo 真实事故：memory 三处编辑直接打在 SSHFS 挂载盘上，本地 checkout 一行未变 ⇒ 静默分叉、无任何报错）。
- **分叉修复**：**以本地为准重做**，严禁用服务器版本倒灌本地。

## 〇之二、submodule 只读：`third_party/` 一行不改

- **正文**：`third_party/TaCo-Tracker` 与 `third_party/LightFC` 是**上游 submodule**，本工程**不改其中任何文件**。
- **为什么**：改了会让 submodule 变脏 ⇒ 无法升级、无法复现「我们用的是上游哪个 commit」。
- **落地动作**：
  1. 自研代码放父仓库 `src/`（待建），通过**包装 / 复用上游函数**接入；
  2. 确需改上游时，走 `patches/`（待建）：记录**上游 commit + 补丁 + 重放命令**；
  3. 升级上游 = 显式 `git submodule update --remote` + **单独 commit**，并重跑校验。
- **判据**：任何 PR / 交付里出现 `third_party/` 内的改动 ⇒ 必须说明是「补丁」还是「升级 pin」，否则视为违规。

## 〇之三、任务边界：禁止自启未授权重活

- **正文**：只做用户当轮交代的事。**训练 / 推理 / 导出 / 板上评测 / 缓存构建 / 数据集下载**必须用户当轮明确授权；
  发现缺口只能**记录 + 上报**，不得自行执行。
- **落地动作**：需要重活时先给「命令 + 执行机 + 预计机时 + 产物路径」，等用户点头再跑。

## 〇之四、提交边界：`git add / commit / push` 需用户当轮明确要求

- **正文**：默认只改工作区、**不提交**；交付 = 改动清单 + 验证命令 + **明说「未提交」**。
- **例外**：用户当轮明确要求提交时才提交（本工程建库与 `.gitignore` 两次提交即属此类）。
- **红线**：**不 push**（本仓库无 remote；若将来加了 remote，push 同样需明确要求）；**不 force push**；**不改写他人提交**。

## 一、权重与产物不入库

- **正文**：`*.pth *.pt *.ckpt *.onnx *.rknn *.ncnn *.bin *.param *.om *.wk` 与 `outputs/ runs/ build/ onnx_models/ results/ logs/` **一律不入库**（`.gitignore` 已挡）。
- **权重从哪来**：上游 Google Drive（`third_party/TaCo-Tracker/weights/README.md` 带 SHA-256；LightFC 见其 README）。
- **产物落哪**：本机 `workspace/cache/gimbal-sot/`（**仓库之外**）；服务器侧落 `/mnt/data/...`（见 §十一）。
- **为什么**：仓库只跟踪**代码 + 值得留档的报告**；中间产物进库会让仓库膨胀且无法清理。

## 二、事实层 vs 方法层（分工硬约束）

| 内容 | 去处 |
|:--|:--|
| 「做过什么 / 当前是什么」（状态、指标、基线、结论、事故） | `memory/`：`memory.md` 入口 + 活章 / `archive/` 历史分卷 / `rules.md` 铁律 / `memory_compact.md` 5 分钟卡 / 专题档 |
| 「怎么做」（SOP、判据、规程、命令模板） | `skills/<name>/SKILL.md`（索引 `skills/REGISTRY.md`） |

🔴 **不要在 skill 里写实验历史，也不要在 memory 里写操作步骤。**

## 三、记忆库纪律

1. **新章节只写 BODY 区**：`memory/memory.md` 的 `<!-- ===== MEMORY BODY START/END ===== -->` 之间追加 `## §N（YYYY-MM-DD）· 标题`；
   **同时在 §6.2 索引补一行**（`python3 memory/tools/roll_memory.py --rebuild-manifest` 会自动重建 NAV 与 manifest）。
2. **归档卷只增不改**：`memory/archive/` 的卷**不许原地改写**；要补充就新开一卷。改卷会被 `check_memory.py` 的 G2（逐卷 md5）当场抓住。
3. **引用格式**：一律写「**§编号**」或 `` `archive/<卷>:<卷内行号>` ``；**禁止写 `memory.md` 的裸全局行号**（新增章节会让它整体平移）。
4. **改完必跑校验**：`python3 memory/tools/check_memory.py` ⇒ **七道闸门全绿**才算改完；活区 > 1500 行 ⇒ 跑 `roll_memory.py` 滚动归档。
5. **索引头锚点**：有意改过索引头正文后必须 `--rebuild-manifest` 重锚，否则 G4 会红（这是**防误改**机制，不是 bug）。
6. **NAV 自动块不要手工编辑**（`NAV AUTO-GENERATED` 标记区内的两张表由脚本生成）。

## 四、skill 纪律

1. **唯一编辑源 = `skills/<name>/`**；**禁止直接编辑部署副本**（`.codex/skills/`、`~/.codex/skills/`）。
2. **部署**：`bash skills/install_project_skills.sh`（白名单双部署 + 逐文件 md5 校验）；`--check` 只比对不改，**必须 exit 0** 才算改完。
3. **命名**：kebab-case（`/^[a-z][a-z0-9-]*$/`）且**与目录同名**；描述 ≤ 1024 字符、**禁尖括号**；frontmatter 只允许
   `name / description / license / allowed-tools / metadata`（Codex `quick_validate.py` 会拦其它键）。
4. **改完必跑 lint**：`python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/<name>` ⇒ `Skill is valid!`。
5. **生效时机**：skill 只在**新会话启动**时载入；当前会话看不到新 skill 属**预期行为**，不是安装失败。
6. **部署副本不入库**：`.codex/` 已在 `.gitignore`（与 yolo 一致）。

## 五、受控 A/B 与判据纪律

- **同源受控 A/B**：重大非继承性改动**严禁越级对比**「别人的 SOTA 数字」；必须同源、同帧、同初始化，只切一个变量。
- **绝不加权求和**：多路判据必须是**串行漏斗**（一票否决 → 帕累托 → 同基准效用），**禁止揉成一个「综合分」**。
- **否定性结论必须量中间量**；统计量必须**抗离群**；**不给单点当结论**。
- **抽样结论先做权重审计**：拿几条序列下的结论前，先算各序列占全局的权重（帧数占比）；长序未进样本前不得下结论。
- **判据必须先落规格**：判据写在**任何结果落盘之前**的独立文件里，并配一个只吃产物的机器判定器（避免「照着答案写判据」）。

## 六、可复现记录

- 每条结论必带：**脚本相对路径 + 可复制完整命令 + 执行机 + 产物路径**。
- 指标变化须**逐帧取证**；跨口径的数字**不许相减**。

## 七、端侧纪律（RK3588 / Hi3519A）

1. **串行 + 一跑一验 + 连续失败 2 次即停**：NPU 上下文**不可高频重建**（yolo 实测：连跑 5 次 create/destroy 把板卡拖到失联）。
2. **数值对齐优先于「跑通」**：先过上游自带数值门（相对 L2 ≤ 0.02、峰值格不变、解码框 IoU ≥ 0.98、零 CPU fallback；见 `memory.md` §3），再谈 FPS。
3. **时延口径必须分开报**：搜索图（每帧热路径）/ 模板图（每视频一次）/ 端到端（含裁剪 + 解码 + 后处理）三个数**不许混报**；
   **经 NFS 的耗时含网络往返，绝不能计入板卡算子时延预算**。
4. **任何时延 / fps / 帧率数字必须标注是哪块板**（两块板并存，见 §十一·2）。
5. **板端 vs 服务器有差异时**：必须把板端中间产物喂给服务器实现做**三方 md5** 比对，才能证明哪一环零误差；**红线判定只看板端实测数**。
6. **换板三查**（交付到客户实际在用的板子前）：① 库的真实版本看 **SONAME**（不信 dpkg 包名）② 开发软链在不在（无 `.so` 软链时 `-lOpenCL`/`-lrga` 必失败 ⇒ 改绝对路径）③ demo 默认路径是不是旧板专属（必须板卡无关化 + 零参数可跑）。
7. **交叉编译产物内嵌构建路径** ⇒ 二进制 md5 只能在**同一绝对路径**下复现；跨路径比产物要比**语义**（NEEDED 集合 + 运行输出 md5），不许拿二进制 md5 当判据。
8. **板卡操作前先看磁盘**：`df -h /`（EVM3588 本地盘只剩 ~1.7G）。

## 八、算力归属与 host 资源闸门

- **重活上服务器**：训练 / 推理 / 评测 / 导出 / 长跑 / 任何 > 5 min 的任务 ⇒ 服务器 `192.168.99.40`；
  host（用户办公同机）只做**代码编辑、产物读写、md5 与口径抽检、文档编辑**。
- **host 禁止**：`nohup &` 挂常驻重活（沙箱回收 + 主机重启全灭）；与既有任务抢核。
- **开子代理前必须先量**：`uptime; free -m | head -2`；并按档位限并发：
  🟢 load ≤ 4 且 available ≥ 6 GB ⇒ ≤ 2 个（只读/轻量）｜🟡 load 4~8 或 available 3~6 GB ⇒ ≤ 1 个且只读｜🔴 load > 8 或 available < 3 GB ⇒ 一个都不开。
- **子代理不得**在 host 上跑编译 / 训练 / 推理 / 评测 / 数据下载 / 任何 > 5 min 的任务。
- **汇报里写「已开 N 个子代理」必须附开之前的 `uptime` / `free -m` 读数**。

## 九、双光 / 红外口径

1. **红外极性翻转（白热/黑热）必须由外部信号显式触发模板重置**；**不许用「与锚定模板的相似度」自动判**（极性一翻，相似度直接失效）。
2. **两个上游都没有红外分支与在线模板更新**（已核实，见 `memory.md` §2）⇒ 「单模型兼容双光」是**目标**不是现状；达成前不得写进交付说明。
3. **混训必须受控 A/B**：可见光 : 红外 = 1 : 1 是**起点**不是结论；**源域（可见光）不得明显退化**；可见光 / 红外 / 混合三个口径**分别报**。
4. **红外数据集**（Anti-UAV410 / LasHeR 等）需自写 dataset 类；接入前先做**划分防泄漏自检**与 **GT 分母对账**（分母 ≠ 文件数）。

## 十、子代理纪律

1. 派生子代理时**必须把上面铁律原文写进 context**（否则它不知道自己被禁止启动重活、禁止改服务器、禁止碰 submodule）。
2. 每个子代理给**明确的、非重叠的文件范围**，并声明「你不是仓库里唯一的 agent —— 不要回滚别人的改动」。
3. **子代理的结论是自述**：落盘产物与外部副作用必须由主控**自行复核**（回读文件 / md5 / 远端重查）后才可对外汇报。
4. 用完就关（不关会白占内存）。

---

## 十一、环境：服务器 / 板卡 / NFS / 交叉编译（与 yolo 工程同环境）

> 🔴 **本节数值全部来自 yolo 工程实测记录**（`manu/memory/rules.md` §二 / §1b / §2b，含 2026-11-20 重装后的当前生效表）。
> 板卡事实的**唯一权威来源**是 yolo `manu/memory/board_swap_20261110.md`；本节是摘要，冲突时以那份为准。

### 1. 训练 / 推理服务器

| 项 | 值 |
|:--|:--|
| SSH | `ssh -p 32222 huangzhe@192.168.99.40`（**22 端口是关闭的**，用 22 会 `Connection refused`） |
| conda 环境 | `uav`：`source /home/huangzhe/anaconda3/etc/profile.d/conda.sh && conda activate uav` |
| yolo 的服务器工程目录 | `/tmp/pycharm_project_a7d966e6`（2026-11-20 起，**真实目录** 854 M）；harness 运行时根 `/tmp/pycharm_project_10ae9e2e`（2026-11-16 已恢复为真实目录 86 MB，仍作惯用 upload 落点；**upload 前必须确认它是真实目录不是软链**） |
| **本工程（gimbal-sot）服务器目录** | **待用户指定** —— 不要自行假设，也不要直接往 yolo 的目录里塞本工程代码 |
| 数据集根 | `/mnt/data/siping/datasets` |
| 盘 | 服务器 `/tmp` 是 **ext4 真实盘**（非 tmpfs，重启不清空，但写满会丢）；持久盘 `/mnt/data`（7.4 T）⇒ **关键产物必须另存 `/mnt/data`** |

### 2. RK3588 板卡（**两块并存**，2026-11-18 更正）

| 板 | SSH | 系统 | 备注 |
|:--|:--|:--|:--|
| **EVM3588**（原实验板） | `ssh -p 22 root@192.168.0.64` | Ubuntu 20.04.6 / **librknnrt 2.3.0** / hostname `evm3588` | RAM 7.7 GiB；本地盘 16 G 总 / **1.7 G 可用**；OpenCL 可用 |
| **Orange Pi CM5**（嵌入式同款） | `ssh -p 22 root@192.168.0.211` | Debian 12 / **librknnrt 2.2.0** / hostname `orangepicm5` | RAM 7.8 GiB；2026-11-18 记录当时 `/dev/rknpu*` 缺失、**跑不了 rknn 推理** |

- 🔴 **口令**：见 yolo `manu/memory/rules.md` §1b（明文）。**不得写入任何对外汇报材料或代码仓库** ⇒ **本仓库不复制口令**，只记位置。
- 🔴 **任何时延 / fps / 帧率数字必须标注是哪块板**（两板 librknnrt 版本与系统都不同）。
- **口令登录方式**：host **无 `sshpass`** ⇒ 用 `SSH_ASKPASS` + `setsid -w ssh`（`SSH_ASKPASS_REQUIRE=force`），脚本放 `/tmp`（700）**不得进仓库**；
  或用 `pexpect`（yolo 已封装 `manu/pipeline/opencl/board/deploy_and_run.py`，口令走 `RK3588_PASSWORD` 环境变量，**不写文件**）。
- **NPU 探针（唯一正确姿势）**：`readlink -f /sys/class/drm/card*/device/driver` 出现 `.../drivers/RKNPU` 即可。
  ⚠️ **不要用 `/dev/rknpu` 判断**（RKNPU 0.9.8 以 **DRM 子系统**注册，设备节点是 `/dev/dri/card1`；`lsmod` 查不到属正常）。
  教训：**断言「某硬件不可用」前必须先证明探测手段对该版本有效**。
- 板卡有 `gcc/g++ 9.4.0` / `make` / `cmake`（**可原生编译**），但**没有 OpenCV C++ SDK**（pip wheel 的 `cv2` 不提供头文件与可链接库；`import cv2` 成功 **不等于**装了 OpenCV）。

### 3. 板卡 ↔ host 数据交换（NFS，**板卡挂 host**）

```bash
# 在板卡上执行（root）—— 2026-10-14 起唯一有效写法
mount -t nfs 192.168.0.115:/run/media/manu/SSD960-LOCAL/nfs /mnt/manu -o nolock,soft,timeo=5,retrans=2
```

- host IP `192.168.0.115`；导出目录在 **SSD960-LOCAL 独立盘**（880 G 总 / 782 G 可用）。
- **host 侧导出可能未生效**：`/etc/exports` 有条目但内核导出表可能为空 ⇒ 板卡挂载前需 `sudo exportfs -ra`（**agent 无 sudo ⇒ 需用户执行**）。
- **属主坑**：板卡 root 写出的文件在 host 上属 `root:root` ⇒ host 侧 `manu` 删改需 sudo，或由**板卡侧 `chown 1000:1000`**。
- **通道分工**：**可执行文件放板卡本地盘**（如 `/root`）；输入数据与输出产物走 `/mnt/manu`（经 NFS 执行易 `Text file busy`；方向反转后此结论**待复验**，复验前按此执行）。
- 🔴 **经 `/mnt/manu` 的耗时含网络往返，绝不能计入板卡算子时延预算**；板卡时延一律以**本地盘数据 + `--timing` 分段表**为准。
- `/mnt/manu` **只是数据交换区，不是代码同步链路**；旧方向的 `/home/manu/nfs` 已不在导出表，**勿照抄旧命令**。

### 4. 本地 SSHFS 镜像

```bash
# 代码镜像（yolo 工程专用）
sshfs -p 32222 huangzhe@192.168.99.40:/tmp/pycharm_project_a7d966e6 /home/manu/mnt/pycharm_project_a7d966e6
# 数据集镜像
sshfs -p 32222 huangzhe@192.168.99.40:/mnt/data/siping/datasets /home/manu/mnt/datasets
```

⚠️ **口径冲突（照实记录，别猜）**：yolo `rules.md` 铁律〇把代码镜像当**同步落地区**（`cp -av`），
而 yolo `manu/AGENTS.md` §4 / §4.1（2026-12-08）写它是**只读 ro、不是推送通道**，且沙箱出网被封 ⇒ Agent 不能自行在服务器起活。
⇒ **本工程口径：先实测可写性 / 连通性再决定**；不能假定可写，也不能假定能 ssh。

### 5. RK3588 交叉编译与 SDK（**只放 x86 本地，严禁上板**）

| 项 | 值 |
|:--|:--|
| 工具链 | `/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/rk3588/rk3588_cross_toolchain/gcc-buildroot-9.3.0-2020.03-x86_64_aarch64-rockchip-linux-gnu` |
| **前缀** | **`aarch64-rockchip-linux-gnu-`**（**唯一带 sysroot**；glibc 2.29，板卡 2.31 ⇒ 向后兼容 OK）。`aarch64-rockchip930-linux-gnu-` **无 sysroot**，不可用 |
| sysroot | `<TC>/aarch64-rockchip-linux-gnu/sysroot`（**无 OpenCV、无 OpenCL**） |
| SDK | `/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/rk3588/rk3588_sdk` |
| 🔴 纪律 | **严禁 `-I/usr/include`**（会把 x86 glibc 头拖进交叉编译）；`-ffp-contract=off` 与**拒绝 fast-math** 必须保留 |

### 6. 本机产物区（**仓库之外**）

`/run/media/manu/3061aec8-10bf-45ee-abd2-03ec85b7f084/workspace/cache/gimbal-sot/`

### 7. Hi3519A

**本工作区暂无 Hi3519A 板卡与工具链**（yolo 环境只有 RK3588 两块板）⇒ `docs/03` §2 的 NNIE 路线**全部待验证**，
动手前必须先确认硬件与工具链到位，并**逐条查官方算子支持文档**（不要凭记忆下结论）。
