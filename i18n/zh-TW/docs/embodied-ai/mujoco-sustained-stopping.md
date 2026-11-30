---
title: "MuJoCo 失聯制動後，如何維持低速？"
description: "三輪模擬比較速度平滑、分段制動與位置力限制。限制讓保留的反例不再越過速度門檻，同批 60 個新種子中兩種策略皆通過。"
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

無摩擦滑塊確認停穩後，可能在位置觀測仍中斷時重新加速。上一篇的高雜訊永久失聯組，每個回合都出現這種情形。後續三輪先驗證停穩能否持續，再加入分段制動，最後限制低速保持的位置力。加入限制後，保留的種子 2017 反例在重跑時未再越過速度門檻。另用同一批 60 個新種子測試，加入限制與原本的主動保持策略都以 60/60 通過永久失聯判據。加入限制後，確認停穩後的累積路徑縮短，短暫失聯恢復前的末速略升。[上一篇實驗](/docs/embodied-ai/mujoco-dropout-braking) · [實驗檔案](/labs/planar-reliability)

<span id="sustained"></span>

## 確認停穩與維持低速

三輪都用同一個 1 kg 無摩擦平面滑塊，物理步長為 2 ms，控制週期為 20 ms，每回合模擬 4 秒。在模擬時刻 0.500 秒，控制器判定位置觀測過期。短暫失聯組於 1.040 秒收到新資料並恢復位置控制。本地速度樣本沒有延遲或缺樣。高雜訊條件的速度量測含每軸標準差為 0.08 m/s 的高斯雜訊。

稽核須觀察到**實際平面速度連續 0.300 秒不超過 0.04 m/s**，才確認停穩。聯合判據要求在判定失聯後 1.200 秒內確認，且接下來完整兩秒維持在速度門檻內。停止距離從判定失聯累計到 0.300 秒低速窗的起點，確認後路徑則從完成確認的物理狀態起算。兩項距離的 P95 預算分別為 15 公分與 5 公分，使用最近秩法，並記錄有效樣本數。缺少完整後續觀察窗的回合沒有兩秒路徑測量，仍列入聯合判據的分母。

第一輪重跑 12 條高雜訊原始軌跡，與已發布資料相符。從確認停穩後的下一次控制更新分成三組，分別維持帶雜訊速度回授、移除雜訊並繼續制動，以及輸出零力。在分叉時仍低於門檻的十條軌跡中，維持雜訊的十條都再次超過門檻，另兩組在觀察期內都沒有新的越界。這十個案例在分叉後的累積路徑中位數，無雜訊制動時為 0.232 公分，輸出零力後持續滑行時則為 3.098 公分。

