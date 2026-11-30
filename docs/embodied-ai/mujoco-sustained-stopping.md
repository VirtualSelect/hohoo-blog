---
title: "MuJoCo 持续停稳：低速滑行、分段制动与位置力限幅"
description: "三轮配对仿真追踪高噪声下的再次越阈，复现种子 2017 的施力反例，并核对限幅、滑行距离和三个独立留出集。"
slug: "/embodied-ai/mujoco-sustained-stopping"
status: "published"
published_at: "2026-11-30"
reading_minutes: 9
domain: "embodied-ai"
article_kind: "case-study"
difficulty: "intermediate"
prerequisites: ["doc:embodied-ai/mujoco-dropout-braking"]
related: ["lab:planar-reliability", "project:hohoo-embodied-agent"]
---

速度已经连续 0.30 秒低于阈值，滑块还会被控制器重新推快吗？在上一篇的高噪声永久失联组里，12 条轨迹都曾确认停稳，之后全部再次越阈。这一篇用三轮仿真追踪控制力、累计移动和再次越阈，保留每轮失败的样本。[上一篇观测失联制动实验](/docs/embodied-ai/mujoco-dropout-braking) · [实验档案](/labs/planar-reliability)

沿用 1 kg 的无摩擦平面模型，物理步长 2 ms，控制周期 20 ms。每轴速度观测高噪声的标准差为 0.08 m/s。首次停稳的门槛是**真实平面速度连续 0.30 秒不超过 0.04 m/s**。联合判据还要求在失联判定后 1.20 秒内确认，确认后的完整两秒持续低于或等于同一阈值。停止距离从触发算到低速窗口起点，确认后路径从确认状态算起，两项 P95 预算分别为 15 和 5 厘米。

<span id="sustained"></span>

## 第一轮：去噪能阻止重新增能，撤力仍会滑行

从发布版复跑上轮高噪声基线，确认 12/12 首次停稳后再次越阈。随后从同一状态分叉为继续带噪制动、去噪后继续制动和撤力。两条轨迹在分叉前已越阈。其余 10 条在分叉时仍低速，继续带噪的 10/10 在各自的后续窗口中重新越阈，去噪和撤力组均为 0/10。

配对窗口覆盖分叉后 0.90–2.00 秒。去噪制动的累计路径中位数为 **0.232 厘米**，撤力组为 **3.098 厘米**。无摩擦模型撤力后会维持入段时的速度，因此仍需直接测量路径长度。继续带噪组的对应路径中位数为 5.194 厘米，物理步正向动能增量之和的中位数为 14.087 mJ。

