---
name: edge-deploy-operator
description: |
  Export a pinned tracker backbone to an edge NPU and verify it on the board: ONNX to RKNN (RK3588)
  or NNIE (Hi3519A) conversion, the upstream numerical alignment gates, serial one-run-one-verify
  board discipline, and separate latency reporting for the search graph, the template graph and the
  end-to-end path. Load this skill whenever the user asks to 导出模型 / 转 rknn / 上板跑一下 / 跑 benchmark /
  数值对齐过没过 / 板端延时多少, or when a board run fails, or when a converted model drifts from the
  PyTorch reference. Do NOT use it to design tracker algorithms, to train or fine-tune a model, or to
  judge whether a tracker change may ship (use tracker-gatekeeper).
metadata:
  short-description: 端侧导出与板上验证（RKNN / NNIE）
---

# Edge Deploy Operator

把已固定的跟踪底座导出到端侧 NPU 并在板上验证。**「跑通」不算验收，数值对齐 + 口径分开的时延才算。**

## 0. 先确认这四件事（缺一件就别往下走）

| 项 | 为什么 | 怎么确认 |
|:--|:--|:--|
| **授权** | 导出 / 上板 / benchmark 属重活（`memory/rules.md` 〇之三） | 用户当轮明确点头 |
| **哪块板** | 两块板并存、librknnrt 版本不同（`rules.md` §十一·2） | `ssh -p 22 root@<ip>` 后看 `/etc/os-release` 与 `librknnrt.so`；**结论必须写进报告** |
| **toolkit / runtime 版本** | 上游 README 声明 tested with **v2.3.2**；yolo 工程实测 2.5.0 在 SDPA 融合上崩 ⇒ **优先 2.3.2** | 转换机 `pip show rknn-toolkit2`；板上 runtime 版本 |
| **权重就位 + 板卡磁盘** | 权重不入库（Google Drive + SHA-256）；EVM3588 本地盘只剩 ~1.7 G | `sha256sum weights/TaCo-T.pth` 对 `third_party/TaCo-Tracker/weights/README.md`；板上 `df -h /` |

## 1. RK3588（Rockchip NPU）—— 上游已有现成链路

上游 `third_party/TaCo-Tracker` 已把 Rockchip 路径写完（`deploy/` + `benchmark/`），**不要自己重写导出器**：

```bash
# 转换机（x86-64 Linux），在 third_party/TaCo-Tracker 目录下
python deploy/export_onnx.py --model TaCo-T --weights weights/TaCo-T.pth
python deploy/export_rknn.py --model TaCo-T --out build/rknn/TaCo-T --graph both --target rk3588 --verify-sim

# 板上（拷 build/rknn/TaCo-T/ + deploy/ + benchmark/ + tracker.py；板上零 PyTorch / 零 ORT）
python deploy/rv1126b_demo_video.py --model-dir build/rknn/TaCo-T \
  --input sample.mp4 --init-bbox 120,80,96,64 --output tracked_rk3588.mp4
python benchmark/rv1126b_benchmark.py --model-dir build/rknn/TaCo-T/search \
  --graph search --disable-cpuidle --out results/rk3588_t_search.json
python benchmark/rv1126b_benchmark.py --model-dir build/rknn/TaCo-T/template \
  --graph template --warmup 20 --disable-cpuidle --out results/rk3588_t_template.json
```

- `--target` 默认 `rv1126b`；**RK3588 必须显式 `--target rk3588`**。脚本名里的 `rv1126b` 只是命名，
  `benchmark/rknn_runtime.py` 是通用 ctypes 封装（`librknnrt.so`）。
- 导出是**两图**：`template`（每视频一次）+ `search`（每帧热路径）⇒ 板上只需常驻 search 图。
- 🔴 上游 RKNN 导出**只做 FP16**（`deploy/export_rknn.py:62` `rknn.build(do_quantization=False)`）。
  **INT8 无现成路径**：要量化就自己加，且必须自测掉点与延时收益，**不要沿用「INT8 零掉点」的说法**。

## 2. 数值对齐门（**硬判据，先过这一关再谈 FPS**）

来自上游 `README.md` §7 与 `deploy/verify_utils.py`，直接当我们的回归判据：

