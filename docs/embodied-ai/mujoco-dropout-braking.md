---
title: "MuJoCo 失联制动：本地速度反馈能否让滑块停稳"
description: "两轮 MuJoCo 对照测量停稳用时、距离和再次越阈，覆盖理想反馈、本地延迟、噪声与缺样。"
slug: "/embodied-ai/mujoco-dropout-braking"
status: "published"
published_at: "2026-11-29"
updated: 2026-11-30
reading_minutes: 7
domain: "embodied-ai"
article_kind: "case-study"
difficulty: "intermediate"
prerequisites: ["doc:embodied-ai/mujoco-stale-force"]
related: ["lab:planar-reliability", "project:hohoo-embodied-agent"]
---

上游位置观测中断时，如果控制器还能在本地测到速度，可以用反向力让滑块减速。理想速度反馈在永久失联的 3 组对照中全部停稳。加入每轴标准差为 0.08 m/s 的速度噪声后，永久失联的 12 组也都曾达到停稳判据，之后却全部再次越过速度阈值。

两轮实验分别回答两个问题。能读到速度时，滑块需要多久、多远才能停稳？速度反馈会迟到、带噪声或缺样时，这个结果能否维持？[上一篇失联实验](/docs/embodied-ai/mujoco-stale-force) · [实验档案](/labs/planar-reliability)

后续三轮继续追踪停稳后再次越阈与低速滑行，并用种子 2017 对照位置力限幅和近阈衰减。[持续停稳续篇](/docs/embodied-ai/mujoco-sustained-stopping)

<span id="study-design"></span>

## 在什么条件下算停稳

沿用 1 kg 无摩擦二维滑块，物理步长 2 ms，控制周期 20 ms。上游位置采样有 40 ms 延迟和 3 mm 噪声。位置样本年龄超过 100 ms 时触发降级。两种失联均在仿真时刻 0.500 秒触发，短时失联在 1.040 秒恢复。

适配层从仿真步前状态读取本地速度，控制器使用带采样时间的速度反馈。制动力按各轴 `-8 × v` 计算，限幅在 ±5 N。超龄或缺失反馈触发零力回退。第二轮按到达时间接收样本，当有多个样本可用时选取采样时间最新的一条。

停稳要求**真实平面速度不超过 0.04 m/s，并连续保持 0.300 秒**。停止距离是从失联判定到低速窗口起点的累计路径。确认用时算到窗口末尾。短时失联的统计截止于恢复边界，恢复后的控制不能补齐失联期间的停稳窗口。研究还单列首次确认之后是否再次越过阈值。

下列三张图以首次判定过期的时刻为横轴零点。正文中的 1.022、1.110 和 1.436 秒沿用从仿真启动开始的时钟。

<span id="ideal-feedback"></span>

## 第一轮：理想反馈可以停多快

三个种子配对比较继续使用旧观测、零力、力衰减、理想本地速度制动，以及无本地速度时回退零力。加上无失联对照，共 45 回合。

| 策略 | 永久失联确认停稳 | 短时失联恢复前确认停稳 |
| --- | ---: | ---: |
| 继续使用旧观测 | 0/3 | 0/3 |
| 零力 | 0/3 | 0/3 |
| 力衰减 | 0/3 | 0/3 |
| 理想速度制动 | 3/3 | 0/3 |
| 本地速度缺失，回退零力 | 0/3 | 0/3 |

![种子 73 永久失联后的速度对照，理想速度反馈让滑块持续低于 0.04 米每秒，其余三种策略在观测期内均未停稳。](/img/research/mujoco-dropout-braking/baseline-speed.png)

