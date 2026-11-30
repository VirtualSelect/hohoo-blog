# MuJoCo 高噪声下的持续停稳验证

2026-11-29 · 本地实验

冻结候选采用 `Kd=4` 和 80 ms 指数平滑。在每轴速度噪声标准差为 0.08 m/s 的永久失联留出组中，60/60 在 1.20 秒内首次确认停稳。34/60 完成随后完整两秒的持续停稳，另有 26/60 在两秒内再次越阈。停止距离 P95 为 15.0195 厘米，确认后两秒的累计路径 P95 为 5.1371 厘米。联合指标和两项距离均未达标。[逐回合数据与审计清单](mujoco-sustained-stopping-20261129.json)

## 冻结方案与基线

保留 1 kg 无摩擦平面场景、2 ms 物理步长、20 ms 控制周期、各轴 ±5 N 限幅和 4 秒仿真时长。永久和短时失联均在仿真时刻 0.500 秒进入降级，短时失联在 1.040 秒恢复。本地速度为零延迟且无丢样，候选仅使用模拟速度样本，真值用于审计和预先确定机制分叉时刻。不同策略同种子共享位置噪声流和本地标准高斯噪声流。[冻结协议](../scripts/research/mujoco-dropout-braking/sustained_protocol.json)

从博客发布提交 `c3005a0` 的 ZIP 重跑高噪声原策略。两次各 12 回合，均为 12/12 首次确认、12/12 再越阈。种子 97 在触发后 0.610 秒首次确认，0.936 秒再次越阈。两轮 gzip 和解压 CSV 均匹配已发布摘要的逐文件指纹。环境为 macOS arm64、Python 3.12.14、MuJoCo 3.3.7、NumPy 2.2.6，配套模型固定在 `335e756bb7e86ded9128b7c9b978636a4069fa61`。[已发布基线](https://huhohoo.com/docs/embodied-ai/mujoco-dropout-braking#feedback-impairments)

首次确认要求真实平面速度不超过 0.04 m/s 并连续保持 0.30 秒。主指标同时要求触发后 1.20 秒内确认，以及从确认状态起完整两秒均不超过阈值，含两秒端点。停止距离从触发累计至低速窗口起点，后两秒路径从确认状态累计。P95 使用最近秩 `ceil(0.95 × n)` 并记录每项有效样本数。缺少完整观察窗的回合不进入两秒路径 P95，仍保留在联合指标总分母中。

## 机制对照

首次确认后的严格下一控制步才执行分叉。每个种子的三条轨迹在分叉前逐字节一致，继续带噪组也与已发表基线的前 19 列一致。种子 43、149 分别早于分叉 6 ms、2 ms 已越阈，单列为已发生事件。其余 10 个种子在分叉时仍低于阈值。下表统计分叉后最多两秒的配对窗口，取到仿真结束为止，实际观察 0.90–2.00 秒。

| 分叉后的处理 | 新增上穿 0.04 m/s | 累计路径中位数 | 各物理步正动能增量之和的中位数 |
| --- | ---: | ---: | ---: |
| 保持高噪声、继续制动 | 10/10 | 5.194 cm | 14.087 mJ |
| 移除噪声、继续制动 | 0/10 | 0.232 cm | 0 mJ |
| 保持噪声、撤去力 | 0/10 | 3.098 cm | 0 mJ |

继续带噪的十条轨迹在分叉后 0.032–0.440 秒首次向上穿过阈值。关噪声组保留了制动力及相同初态，复算支持测量噪声经控制力使滑块重新增能。撤力后仍可低速滑行。能量从每个物理步前后的真实速度计算，累加大于 `1e-12 J` 的正增量。

## 开发矩阵和候选冻结

`Kd` 取 8、4，速度取原样、40 ms 指数平滑、80 ms 指数平滑。各策略包含每轴噪声标准差 `0、0.02、0.04、0.08 m/s` 和相同的 12 个开发种子，共 288 回合。平滑从首个有效本地样本初始化，采样系数为 `1 − exp(−0.020 / τ)`。上游位置控制期间也更新滤波状态，速度制动力只在失联时生效。下表为高噪声组。

| 策略 | 1.20 秒内确认 | 联合达标 | 停止距离 P95 | 确认后两秒路径 P95 |
| --- | ---: | ---: | ---: | ---: |
| `Kd=8`，原始速度 | 5/12 | 0/12 | 14.84 cm | 6.77 cm（n=7） |
| `Kd=8`，40 ms 平滑 | 11/12 | 0/12 | 10.08 cm | 6.87 cm |
| `Kd=8`，80 ms 平滑 | 11/12 | 1/12 | 12.58 cm | 6.94 cm |
| `Kd=4`，原始速度 | 10/12 | 4/12 | 22.73 cm | 4.82 cm（n=11） |
| `Kd=4`，40 ms 平滑 | 11/12 | 8/12 | 19.37 cm | 4.89 cm |
| `Kd=4`，80 ms 平滑 | 12/12 | 8/12 | 14.99 cm | 5.20 cm |

预先固定的排序依次比较全部门槛、联合通过数、按期确认数、两秒路径 P95、停止距离 P95 和策略 ID。没有候选通过全部开发门槛。`Kd=4`、80 ms 平滑与 40 ms 平滑均有 8/12 联合达标，并在按期确认数上排在前面。该候选在留出运行前锁定，两次矩阵独立生成相同选择文件，SHA-256 为 `0e47ece2ecd50810cd31a5a3db4bcdb754ceda39c73157cd01d6f7c0500bec5e`。

## 60 个新种子的结果

高噪声下使用新种子 `1000–1059`。两种策略各跑永久失联、短时失联、通信正常，共 360 回合。下表时间从判定上游过期开始。再越阈计数以已确认回合为分母，联合指标使用全部 60 回合。

| 永久失联指标 | 原策略 | 冻结候选 | 验收 |
| --- | ---: | ---: | --- |
| 首次确认 | 58/60 | 60/60 | 联合判据的一部分 |
| 1.20 秒内确认 | 28/60 | 60/60 | 联合判据的一部分 |
| 确认时间中位数 | 1.251 s | 0.736 s | 记录 |
| 确认后两秒内再越阈 | 58/58 | 26/60 | 联合判据要求两秒内始终低速 |
| 同一失联段内再越阈 | 58/58 | 38/60 | 记录 |
| 按期确认并持续低速两秒 | 0/60 | **34/60** | 目标 60/60，未达标 |
| 停止距离 P95 | 16.0143 cm（n=58） | **15.0195 cm**（n=60） | ≤15 cm，未达标 |
| 确认后两秒路径 P95 | 6.9123 cm（n=41） | **5.1371 cm**（n=60） | ≤5 cm，未达标 |

原策略有 2 次未确认、30 次晚确认、28 次按期确认后两秒内越阈。候选的 26 次联合失败均为按期确认后两秒内越阈。候选还有 12 条在两秒窗结束之后、失联段结束之前再越阈。完整两秒窗内的峰值速度 P95 从 0.08956 降至 0.05105 m/s，超阈累计时长 P95 从 0.698 降至 0.324 秒，两项原策略分母均为 41，候选均为 60。整个失联段的正动能增量之和中位数从 25.206 降至 2.674 mJ。

同一批留出轨迹改用 0.60 秒首次确认窗口时，候选仍有 60/60 最终确认，联合达标降至 29/60，其中 9 次晚确认、22 次按期确认后再越阈。原策略首次确认从 58 次降至 19 次，联合仍为 0/60。改变判据后的物理轨迹保持原样。

正常通信 60 对的前 19 列逐字节一致，未触发制动。短时失联两组均无回合在恢复前确认。候选恢复前速度 P95 从 0.06960 降至 0.04821 m/s，触发至恢复的路径 P95 从 12.60 增至 15.22 厘米，恢复首步力的欧氏范数 P95 从 1.65 增至 2.72 N。此回归使用完整 0.54 秒失联窗口。

## 反例与复算入口

已保留三组高噪声永久失联原始 gzip，每组含候选与同种子原策略两条轨迹。SHA-256 与逐回合清单一致。

| 种子 | 候选反例 | 原始轨迹 |
| --- | --- | --- |
| 1035 | 首次确认后 **10 ms** 再次越阈 | [候选轨迹](mujoco-sustained-counterexamples-20261129/permanent__noise-008__k4-ema80__control__1035.csv.gz) · [配对原策略](mujoco-sustained-counterexamples-20261129/permanent__noise-008__k8-raw__control__1035.csv.gz) |
| 1038 | 确认后两秒累计移动 **5.3945 cm**，为候选最大值 | [候选轨迹](mujoco-sustained-counterexamples-20261129/permanent__noise-008__k4-ema80__control__1038.csv.gz) · [配对原策略](mujoco-sustained-counterexamples-20261129/permanent__noise-008__k8-raw__control__1038.csv.gz) |
| 1059 | 停止距离 **16.4332 cm**，为候选最大值 | [候选轨迹](mujoco-sustained-counterexamples-20261129/permanent__noise-008__k4-ema80__control__1059.csv.gz) · [配对原策略](mujoco-sustained-counterexamples-20261129/permanent__noise-008__k8-raw__control__1059.csv.gz) |

运行入口使用上一轮复现包的 Python 环境和配套仓库。从博客根目录执行，所有输出目录须尚未存在。`reproduce.sh` 会提供原策略的基线审计输入，使用该完整审计时机制清单中的输入文件指纹会不同，分叉时刻和物理轨迹相同。

```sh
study=scripts/research/mujoco-dropout-braking
companion=/tmp/hohoo-embodied-agent-study
export PYTHON=/tmp/hohoo-brake-venv/bin/python
out=$(mktemp -d)

sh "$study/reproduce.sh" "$companion" "$out/baseline"
"$PYTHON" -B "$study/run_sustained.py" --phase mechanism --repo "$companion" \
  --baseline-audit "$out/baseline/robustness-audit.json" --out "$out/mechanism"
"$PYTHON" -B "$study/audit_sustained.py" --run "$out/mechanism" > "$out/mechanism-audit.json"
"$PYTHON" -B "$study/run_sustained.py" --phase matrix --repo "$companion" --out "$out/matrix"
"$PYTHON" -B "$study/audit_sustained.py" --run "$out/matrix" > "$out/matrix-audit.json"
"$PYTHON" -B "$study/select_sustained.py" --matrix-audit "$out/matrix-audit.json" --out "$out/selection.json"
"$PYTHON" -B "$study/run_sustained.py" --phase holdout --repo "$companion" \
  --selection "$out/selection.json" --out "$out/holdout"
"$PYTHON" -B "$study/audit_sustained.py" --run "$out/holdout" > "$out/holdout-audit.json"
```

本轮 36 个机制回合、288 个开发回合、360 个留出回合均各执行两次，轨迹和审计逐字节一致。候选留出轨迹的两个确认时长共 120 项结果从原始 CSV 独立重算并匹配。结论限于这套仿真和冻结扰动，未发布。
