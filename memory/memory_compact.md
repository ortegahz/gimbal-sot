# gimbal-sot · 精简背景（5 分钟上手卡）

> **用途**：新会话 5 分钟建立上下文。详细证据看 `memory/memory.md`（索引头 + 活章）与 `memory/archive/`。
> **配套**：方法论 SOP 在 `skills/`（4 个 skill + `REGISTRY.md`），**不在本文件重复**。
> **铁律正文**：`memory/rules.md`（动手前必读）。

---

## 0. 30 秒摘要

**吊舱（机载/车载光电转台）单目标跟踪（SOT）工程**，目标平台 = **端侧 NPU ARM（RK3588 / Hi3519A）**。
三个核心难点：**高频角抖动把目标甩出局部搜索窗**、**剧烈晃动造成运动模糊污染模板**、**可见光与红外（白热/黑热）成像机理差异大**。

当前阶段 = **底座选型 + 下载 + 结构整理 + 改造/部署清单**。**未训练、未导出、未上板、无权重。**

| 优先级 | 底座 | pin | 许可 | 定位 |
|:--|:--|:--|:--|:--|
| **P0** | **TaCo-Tracker**（`TsingWei/TaCo-Tracker`） | `2c9aa91`（2026-11-26） | Apache-2.0 | **RK3588 主力**：自带 ONNX / ncnn / **RKNN** 导出与数值校验 |
| **P1** | **LightFC**（`LiYunfengLYF/LightFC`） | `97dc340`（2024-01-12） | MIT | **Hi3519A / 低算力备选**：纯卷积骨干（MobileNetV2）；**无导出脚本** |

两个上游以 **git submodule** 挂在 `third_party/`，**父仓库一行不改**（要改走 `patches/`）。

## 1. 三条工作线状态

| 线 | 状态 | 关键事实 |
|:--|:--|:--|
| 底座选型 + 下载 | ✅ 收口 | 见上表；理由与代码级证据在 `docs/01` |
| 结构 / 文档 / 记忆库 / skill | ✅ 收口 | `README.md` + `docs/00~03` + `memory/` + `skills/`；本地提交，**无 remote、未 push** |
| 4 项吊舱外挂 | ⬜ 未开工 | 落点已在 `docs/02` 定位到文件/函数；**未写自研代码** |
| 端侧导出 / 上板 | ⬜ 未开工 | 路线与验收门见 `docs/03`；RK3588 起点 = `export_rknn.py --target rk3588` |
| 训练 / 混训 | ⬜ 未开工 | 无数据集、无训练脚本、无权重 |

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

1. **GMC / 陀螺前馈引导搜索窗**（不改模型、不重训）⇒ 最快验证「抖动是不是主因」。
2. **迟滞状态机 + 局部→全局重检测**（不改模型）⇒ 兜住「飞出窗 → 死锁在杂波」。
3. **受门控的动态模板**（需训练/微调；红外极性翻转必须由**外部信号**触发重置）。
4. **搜索倍率 4.0 → 5.0~6.0 + 可见光/红外 1:1 混训 + 抖动/模糊/极性增强**（必须重训，最贵）。

部署侧并行：RK3588 走 `deploy/export_onnx.py` → `deploy/export_rknn.py --target rk3588` → 板上 demo / benchmark。

## 5. 三个待用户确认的阻塞项

1. 吊舱是**可见光/红外两路独立切换（单模态）**还是**双光同时输入融合**？
2. **服务器侧 gimbal-sot 工程目录**用哪个？
3. **Hi3519A 板卡与工具链**在哪？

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
```