第一輪選出速度增益 4、80 ms 指數平滑的候選。在種子 `1000–1059` 的永久失聯組，60 個回合全數按時確認停穩，26 個在兩秒內再次超過速度門檻。因此聯合結果為 **34/60**，停止距離 P95 為 **15.0195 公分**，確認後兩秒路徑 P95 為 **5.1371 公分**，三項皆未達標。封存的反例包含種子 1035 在確認後 10 ms 再度越過門檻、種子 1038 在兩秒內累計移動 5.3945 公分，以及種子 1059 的停止距離達 16.4332 公分。[持續停穩資料](https://huhohoo.com/research/mujoco-sustained-stopping/sustained-results.json)

<span id="staged"></span>

## 分段制動與主動低速保持

第二輪把分段制動與補償已知速度變化的估計器配對。每筆本地速度樣本先扣除先前力命令造成的速度增量，對剩下的值取平均，再加回目前的增量。速度增量由衝量除以固定質量得到。估計器使用帶雜訊的速度樣本，獨立稽核則使用模擬的實際速度評分。

分段控制器先用速度增益 10 制動，連續三次估計速率不超過 0.08 m/s 時切入低速段。主動保持把入段位置當成零點，積分估計速度得到相對位移，使用 `−4 × 估計速度 − 8 × 相對位移` 施力，各軸限幅 ±0.6 N。連續兩次估計速率達到 0.12 m/s 就恢復較強的制動。收到新鮮位置資料時，立即切回位置控制。

在新種子 `2000–2059` 的永久失聯組，主動保持候選全數按時確認停穩。停止距離 P95 為 **11.2090 公分**，確認後兩秒路徑 P95 為 **3.6412 公分**。因為種子 2017 再次越過速度門檻，聯合結果為 **59/60**。同一估計器及初段制動的配對對照在入段後撤去力，滑塊繼續滑行。從共同的低速切換時刻起算兩秒，撤力組累積路徑的中位數為 9.216 公分，主動保持組為 2.817 公分，60 對中有 59 對在主動保持下移動較少。[分段制動資料](https://huhohoo.com/research/mujoco-sustained-stopping/staged-results.json)

<span id="position-guard"></span>

## 接近速度門檻時限制位置力

種子 2017 在模擬時刻 **1.320 秒**的實際速度為 0.039577 m/s，當下估計速率為 0.009620 m/s。以實際速度方向計算，速度阻尼項的瞬時功率為 −1.523 mW，位置恢復項為 +2.531 mW，合力為 +1.009 mW。滑塊在模擬時刻 **1.338 秒**再次超過 0.04 m/s，距離首次確認已過 0.282 秒。

![上圖比較 x 軸的速度阻尼力與位置力，下圖按各策略的實際軌跡計算平面合力功率。1.320 秒時，原主動保持為 +1.009 mW，併用限制為 +0.523 mW。](/img/research/mujoco-sustained-stopping/seed-2017-force.png)

最後一輪比較位置力模長限幅、接近速度門檻時線性衰減，以及兩者併用。選中的組合把位置力限制為**速度阻尼力模長的 50%**。再用估計速率加 `2.45 × σ / √n` 作為衰減依據，從 0.020 m/s 的全幅逐漸減弱，到 0.040 m/s 將位置項歸零。`σ` 為設定的每軸雜訊標準差，`n` 為本地速度取樣次數。這個餘量取決於本實驗的雜訊與物理模型假設。

![種子 2017 的四條速度軌跡都在 1.056 秒確認停穩。原主動保持及單靠估計速率衰減的策略再次越過 0.04 m/s，相對限幅與併用限制的策略在後續觀察窗內都維持在門檻內。](/img/research/mujoco-sustained-stopping/seed-2017-speed.png)

種子 2017 納入本輪開發集。圖中四條軌跡都在 **1.056 秒**確認停穩。兩張圖都以絕對模擬時鐘為橫軸，失聯在 0.500 秒被判定。單靠估計速率衰減的對照於 1.332 秒再次越過門檻。只用相對限幅時，確認後兩秒的峰值速度為 0.03014 m/s。併用限制時，峰值速度從原本的 **0.04116 降至 0.02950 m/s**，兩秒路徑從 **5.086 降至 4.448 公分**。加入限制後，合力仍可能出現瞬時正功率。原策略、衰減失敗與加入限制的軌跡，和先前的反例一併封存。[反例原始軌跡](https://huhohoo.com/research/mujoco-sustained-stopping/counterexamples.zip)

候選凍結後，兩種控制器才使用同一批新種子 `3000–3059`。下表為高雜訊永久失聯組的結果。

| 指標 | 原主動保持 | 限制位置力的主動保持 |
| --- | ---: | ---: |
| 按時確認並連續兩秒維持在門檻內 | 60/60 | 60/60 |
| 停止距離 P95 | 11.1761 公分 | 11.2505 公分 |
| 確認後兩秒路徑 P95 | 3.8419 公分 | 3.6095 公分 |
| 位置項正功總和的中位數 | 0.3080 mJ | 0.0181 mJ |

兩組都通過聯合判據。這一批保留測試量到的差異在移動與做功。短暫失聯時，兩組都沒有在恢復前確認停穩，候選的恢復前速度 P95 從 **0.03344 升至 0.03564 m/s**，0.54 秒失聯段的累積路徑 P95 從 11.57 增至 11.62 公分。通訊正常的 60 對壓縮軌跡逐位元組一致。[位置力限制資料](https://huhohoo.com/research/mujoco-sustained-stopping/guarded-results.json)

<span id="reproduce"></span>

## 重現三輪實驗

請從空白工作目錄開始，並使用尚未存在的輸出目錄。腳本會產生原始 gzip 軌跡、清單、獨立稽核結果及凍結的候選選擇檔案。[實驗套件](https://huhohoo.com/research/mujoco-sustained-stopping/study.zip) · [固定版場景與控制器](https://github.com/VirtualSelect/hohoo-embodied-agent/tree/335e756bb7e86ded9128b7c9b978636a4069fa61/experiments/planar_reliability)

```sh
curl -fL https://huhohoo.com/research/mujoco-sustained-stopping/study.zip -o study.zip
unzip study.zip -d study
git clone https://github.com/VirtualSelect/hohoo-embodied-agent.git hohoo-embodied-agent-study
git -C hohoo-embodied-agent-study checkout --detach 335e756bb7e86ded9128b7c9b978636a4069fa61
python3.12 -m venv .venv
.venv/bin/python -m pip install 'mujoco==3.3.7' 'numpy==2.2.6'
PYTHON="$PWD/.venv/bin/python" sh study/reproduce.sh hohoo-embodied-agent-study braking-replay
```

若要用位置力限制的開發矩陣重畫兩張圖，請在同一個環境安裝 Matplotlib。

```sh
.venv/bin/python -m pip install 'matplotlib==3.10.8'
.venv/bin/python -B study/scripts/research/mujoco-dropout-braking/plot_guarded.py \
  --run braking-replay/guarded/matrix --out braking-figures
```

Codex 執行模擬及獨立稽核，並協助撰寫。紀錄使用 macOS arm64 與 Python 3.12.14。估計器使用已知質量，場景無摩擦、無接觸，實際施力精確等於限幅後的命令。結果適用於該模型與設定的模擬雜訊。實體感測器與致動器須另行驗證。