永久失联时，理想速度反馈的停止距离为 **10.05–11.14 厘米**，从判定过期到确认停稳用时 **0.662–0.674 秒**。短时失联的三条理想反馈轨迹在恢复前已低于速度阈值，连续低速只有 0.166–0.178 秒。本地速度缺失的九条完整轨迹与零力组一致。[第一轮逐回合数据](https://huhohoo.com/research/mujoco-dropout-braking/dropout-results.json)

<span id="feedback-impairments"></span>

## 第二轮：迟到、噪声和缺样的影响

十种本地反馈条件各使用相同的 12 个种子，覆盖固定延迟、周期抖动、两档高斯噪声、起始 160 ms 缺样和组合扰动。三种上游通信条件合计 360 回合。上游与本地噪声分开生成，避免改变控制策略时改变上游噪声序列。

| 本地反馈条件 | 永久失联确认停稳 | 恢复前确认停稳 |
| --- | ---: | ---: |
| 理想 | 12/12 | 0/12 |
| 固定延迟 40 ms | 12/12 | 11/12 |
| 固定延迟 200 ms，拒收超龄样本 | 0/12 | 0/12 |
| 固定延迟 200 ms，允许使用 | 0/12 | 0/12 |
| 每轴 0.08 m/s 噪声 | 12/12 | 0/12 |
| 起始缺样 160 ms | 12/12 | 0/12 |

![短时失联种子 73 和 107 的恢复边界对照。40 毫秒延迟组中，种子 73 达到 300 毫秒低速窗口，种子 107 持续 296 毫秒。](/img/research/mujoco-dropout-braking/delay-speed.png)

40 ms 延迟组中，种子 73 在仿真时刻 1.022 秒完成确认。种子 107 在恢复前只连续低速 0.296 秒。这个场景在减速时仍按较早、通常较高的速度施力，低速来得更早。永久失联的每条 40 ms 延迟轨迹也各有 2 次控制更新，施力在真实速度方向上有正分量。

200 ms 样本被拒收时，零力回退让滑块继续滑行。允许使用同一批样本时，永久失联的每条轨迹有 79–80 次控制更新的施力分量与真实速度同向，结束速度仍为 0.112–0.282 m/s。起始缺样 160 ms 时，永久失联的停止距离为 20.99–27.43 厘米，第二轮理想对照为 8.67–12.03 厘米。

![永久失联种子 97 在每轴 0.08 米每秒噪声下的实际速度。1.110 秒首次确认停稳，1.436 秒首次再次超出 0.04 米每秒阈值。](/img/research/mujoco-dropout-braking/noise-reexceed.png)

高噪声下，永久失联的 12 组都曾达到 0.300 秒的低速判据，也都在同一失联段再次越阈。种子 97 于仿真时刻 1.110 秒确认，1.436 秒首次再次越阈。首次确认与后续越阈共同描述了这条轨迹。[第二轮完整条件与逐回合数据](https://huhohoo.com/research/mujoco-dropout-braking/robustness-results.json)

这些结果限于固定质量、无接触场景、选定增益与扰动。实验使用仿真状态构造速度反馈，实际传感器与执行器未经过本轮验证。40 ms 对照不足以设定实际设备的反馈年龄上限。

<span id="reproduce"></span>

## 复现两轮实验

在空白工作目录下载并解压复现包，准备 Python 3.12 和配套场景的固定提交。输出目录须尚未存在。脚本生成两套原始 gzip 轨迹、清单与独立审计 JSON。两轮共 405 回合，另有第一轮两条阈值复测轨迹。[下载复现包](https://huhohoo.com/research/mujoco-dropout-braking/study.zip) · [固定场景与控制器](https://github.com/VirtualSelect/hohoo-embodied-agent/tree/335e756bb7e86ded9128b7c9b978636a4069fa61/experiments/planar_reliability)

```sh
curl -fL https://huhohoo.com/research/mujoco-dropout-braking/study.zip -o study.zip
unzip study.zip -d study
git clone https://github.com/VirtualSelect/hohoo-embodied-agent.git hohoo-embodied-agent-study
git -C hohoo-embodied-agent-study checkout --detach 335e756bb7e86ded9128b7c9b978636a4069fa61
python3.12 -m venv .venv
.venv/bin/python -m pip install 'mujoco==3.3.7' 'numpy==2.2.6'
PYTHON="$PWD/.venv/bin/python" sh study/reproduce.sh hohoo-embodied-agent-study braking-replay
```

若要重画轨迹图，可选装 Matplotlib 3.10.8，再从相同目录运行。

```sh
.venv/bin/python -m pip install 'matplotlib==3.10.8'
.venv/bin/python -B study/plot.py --baseline braking-replay/dropout \
  --robustness braking-replay/robustness --out braking-figures
```

记录环境为 macOS arm64、Python 3.12.14、MuJoCo 3.3.7 与 NumPy 2.2.6。两轮均各复跑两次，相应的轨迹与审计结果逐字节一致。文中的秒数均取自仿真时钟。实验执行、审计与初稿整理由 Codex 完成，结论以可复算的运行记录为限。
