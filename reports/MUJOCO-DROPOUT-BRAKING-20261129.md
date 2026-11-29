# MuJoCo 位置观测失联制动对照

2026-11-29 · 本地仿真研究

在同一个无摩擦平面模型中，位置观测永久中断后，采用本地速度反馈的三组全部停稳。从首次判定观测过期到确认停稳用时 0.662–0.674 秒，达到低速窗口前累计移动 10.05–11.14 厘米。短时中断组在新位置观测到达时已显著减速，三组均未在恢复前完成持续 0.30 秒的停稳确认。

## 对照设计

沿用原实验固定版本的 1 kg 二维滑块、绝对时间和位置控制器。物理步长为 2 ms，控制器每 20 ms 更新一次。位置测量延迟 40 ms，独立高斯噪声标准差为 3 mm。通信条件为全程正常、0.40–1.00 秒不产生上游位置样本、0.40 秒起不再产生上游位置样本。每种条件与策略使用同样的三个随机种子（73、97、131），共 45 个回合，每回合 4 秒。[已发表的基线实验](../docs/embodied-ai/mujoco-stale-force.md) · [固定模型与控制器](https://github.com/VirtualSelect/hohoo-embodied-agent/tree/335e756bb7e86ded9128b7c9b978636a4069fa61/experiments/planar_reliability)

位置样本年龄超过 100 ms 时，分别继续使用旧观测、将力设为零、随样本年龄衰减至零、使用本地速度反馈施加反向力，以及在本地速度不可用时回退为零力。速度反馈由仿真适配层从当前步之前的 `qvel` 生成，控制器只读取同一仿真时刻的样本。制动力按各轴 `-8 × v` 计算，并限幅在 ±5 N。短时失联在 0.50 秒触发制动判断，于 1.04 秒恢复位置控制，评价窗口为 0.54 秒。[冻结协议](../scripts/research/mujoco-dropout-braking/protocol.json)

停稳依据是平面速度不超过 0.04 m/s，且连续保持至少 0.30 秒。停止距离是从首次判定过期到该低速窗口起点的累计路径长度。确认用时算到窗口末尾。若恢复前未确认停稳，停止距离和确认用时均记为空。另保留所有策略从触发开始的前 0.50 秒路径长度，用于在同一时间窗口比较移动量。

## 结果

| 观测过期后的策略 | 永久失联确认停稳 | 短时失联恢复前确认停稳 | 触发后前 0.50 秒移动 |
| --- | ---: | ---: | ---: |
| 继续使用旧观测 | 0/3 | 0/3 | 19.80–39.25 cm |
| 零力 | 0/3 | 0/3 | 42.70–46.04 cm |
| 力衰减至零 | 0/3 | 0/3 | 36.77–41.96 cm |
| 本地速度反馈制动 | 3/3 | 0/3 | 10.37–11.44 cm |
| 本地速度不可用，回退零力 | 0/3 | 0/3 | 42.70–46.04 cm |

短时失联时，本地速度反馈组在恢复前的末次速度为 0.0084–0.0094 m/s。三条轨迹连续低速 0.166–0.178 秒。以种子 73 为例，速度从仿真时刻 0.862 秒起低于阈值，至恢复边界 1.040 秒累计 0.178 秒。永久失联下，同一个种子在 1.162 秒完成判定。这一对轨迹说明，单点低速读数会比持续停稳判定更早给出结果。

本地速度不可用时，三种通信条件下的九条轨迹与各自的零力对照一致。正常通信组未触发降级，五种策略在同一种子下的轨迹一致。原实验还要求仿真末尾 0.30 秒内同时保持目标误差低于 1.5 厘米、速度低于 0.04 m/s。在本轮选定的延迟与噪声组合下，45 个回合都未通过原目标门槛，停稳回合也未通过。

结果适用于当前单一无接触场景、固定控制周期和理想无延迟的本地速度输入。局部采样抖动、延迟、噪声、失效和实际执行器均有待进一步研究。本轮没有开展硬件试验。

## 复算

在博客仓库根目录运行。输出目录须为新目录。

```zsh
git clone https://github.com/VirtualSelect/hohoo-embodied-agent.git /tmp/hohoo-embodied-agent-study
git -C /tmp/hohoo-embodied-agent-study checkout --detach 335e756bb7e86ded9128b7c9b978636a4069fa61
python3.12 -m venv /tmp/hohoo-brake-venv
/tmp/hohoo-brake-venv/bin/python -m pip install 'mujoco==3.3.7' 'numpy==2.2.6'
/tmp/hohoo-brake-venv/bin/python -B scripts/research/mujoco-dropout-braking/run.py \
  --repo /tmp/hohoo-embodied-agent-study --out /tmp/mujoco-braking-replay
/tmp/hohoo-brake-venv/bin/python -B scripts/research/mujoco-dropout-braking/audit.py \
  --repo /tmp/hohoo-embodied-agent-study --run /tmp/mujoco-braking-replay
```

两次独立运行生成的协议、47 份 gzip 轨迹和审计输出逐字节一致，包含 90,000 个主实验物理步和两条阈值复测轨迹。新鲜度从 90 ms 调整至 100 ms 后，过期发生时间从 0.48 秒移至 0.50 秒。原配套版本 11 项测试通过。审计复算 27 条原策略轨迹，对比原归档的六列位置、速度和力，最大绝对差为 `3.22e-13`。两次复算采用 macOS arm64、Python 3.12.14、MuJoCo 3.3.7 与 NumPy 2.2.6。[逐回合结果与校验清单](mujoco-dropout-braking-20261129.json)