288 回合开发矩阵比较了原始速度、两档指数平滑和两档制动增益。冻结的 `Kd=4` 加 80 ms 平滑在新种子 `1000–1059` 上皆按时确认，随后两秒 **26/60** 再次越阈，联合通过 **34/60**。停止距离 P95 为 15.0195 厘米，确认后两秒路径 P95 为 5.1371 厘米，两项均超预算。[第一轮完整审计](https://huhohoo.com/research/mujoco-sustained-stopping/sustained-results.json)

<span id="staged"></span>

## 第二轮：分段制动缩短路径，主动保持仍有反例

回看三个失败种子，1035 在确认后的下一次施力中，估计速度与真实运动方向相反，10 ms 后再次越阈。1038 的确认后两秒路径为 5.394 cm，其中 85% 发生在真实速度仍满足阈值的步。1059 的较长停止距离在制动前段就已经形成。这三个样本进入下一轮开发集，留出使用新种子。

下一轮比较恒定制动、分段速度反馈、分段撤力和主动低速保持。候选用已发出的限幅力命令与模型质量补偿速度样本，再取累计均值。高增益先减速，低速阶段按估计速度和积分得到的相对位移施力。估计及阶段切换均使用可用测量与历史命令，真实速度仅用于审计。

在新种子 `2000–2059` 上，冻结候选 **59/60** 联合通过，停止距离和确认后两秒路径 P95 分别为 11.21 和 3.64 厘米。和只撤力的策略从同一低速切换状态比较，随后两秒的路径中位数由 **9.22 降至 2.82 厘米**。其中 59 对缩短，例外是种子 **2017**。[第二轮完整审计](https://huhohoo.com/research/mujoco-sustained-stopping/staged-results.json)

2017 在仿真时刻 1.056 秒确认，0.282 秒后再次越阈。1.320 秒的真实 x 速度为 −0.03938 m/s，估计只到 −0.00955 m/s。速度阻尼在 x 方向给出约 +0.03821 N，位置恢复力给出约 −0.06421 N。合力随真实运动做正功，滑块重新加速。该样本及撤力、上轮策略的配对轨迹保存在反例包内。[下载失败反例与配对轨迹](https://huhohoo.com/research/mujoco-sustained-stopping/counterexamples.zip)

<span id="position-guard"></span>

## 第三轮：限制位置项，再按速度余量衰减

固定绝对限幅、相对阻尼限幅、按估计速度衰减和按带噪声余量的速度评分衰减均进入对照。冻结候选先把位置项的模长限制在阻尼项模长的 **50%**，再以 `估计速率 + 2.45 × σ / √n` 为评分。评分在 0.020 至 0.040 m/s 之间时线性减弱位置项，达到 0.040 m/s 时移除位置项，速度阻尼继续工作。`σ` 取配置的每轴噪声标准差，`n` 为已采样次数。

![2017 的四种速度轨迹同在 1.056 秒确认。原保持和仅按估计速率衰减的轨迹随后超过 0.04 米每秒，单独相对限幅与冻结组合随后都低于阈值。](/img/research/mujoco-sustained-stopping/seed-2017-speed.png)

2017 原保持在 1.338 秒越阈，仅按估计速度衰减的对照在 1.332 秒越阈。单独相对限幅以及冻结组合在该回合均未再越阈。冻结组合将确认后两秒累计路径从 **5.086 降至 4.448 厘米**，峰值速度从 **0.04116 降至 0.02950 m/s**。图中横轴使用绝对仿真时钟，失联在 0.500 秒被判定。

![2017 越阈附近的施力。上图比较原保持和冻结组合各自的 x 轴位置力和速度阻尼，下图比较按各自真实二维速度计算的合力功率。](/img/research/mujoco-sustained-stopping/seed-2017-force.png)

原保持和冻结组合沿各自的轨迹施力。图中的冻结组合也出现了正功。在整个低速段，2017 的位置项正功之和由 **1.618 降至 0.378 mJ**。带噪声余量的评分基于当前噪声与物理模型，真实速度仍独立用于验收。[第三轮完整审计](https://huhohoo.com/research/mujoco-sustained-stopping/guarded-results.json)

在 320 回合开发矩阵中选定规则并冻结后，才打开新留出种子 `3000–3059`。下表为同批高噪声永久失联的结果。

| 指标 | 同批上轮主动保持 | 冻结组合 |
| --- | ---: | ---: |
| 1.20 秒内确认且随后两秒未再次越阈 | **60/60** | **60/60** |
| 整个确认后失联段再次越阈 | 0/60 | 0/60 |
| 停止距离 P95（预算 15 cm） | 11.18 cm | 11.25 cm |
| 确认后两秒累计路径 P95（预算 5 cm） | 3.84 cm | 3.61 cm |

**同批上轮策略也全部通过。** 这一批直接测得的差异包括累计路径和位置项做功，两个策略的越阈计数相同。短时失联恢复前，冻结组合的末速 P95 从 **0.03344 升至 0.03564 m/s**，完整 0.54 秒路径 P95 从 11.57 增至 11.62 厘米。正常通信的 60 对轨迹逐字节一致。

实验使用已知质量、实际施力与限幅命令一致的无摩擦仿真。位置锚点由估计速度积分得到。结果适用于这里的模型和噪声分布。实验执行、审计和文本整理由 Codex 完成。

<span id="reproduce"></span>

## 复算三轮实验与查看反例

从空目录启动，使用 Python 3.12、MuJoCo 3.3.7、NumPy 2.2.6，以及相同的配套仓库固定提交。复现脚本先复算已发布的基线，再按顺序执行三轮机制与矩阵、锁定候选、跑各自的留出审计。所有轨迹、清单和审计结果都写入新的输出目录。[下载三轮复现包](https://huhohoo.com/research/mujoco-sustained-stopping/study.zip) · [固定场景和控制器](https://github.com/VirtualSelect/hohoo-embodied-agent/tree/335e756bb7e86ded9128b7c9b978636a4069fa61/experiments/planar_reliability)

```sh
curl -fL https://huhohoo.com/research/mujoco-sustained-stopping/study.zip -o study.zip
unzip study.zip -d study
git clone https://github.com/VirtualSelect/hohoo-embodied-agent.git hohoo-embodied-agent-study
git -C hohoo-embodied-agent-study checkout --detach 335e756bb7e86ded9128b7c9b978636a4069fa61
python3.12 -m venv .venv
.venv/bin/python -m pip install 'mujoco==3.3.7' 'numpy==2.2.6'
PYTHON="$PWD/.venv/bin/python" sh study/reproduce.sh hohoo-embodied-agent-study braking-replay
```

可选装 Matplotlib 3.10.8，从第三轮开发矩阵重画两张 2017 轨迹图。

```sh
.venv/bin/python -m pip install 'matplotlib==3.10.8'
.venv/bin/python -B study/scripts/research/mujoco-dropout-braking/plot_guarded.py \
  --run braking-replay/guarded/matrix --out braking-figures
```

第一次持续停稳实验保留种子 1035、1038、1059 的失败轨迹及配对原策略。第二轮保留 2017 的主动保持、撤力和上轮策略。第三轮保留 2017 的限幅、衰减与冻结组合轨迹，包内清单提供文件指纹。[反例轨迹和校验清单](https://huhohoo.com/research/mujoco-sustained-stopping/counterexamples.zip)