| 对象 | 判据 |
|:--|:--|
| 搜索图输出 | 有限值；**相对 L2 ≤ 0.02**；**最大绝对误差 ≤ max(0.005, 0.05 × 参考最大绝对值)**；**预测峰值格不变**；**解码框 IoU ≥ 0.98** |
| 模板算子缓存 | 有限值 + **相对 L2 ≤ 0.02** |
| RKNN 搜索图 | **零 CPU fallback 算子**（benchmark 自带检查） |
| ONNX 阶段 | ORT FP32 vs PyTorch FP32：相对 L2 ≤ 1e-4、峰值格一致、框误差 ≤ 1e-5（`export_onnx.py` 自带） |

板端 vs 服务器有差异时：**把板端中间产物喂给服务器实现做三方 md5 比对**，定位到具体环节；
**红线判定只看板端实测数**，服务器数字不得冒充板端数。

## 3. 时延口径（**三个数必须分开报**）

| 口径 | 含义 |
|:--|:--|
| 搜索图 | 图执行（含缓存算子），**不含裁剪预处理与 host 端框解码** |
| 模板图 | 每视频一次，单独量 |
| 端到端 | 含裁剪 + 解码 + 后处理 + 状态机 |

- 计时方式（上游口径）：**5 轮 ×（5 次 warmup + 1000 次计时）取轮均值的中位数**。
- 🔴 **经 NFS（`/mnt/manu`）的耗时含网络往返，绝不能计入板卡算子时延预算**；板卡时延以本地盘数据 + `--timing` 分段表为准。
- 🔴 上游 README 的 **183.6 FPS 是 RV1126B**，**不是 RK3588**；任何 fps / 时延数字**必须标注哪块板**。

## 4. 板端纪律

1. **串行 + 一跑一验**；同一个测试**连续失败 2 次即停下来查根因**（换参数重试 = 再建一轮 NPU 上下文，
   yolo 实测连跑 5 次 create/destroy 把板卡拖到失联）。
2. 板卡失联时先分清「板子挂了」还是「本机网络坏了」（`ping 网关` + `ip neigh show`），**不要改本机网络配置**。
3. **可执行文件放板卡本地盘**（如 `/root`），数据与产物走 `/mnt/manu`（经 NFS 执行易 `Text file busy`）。
4. 板卡 root 写出的文件在 host 属 `root:root` ⇒ 需要 host 侧删改时由**板卡侧 `chown 1000:1000`**。
5. 口令**不写进任何文件**（走 `RK3588_PASSWORD` 环境变量或交互输入）；本仓库不复制口令。
6. **NPU 探针**：`readlink -f /sys/class/drm/card*/device/driver` 出现 `.../drivers/RKNPU` 才算可用；
   **不要用 `/dev/rknpu` 判断**（RKNPU 以 DRM 子系统注册，节点是 `/dev/dri/card1`）。

## 5. Hi3519A（NNIE）—— **全部待验证，先查官方文档**

- 两个上游仓库**都没有** HiSilicon / NNIE 脚本；**LightFC 连 ONNX 导出脚本都没有**（只有 `lib/test/utils/deploy.py` 的保存路径工具函数）。
- 路线建议（**未验证**）：先用 **LightFC 的 MobileNetV2 配置**探路（纯卷积 + PW 相关），`lightfc-vit` 先不要上；
  TaCo 的 `target-aligned correlation`（MatMul）+ RepConv + 模板图 lowering 需**逐算子核对 NNIE 算子支持表**。
- 动手前逐条查证：算子支持表 / 双图是否可行 / INT8-INT16 量化掉点 / 固定输入尺寸对搜索倍率的影响 / 帧率预算。
- **不要凭记忆下结论**；本工作区**暂无 Hi3519A 硬件与工具链**（见 `memory/memory.md` §1.2）。

## 6. 交付记录（缺一项视为未完成）

脚本相对路径 + **可复制完整命令** + **执行机**（转换机 / 哪块板）+ **产物路径** + **数值门逐项结果** + **三个时延口径**。
产物落仓库外（`workspace/cache/gimbal-sot/` 或服务器 `/mnt/data/...`），**不入库**。

## 7. 禁止

- 不改 `third_party/`（要改走 `patches/`，见 `rules.md` 〇之二）；不自启未授权重活；不 push。
- 不把「跑通」当验收；不把服务器数字当板端数字；不把 RV1126B 的数当 RK3588 的数。
- 不在板上高频重建 NPU 上下文；不在 host 上跑 > 5 min 的活（`rules.md` §八）。

参考：`docs/03-端侧部署路线.md`、`memory/memory.md` §3、`memory/rules.md` §七 / §十一。
